"""Documentation package only. No edits to design, firmware or manufacturing packages."""
from hashlib import sha256 as digest
from zipfile import ZipFile, ZIP_DEFLATED
from pathlib import Path
import csv
import json
import shutil
import pymupdf as pdf
from original import ROOT, OUT, DEV, TMP, CONFIG, sha256

NEW = TMP.parent/'new-design'
STACK = TMP.parent/'originalstack'
ARCHIVE = OUT/'Mesh_Repeater_Assembly_v1.37_v2.22_v1.1.03_v2.1.02.zip'
NOTICE = """Mesh Repeater · карты монтажа и схемы

Выберите папку по номеру на плате и откройте указанный ниже PDF.
В каждом руководстве можно нажать на название узла или найти деталь по её обозначению.

v1.37       Mesh_Repeater_v1.37_Assembly_R02.pdf
            Батарея на стр. 2. Первое включение на стр. 51.

v2.22       Mesh_Repeater_v2.22_Assembly_R01.pdf
            Батарея на стр. 2. Платы и экран на стр. 53–54. Первое включение на стр. 55.
            Первый контакт J201 на LOGIC — квадратный. У J12 только три контакта.

v1.1.03     Mesh_Repeater_v1.1.03_Assembly_R17.pdf
            Батарея на стр. 43. Первое включение на стр. 44.
            Файл Schematic содержит электрическую схему и все карты в одном PDF.
            Файл Parts — перечень деталей для печати.

v2.1.02     Mesh_Repeater_v2.1.02_Assembly_R03.pdf
            Для POWER v2.1.02, LOGIC v2.1.01 и SHIELD v2.1.01.
            Батарея на стр. 4. Платы и экран на стр. 56–57. Первое включение на стр. 58.

В папках двухплатных версий есть и отдельные инструкции для POWER и LOGIC.
Файл Stack показывает, как поставить экран и соединить платы.
В таблице Variants выберите свой вариант в столбце «Аккумулятор».
Карту с таким же номером ищите в общей инструкции своей версии.

Перед подключением USB снимите перемычку J11.
"""


def read(path):
    return json.loads(path.read_text('utf-8-sig'))


def verify_design_reports():
    legacy = read(TMP/'circuit/circuit.json')
    assert legacy['status']=='PASS' and legacy['passed']==legacy['total']==30
    assert {k:v['version'] for k,v in CONFIG.items()}=={'v1':'v1.37','v2':'v2.22'}
    new = read(NEW/'assembled-graph.json')
    assert (new['components'],new['nets'],new['physical_pins'],len(new['interboard']))==(175,122,489,12)
    for folder,sources in [(ROOT,legacy['source_sha256']|legacy['configuration_sha256']),
                           (DEV,new['sources']),(NEW,new['proofs'])]:
        for src,expected in sources.items():
            assert sha256(folder/src)==expected,src
    ercs = [TMP/'circuit/COMMON_erc.json',*(NEW.glob('*.erc.json'))]
    drcs = [*TMP.glob('*-drc.json'),*NEW.glob('MeshRepeater*.json')]
    assert len(ercs)==4 and len(drcs)==8
    for report in ercs:
        assert all(not x['violations'] for x in read(report)['sheets']),report
    for report in drcs:
        data = read(report)
        assert not any(data[k] for k in ('violations','unconnected_items','schematic_parity')),report
    stack = read(STACK/'stack.json')
    for board in CONFIG['v2']['boards']:
        assert stack['boards'][board['name'].title()]['sha256']==sha256(ROOT/board['pcb'])
    return new


def stage():
    verify_design_reports()
    groups = {}
    def add(version,source,sha):
        assert sha256(source)==sha,source
        dest=groups.setdefault(version,{})
        assert source.name not in dest and source.suffix in ('.pdf','.csv')
        dest[source.name]=source
    for ed,info in read(TMP/'checks.json').items():
        v='v1.37' if ed=='MAIN' else 'v2.22'
        add(v,OUT/info['pdf'],info['sha256'])
        if 'csv' in info:
            add(v,OUT/info['csv'],info['csv_sha256'])
    stack_file = OUT/'Mesh_Repeater_v2.22_Stack_R01.pdf'
    shutil.copyfile(STACK/'stack.pdf',stack_file)
    add('v2.22',stack_file,sha256(STACK/'stack.pdf'))
    for v,path in [('v1.1.03',DEV/'review-v1.1/ASSEMBLY_CHECK_R17.json'),
                   ('v2.1.02',DEV/'review-v2.1/assembly-audit-v2.1.02-R03.json')]:
        for name,info in read(path)['files'].items():
            add(v,path.parent/name,info if isinstance(info,str) else info['sha256'])
    assert [len(g) for g in groups.values()]==[2,5,4,7]
    for v,files in groups.items():
        for name,src in files.items():
            if src.suffix=='.pdf':
                with pdf.open(src) as doc:
                    assert not doc.is_repaired
                    for p in doc:
                        assert all(l['kind']==pdf.LINK_GOTO and 0<=l['page']<len(doc)
                                   for l in p.get_links()),(src,p.number)
            else:
                with src.open(encoding='utf-8-sig',newline='') as f:
                    rows=list(csv.DictReader(f,delimiter=';'))
                assert len(rows)=={'v1.37':459,'v2.22':465,'v1.1.03':875,'v2.1.02':930}[v]
                assert len(rows)==len({(r['Аккумулятор'],r['Позиция']) for r in rows})
    for v,project in [('v1.37','v1'),('v2.22','v2')]:
        for name,src in groups[v].items():
            dest=ROOT/project/'docs'/name
            shutil.copyfile(src,dest)
            assert sha256(dest)==sha256(src)
    return groups


def package():
    groups=stage()
    members={v+'/'+name:src.read_bytes() for v,files in groups.items() for name,src in files.items()}
    members['НАЧНИТЕ ЗДЕСЬ.txt']=NOTICE.replace('\n','\r\n').encode('utf-8-sig')
    members['ASSEMBLY_AUDIT_RU.md']=(ROOT/'docs/ASSEMBLY_AUDIT_RU.md').read_bytes()
    checksums=''.join(digest(data).hexdigest()+'  '+name+'\n' for name,data in sorted(members.items()))
    members['SHA256SUMS.txt']=checksums.encode('utf8')
    with ZipFile(ARCHIVE,'w',compression=ZIP_DEFLATED,compresslevel=6) as z:
        for name,data in sorted(members.items()):
            z.writestr(name,data)
    with ZipFile(ARCHIVE,'r') as z:
        assert z.testzip() is None
        assert set(z.namelist())==set(members)
        for name,data in members.items():
            assert z.read(name)==data,name
    print(ARCHIVE,ARCHIVE.stat().st_size,sha256(ARCHIVE))


if __name__ == '__main__':
    package()
