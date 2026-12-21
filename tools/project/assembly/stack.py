"""Rebuild v2.22 assembly insert with the project's PDF Python.

Reads only the first-generation PCBs. The v2.1 renderer is shared, but its
board selection, checks and output are not. No KiCad input is rewritten.
"""
import argparse
import csv
import hashlib
import importlib.util
import json
import math
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve()
DEV = ROOT / "development/v2-next"
WORK = ROOT / "output/assembly-check/originalstack"
PDF = WORK / "stack.pdf"
VERSION = "v2.22"
KICAD = Path("C:/Program Files/KiCad/10.0/bin/python.exe")
CAD = ROOT / "tools/cad3d/.venv/Scripts/python.exe"
ROLES = ("Power", "Shield", "Logic")
SOURCES = {role: ROOT / f"v2/design/MeshRepeater2_{role}/MeshRepeater2_{role}.kicad_pcb" for role in ROLES}


def load_module(name, path):
    loader = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(module)
    return module


def hashes():
    return {k: hashlib.sha256(path.read_bytes()).hexdigest() for k, path in SOURCES.items()}


def inspect():
    """Verify all 12 pad pairs by position and function, including pin-1 artwork."""
    import pcbnew as pcb
    verify = load_module("verify_stack", DEV / "verify_stack.py")
    xy = verify.xy
    bounds = verify.bounds
    expected = "SYS_3V3 GND SYS_3V3 GND RADIO_3V3 GND RADIO_3V3 NC BAT SDA MODE SCL".split()
    release = json.loads((ROOT / "project.json").read_bytes())["products"]["v2"]
    assert release["version"] == VERSION
    assert {ROOT / b["pcb"] for b in release["boards"]} == set(SOURCES.values())
    report = {"version": VERSION, "boards": {}, "notes": []}
    for role, prefix in (("Power", "H"), ("Logic", "H20"), ("Shield", "H30")):
        b = pcb.LoadBoard(str(SOURCES[role]))
        def transformed(point):
            return verify.to_stack(xy(point), role)
        edge = [g for g in b.GetDrawings() if g.GetLayer() == pcb.Edge_Cuts]
        outline = bounds([transformed(p) for g in edge for p in (g.GetStart(), g.GetEnd())])
        assert outline == (0, 0, 90, 60), (role, outline)
        thickness = round(pcb.ToMM(b.GetDesignSettings().GetBoardThickness()), 2)
        assert thickness == 1.52
        holes = []
        for i in range(1, 5):
            hole, = b.FindFootprintByReference(prefix + str(i)).Pads()
            assert xy(hole.GetDrillSize()) == (3.2, 3.2)
            holes.append(transformed(hole.GetPosition()))
        assert sorted(holes) == [(3.5, 3.5), (3.5, 56.5), (86.5, 3.5), (86.5, 56.5)]
        info = dict(sha256=hashes()[role], mount_centres_mm=sorted(holes), outline_mm=outline, thickness=thickness)
        report["boards"][role] = info
        if role == "Shield":
            hs = b.FindFootprintByReference("HS1")
            cut = [g for g in hs.GraphicalItems() if g.GetLayer() == pcb.Edge_Cuts]
            aperture = bounds([transformed(p) for g in cut for p in (g.GetStart(), g.GetEnd())])
            assert len(cut) == 8 and aperture == (61.90, 6.33, 79.10, 13.13), aperture
            report["shield_opening_mm"] = aperture
            refs = [(t.GetLayer(),t.GetText()) for t in b.GetDrawings()
                    if isinstance(t, pcb.PCB_TEXT) and t.GetText().startswith("J12 ")]
            assert len(refs) == 2 and {layer for layer,_ in refs} == {pcb.F_SilkS,pcb.B_SilkS}
            assert all(t == "J12 LTO 2S: 1 BAT+; 2 MID; 3 GND" for _,t in refs)
            info["j12_labels"] = [t for _,t in refs]
            continue
        if role == "Power":
            actual = {p.GetNumber(): p.GetNetname() for p in b.FindFootprintByReference("J12").Pads()}
            assert actual == {"1": "BAT_CONN", "2": "LTO_MID_CONN", "3": "GND"}
            info["J12"] = actual
        ref = "J101" if role == "Power" else "J201"
        header = b.FindFootprintByReference(ref)
        contacts = {int(p.GetNumber()): p for p in header.Pads()}
        assert set(contacts) == set(range(1, 13))
        assert [n for n, p in contacts.items() if p.GetShape() == pcb.PAD_SHAPE_RECT] == [1]
        info["contact_centres_mm"] = {n: transformed(p.GetPosition()) for n, p in contacts.items()}
        for n, net in enumerate(expected, 1):
            actual = contacts[n].GetNetname()
            if n == 8:
                assert actual == f"unconnected-({ref}-NC-Pad8)"
            else:
                assert actual == net, (role, n, actual, net)
        info["nets"] = expected
        texts = [t for t in header.GraphicalItems() if isinstance(t, pcb.PCB_TEXT)
                 and t.GetLayer() == pcb.F_SilkS and t.GetText().strip() == "1"]
        mark, = texts
        marker = xy(mark.GetPosition())
        closest = min(contacts, key=lambda n: math.dist(xy(contacts[n].GetPosition()), marker))
        info["pin_one_artwork"] = dict(text_xy_mm=marker, nearest_pin=closest, correct=(closest == 1))
        assert closest == 1, (ref, marker, closest)
    pads = report["boards"]["Power"]["contact_centres_mm"]
    assert pads == report["boards"]["Logic"]["contact_centres_mm"]
    center = tuple(round(sum(axis)/len(axis), 3) for axis in zip(*pads.values()))
    assert center == (70.5, 9.73)
    assert all(abs(c-e) < .001 for c,e in zip(center,((aperture[0]+aperture[2])/2,(aperture[1]+aperture[3])/2)))
    spacing = 18 + 15 + 3 * .5 + thickness
    report.update(contact_centres_mm=pads, connector_axis_mm=center,
                  nominal_spacing_mm=spacing, nominal_male_protrusion_mm=32.0, nominal_socket_height_mm=8.5,
                  nominal_engagement_mm=round(32+8.5-spacing,2))
    (WORK / "stack.json").write_text(json.dumps(report,indent=2),encoding="utf-8")


def sources():
    data = json.loads((WORK/"stack.json").read_bytes())
    assert hashes() == {r: data["boards"][r]["sha256"] for r in ROLES}
    assert data["nominal_spacing_mm"] == 36.02 and data["nominal_engagement_mm"] == 4.48
    assert data["shield_opening_mm"] == [61.90, 6.33, 79.10, 13.13]
    return data, SOURCES


def assembly():
    """Use one real board population. Board lands have no 3D body."""
    filtered = {"Power": set(), "Logic": set()}
    with (ROOT / "v2/bom/COMPONENT_BOM.csv").open("r", encoding="utf-8-sig", newline="") as src:
        for row in csv.DictReader(src):
            ref = row["Reference"]
            if row["Fit_LTO_2S"] == "yes" and not ref.startswith(("H", "NT", "TP")):
                filtered[row["Board"].title()].add(ref)
    assert {"J8", "J12", "F2", "D7", "J11", "J101", "U8", "U9"} <= filtered["Power"]
    assert {"J201", "M1", "M2"} <= filtered["Logic"]
    assert "TH1" not in filtered["Power"] and "FL1" not in filtered["Logic"]
    return filtered


def render():
    shared = load_module("stack_renderer", DEV / "assembly_v21/stack.py")
    shared.WORK = WORK
    shared.sources = sources
    shared.render(assembly())


def make_pdf():
    """Draw two A3 pages, reserving everything below y=785 for handbook navigation."""
    from PIL import Image
    import pymupdf as pdf
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A3, landscape
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen.canvas import Canvas

    report, _ = sources()
    assert hashes() == json.loads((WORK / "native-sources.json").read_bytes())
    heights = json.loads((WORK / "native-clearances.json").read_bytes())
    for role, refs in assembly().items():
        assert set(heights[role]["component_heights_mm"]) == refs
    w, h = landscape(A3)
    c = Canvas(str(PDF), pagesize=(w, h), pageCompression=1, invariant=True)
    c.setTitle("Mesh Repeater v2.22 · Сборка плат с экраном")
    c.setAuthor("@Alksndritm")
    for face, filename in [("Guide", "segoeui.ttf"), ("Bold", "seguisb.ttf")]:
        pdfmetrics.registerFont(TTFont(face, str(Path("C:/Windows/Fonts") / filename)))
    ink, teal, muted, pale = "#162e34", "#00675f", "#455f65", "#c8d6d3"
    yellow, cream, bluegreen = "#fff0c4", "#eaf4f1", "#367972"

    def label(x, y, string, size=15, face="Guide", color=ink, align="left"):
        c.setFillColor(HexColor(color))
        c.setFont(face, size)
        length = pdfmetrics.stringWidth(string, face, size)
        left = {"left": x, "center": x - length/2, "right": x - length}[align]
        assert left > 20 and left + length < w - 24 and y < 776, (string, x, y)
        c.drawString(left, h-y, string)

    def line(x1, y1, x2, y2, color=pale, width=.85):
        c.setLineWidth(width)
        c.setStrokeColor(HexColor(color))
        c.line(x1, h-y1, x2, h-y2)

    def box(x, y, width, height, fill, edge=None, lw=.6):
        c.setFillColor(HexColor(fill))
        c.setStrokeColor(HexColor(edge or fill))
        c.setLineWidth(lw)
        c.rect(x, h-y-height, width, height, fill=1, stroke=int(edge is not None))

    def words(x, y, width, string, size=16, leading=22):
        row = ""
        for word in string.split():
            trial = (row + " " + word).strip()
            if row and pdfmetrics.stringWidth(trial, "Guide", size) > width:
                label(x, y, row, size)
                y += leading
                row = word
            else:
                row = trial
        if row:
            label(x, y, row, size)
        return y + leading

    def photo(name, x, y, width, height):
        with Image.open(WORK / (name + ".png")) as src:
            im = src.convert("RGBA")
        base = Image.new("RGB", im.size, "white")
        base.paste(im, mask=im.getchannel("A"))
        k = min(width/im.width, height/im.height)
        x += (width-im.width*k) / 2
        y += (height-im.height*k) / 2
        c.drawImage(ImageReader(base), x, h-y-im.height*k, im.width*k, im.height*k)
        return x, y, im.width*k, im.height*k

    def banner(title, subtitle, section):
        label(39, 32, "MESH REPEATER    /    " + VERSION, 13, "Bold", teal)
        label(w-39, 32, section, 13, "Bold", muted, "right")
        line(39, 45, w-39, 45)
        label(37, 91, title, 33, "Bold")
        label(39, 124, subtitle, 17, "Guide", muted)

    def step(i, y, title, body):
        label(651, y, str(i).zfill(2), 19, "Bold", teal)
        label(691, y, title, 19, "Bold")
        return words(691, y+28, w-733, body, 16, 22)

    c.bookmarkPage("stack")
    c.addOutlineEntry("Как собрать платы с экраном", "stack", 0)
    banner("Как собрать платы с экраном",
           "Отсоедините панель, аккумулятор и USB. Если ставите сторожевой таймер, прошейте его до установки LOGIC.",
           "Сборка плат    /    1 из 2")
    x, y, width, height = photo("exploded", 144, 145, 456, 527)
    for title, sub, frac in [("LOGIC", "деталями вниз", .154),
                             ("SHIELD", "медью вниз", .495),
                             ("POWER", "деталями вверх", .85)]:
        cy = y + height*frac
        label(39, cy-7, title, 17, "Bold", teal)
        label(39, cy+13, sub, 13, "Guide", muted)
        line(39, cy+23, x+.065*width, cy+23, "#6e9790", .95)
    # A dotted line traces the socket through the opening, not through the FR4.
    c.saveState()
    c.setDash(4, 3)
    for dx in (.342, .443):
        for a,b in ((.297,.539),(.573,.670)):
            line(x+dx*width, y+a*height, x+dx*width, y+b*height, "#4e8d82", 1.15)
    c.restoreState()
    box(39, 694, 560, 73, cream)
    label(53, 717, "У разъёма J12 три контакта", 16, "Bold", teal)
    label(53, 738, "1 — плюс, 2 — середина батареи, 3 — минус.", 15)
    label(53, 758, "Для LTO подключайте батарею только к J12.", 15)
    end = step(1, 176, "Поставьте стойки 18 мм на POWER",
               "Положите плату деталями вверх. Вставьте стойки шпильками вниз в четыре угловых отверстия. Снизу наденьте на каждую шпильку шайбу и затяните гайку M3.")
    assert end <= 309, end
    end = step(2, 309, "Наденьте экран на штыри J101",
               "Положите на стойки по шайбе. Опустите экран медной стороной к POWER. Штыри и верхняя пластиковая планка должны свободно пройти через окно 17,2 × 6,8 мм.")
    assert end <= 442, end
    end = step(3, 442, "Прикрутите стойки 15 мм",
               "Положите по шайбе на каждый угол экрана. Вверните верхние стойки шпильками вниз в нижние. Сверху наденьте ещё по шайбе.")
    assert end <= 557, end
    end = step(4, 557, "Опустите LOGIC деталями вниз",
               "Наденьте розетку J201 ровно на оба ряда штырей J101. Когда плата ляжет на все четыре шайбы, закрепите её винтами M3×6 с шайбами. Если остался зазор, поправьте разъём. Не стягивайте платы силой.")
    assert end <= 695, end
    box(651, 694, w-690, 73, yellow)
    label(665, 722, "Перед подключением USB снимите перемычку J11.", 16, "Bold")
    label(665, 748, "Верните её на POWER после отключения USB.", 15)
    c.showPage()

    c.bookmarkPage("section")
    c.addOutlineEntry("Крепёж и межплатный разъём", "section", 0)
    banner("Крепёж и межплатный разъём",
           "В каждом углу по пять металлических шайб. Под экраном остаётся 18,5 мм, над ним 16,0 мм.",
           "Сборка плат    /    2 из 2")
    label(39, 173, "Ретранслятор в сборе    /    LTO 2S", 21, "Bold")
    x, y, width, height = photo("assembled", 39, 191, 535, 302)
    sx, sy = x + width*.202, y + height*.842
    c.setFillColor(HexColor("#ffffff"))
    c.setStrokeColor(HexColor(teal))
    c.setLineWidth(1.7)
    c.circle(sx, h-sy, 17, fill=0, stroke=1)
    for stroke, stroke_width in (("#ffffff", 4), (teal, 1.5)):
        line(sx-11.9, sy+11.9, sx-48, sy+48, stroke, stroke_width)
        line(sx-48, sy+48, 73, sy+48, stroke, stroke_width)
    label(39, sy+53, "J11", 15, "Bold", teal)
    label(39, 539, "Крепёж на четыре угла", 20, "Bold")
    components = [
        ("Нижняя стойка M3, 18 мм, PCHSN-18", "4 шт."),
        ("Верхняя стойка M3, 15 мм, PCHSN-15", "4 шт."),
        ("Шайба DIN 433, 3,2 × 6 × 0,5 мм", "20 шт."),
        ("Гайка M3, DIN 934", "4 шт."),
        ("Винт M3×6, DIN 7985", "4 шт."),
    ]
    for i, (name, count) in enumerate(components):
        cy = 577 + i*41
        line(39, cy+13, 577, cy+13)
        label(39, cy, name, 16)
        label(573, cy, count, 16, "Bold", teal, "right")

    # Axial dimensions use a constant scale. In-plane widths are exaggerated.
    label(636, 173, "Как должны войти штыри", 21, "Bold")
    label(636, 201, "J101 длиной 35 мм. Короткий конец 3 мм впаяйте в POWER.", 15, "Guide", muted)
    scale = 5.85
    def z(level):
        return 458 - level*scale
    def piece(x, span, z0, z1, color, edge=None):
        box(x, z(z1), span, (z1-z0)*scale, color, edge)
    board, screen, metal, brass, graphite = "#2c685c", "#b8a05a", "#b3bcc0", "#c09a5e", "#39464a"
    for level, col, name in [(-1.52, board, "POWER"), (18.5, screen, "SHIELD"), (36.02, board, "LOGIC")]:
        if name == "SHIELD":
            for pos, wid in ((725, 205), (990, 150)):
                piece(pos, wid, level, level+1.52, col)
                piece(pos, wid, level, level+.25, "#936232")
        else:
            piece(725, 415, level, level+1.52, col)
        label(636, z(level+.76)+5, name, 15, "Bold", teal)
    for level in (-2.02, 18, 20.02, 35.52, 37.54):
        piece(771, 45, level, level+.5, metal, graphite)
    for z0, z1 in [(0, 18), (20.52, 35.52)]:
        piece(777, 33, z0, z1, brass, graphite)
        piece(784, 6, z0, z1, "#d4b784")
        label(828, z((z0+z1)/2)+5, f"{int(z1-z0)} мм", 15, "Bold")
    piece(778, 31, -4.42, -2.02, metal, graphite)
    piece(776, 35, 38.04, 40.56, metal, graphite)
    piece(789, 9, -5, .15, metal, graphite)
    piece(940, 40, 27.52, 36.02, "#879297", graphite)
    piece(953, 14, 27.52, 33.2, "#f8f6e8")
    piece(956, 8, -3, 32, "#e5bd72", "#856c41")
    for level in (0, 23.5):
        piece(938, 44, level, level+2.5, graphite)
    for sx, ez in [(964, 32), (982, 27.52)]:
        line(sx, z(ez), 1042, z(ez), "#946f22", 1.1)
    line(1036, z(32), 1036, z(27.52), "#946f22", 1.5)
    label(1049, z(29.76)+5, "4,48 мм", 15, "Bold")
    label(998, z(34.15)+3, "J201  ·  8,5 мм", 13, "Bold", muted)
    label(997, z(24.75)+4, "Планка J101", 13, "Bold", muted)
    label(997, z(10.5)+4, "J101", 14, "Bold", muted)
    label(636, 513, "От POWER до LOGIC 36,02 мм. Штыри входят на 4,48 мм.", 14, "Guide", muted)
    line(636, 530, w-39, 530)
    label(636, 563, "Площадки со стороны деталей", 20, "Bold")

    def pin_grid(role, title, x, y):
        coords = report["boards"][role]["contact_centres_mm"]
        rows = sorted({point[1] for point in coords.values()}, reverse=(role=="Logic"))
        cols = sorted({point[0] for point in coords.values()})
        label(x-12, y-28, title, 15, "Bold", teal)
        for pin, (px, py) in coords.items():
            cx, cy = x+34*cols.index(px), y+31*rows.index(py)
            if pin == "1":
                box(cx-13, cy-13, 26, 26, teal)
                color = "#ffffff"
            else:
                c.setFillColor(HexColor(cream))
                c.setStrokeColor(HexColor(bluegreen))
                c.setLineWidth(.9)
                c.circle(cx, h-cy, 12.5, fill=1, stroke=1)
                color = ink
            label(cx, cy+4.5, pin, 13, "Bold", color, "center")
    pin_grid("Power", "J101   /   POWER", 669, 625)
    pin_grid("Logic", "J201   /   LOGIC", 949, 625)
    box(636, 694, w-675, 73, cream)
    label(650, 721, "Контакт 1 — квадратная площадка на обеих платах.", 16, "Bold", teal)
    label(650, 748, "Совместите метки «1» на J101 и J201, прежде чем соединить платы.", 15)
    c.showPage()
    c.save()

    with pdf.open(PDF) as doc:
        assert len(doc) == 2
        required = (["18 мм", "15 мм", "медной стороной к POWER", "J11", "17,2 × 6,8 мм", "J12"],
                    ["20 шт.", "8,5 мм", "4,48 мм", "36,02 мм", "18,5 мм", "16,0 мм", "метки «1» на J101 и J201"])
        for i, page in enumerate(doc):
            assert abs(page.rect.width-w) < .01 and abs(page.rect.height-h) < .01
            content = " ".join(page.get_text().split())
            for phrase in [VERSION] + required[i]:
                assert phrase in content, phrase
            assert max(block[3] for block in page.get_text("blocks")) < 785
            assert max(obj["rect"].y1 for obj in page.get_drawings()) < 785
            page.get_pixmap().save(WORK / f"page-{i+1}.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inspect",action="store_true")
    parser.add_argument("--render",action="store_true")
    parser.add_argument("--use-renders",action="store_true")
    args = parser.parse_args()
    WORK.mkdir(parents=True,exist_ok=True)
    if args.inspect:
        inspect()
    elif args.render:
        render()
    else:
        subprocess.run([str(KICAD),"-B",str(HERE),"--inspect"],check=True,cwd=ROOT)
        if not args.use_renders:
            subprocess.run([str(CAD),"-B",str(HERE),"--render"],check=True,cwd=ROOT)
        make_pdf()
