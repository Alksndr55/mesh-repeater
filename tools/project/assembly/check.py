"""Check the finished original-generation books and write profile-specific parts lists."""
from collections import Counter
from itertools import combinations
from handbook import *


def destination(rect, links, expected):
    center = (rect.tl + rect.br) * .5
    return [l['page'] for l in links if center in l['from']] == [expected]


def normalized(text):
    return ''.join(text.split()).lower()


def check(ed):
    book = json.loads((TMP/(ed+'.json')).read_text('utf8'))
    path = OUT/book['file']
    assert sha256(path) == book['sha256']
    boards = ROLES[ed]
    assert book['boards'] == {b:sha256(ROOT/SPECS[b]['pcb']) for b in boards}
    ps = {r:q for b in boards for r,q in parts(b).items()}
    pages = book['pages']
    loc = {p['id']:i for i,p in enumerate(pages)}
    cards = {r:(i,p['s']) for i,p in enumerate(pages) if 's' in p for r in p['s']['refs']}
    sheets = {r:loc[l[0]] for b in boards for r,l in scheme_labels(b).items()}
    required = Counter(ps.keys())
    assert required == Counter(r for p in pages for r in p.get('refs',[]))
    assert required == Counter(r for p in pages for r in p.get('linked',[]))
    assert required == Counter(r for p in pages for m in p.get('maps',[]) for r in m['selected'])
    assert required == Counter(r for p in pages if 's' in p for r in p['s']['refs'])
    assert set(ps) == set(sheets)
    jumps = pins = count = 0
    err = 0
    with pdf.open(path) as d:
        assert len(d) == len(pages)
        assert set(i for _,_,i in d.get_toc()) == set(range(1,1+len(d)))
        for i,p in enumerate(pages):
            page = d[i]
            im = page.get_pixmap(matrix=pdf.Matrix(.2,.2),colorspace=pdf.csGRAY)
            assert sum(v < 235 for v in im.samples) > 160
            assert not re.search(r'0x7B|\b(DNP|BOM)\b|осциллограф',page.get_text(),re.I),(ed,i)
            links = page.get_links()
            jumps += len(links)
            assert all(l['kind']==pdf.LINK_GOTO and 0<=l['page']<len(d)
                       and l['from'] in page.rect and not l['from'].is_empty for l in links),(ed,i)
            assert not any((a['from']&b['from']).get_area()>0.05 for a,b in combinations(links,2)),(ed,i)
            words = page.get_text('words')
            if p['kind']=='card':
                b = p['s']['board']
                side = normalized(page.get_text(clip=pdf.Rect(819,130,1159,780)))
                assert sorted(p['s']['refs']) == sorted(r for m in p['maps'] for r in m['selected'])
                for m in p['maps']:
                    qa = m['qa']
                    assert set(m['fitted']) == set(qa['visible_body_pixels'])
                    assert all(v>0 for v in qa['visible_body_pixels'].values())
                    assert set(m['empty']) == EMPTY.intersection(m['selected'])
                    assert set(m['label_areas']) == set(m['selected'])
                    assert set(m['pins']) == set(m['selected']) & set(first_pads(p['s']['board']))
                    pins += len(m['pins'])
                    err = max(err,qa['registration_error_px'])
                    for ref,box in m['label_areas'].items():
                        pos = pdf.Rect(box)*page.transformation_matrix
                        assert pos in page.rect
                        written = normalized(' '.join(t[4] for t in words
                            if (pdf.Rect(t[:4]).tl+pdf.Rect(t[:4]).br)*.5 in pos))
                        expected = 'Не паять' if ref in EMPTY else label(b,ref)
                        assert written == normalized(ref+expected), (ed,i+1,ref,written,expected)
                        assert normalized(detail(b,ref)) in side, (ed,i+1,ref)
                        if ref in STARS:
                            assert destination(pos,links,loc['chemistry']),(ed,i,ref)
                targets = {r:sheets[r] for r in p['s']['refs']}
                words = [w for w in words if 820<=w[0]<822]
            elif p['kind']=='index':
                targets = {r:cards[r][0] for r in p['refs']}
            elif p['kind']=='sheet':
                targets = {r:cards[r][0] for r in p['linked']}
                words = [w for w in words if 110<w[1]<715]
            else:
                continue
            for r,target in targets.items():
                assert any(w[4]==r and destination(pdf.Rect(w[:4]),links,target)
                           for w in words),(ed,i+1,r,target+1)
                count += 1
        assert count == len(ps)*3
    summary = dict(pdf=path.name,sha256=book['sha256'],boards=book['boards'],pages=len(pages),
                   cards=sum('s' in p for p in pages),positions=len(ps),links=jumps,
                   checked_ref_links=count,pin_1_markers=pins,registration_error_px=err)
    if ed in ('MAIN','ALL'):
        csvfile = OUT/path.name.replace('Assembly','Variants').replace('.pdf','.csv')
        with csvfile.open('w',encoding='utf-8-sig',newline='') as f:
            w = csv.writer(f,delimiter=';')
            w.writerow(['Аккумулятор','Плата','Позиция','Карта','Узел','Монтаж','Номинал или тип',
                        'Артикул','Посадочное место','Условие установки','Страница'])
            for n,k in enumerate(PROFILES):
                for r in sorted(cards,key=lambda r:(cards[r][0],sorted_ref(r))):
                    page,s = cards[r]
                    b = s['board']
                    row = ps[r]
                    allowed = (r not in EMPTY|{'D5','FL1'} and (s['id'] not in COLD or n==0)
                               and (s['id'] not in LTO and r!='J12' or n==2))
                    assert allowed == (row['Fit_'+k]=='yes'),(b,r,k)
                    optional = s['id'] in OPTIONS
                    status = 'Установить' if allowed else 'По выбору' if optional else 'Не паять'
                    pn = row['MPN_'+k].split(' cut to')[0]
                    if any(s in pn for s in ('TBD','User supplied','not selected')): pn = ''
                    desc = component(b,r,n)[1]
                    if not allowed and not optional: pn = desc = ''
                    notes = {'J8':'Для LTO оставить разъём свободным' if n==2 else 'Подключить батарею к J8',
                             'J12':'Подключить средний провод к контакту 2' if n==2 else '',
                             'J10':'Взять три пары от гребёнки 2×5',
                             'J11':'Снять перемычку перед подключением USB',
                             'D5':'В обычной сборке не паять',
                             'FL1':'В обычной сборке не паять и сохранить NT1. Для фильтра см. карту '+s['code'],
                             'R37':'Установить после прошивки U6',
                             'R56':'Установить и в варианте 0 Ом'}
                    w.writerow([PROF_NAMES[n],b,r,s['code'],s['title'],status,desc,pn,
                                row['Footprint'],notes.get(r,''),page+1])
        with csvfile.open(encoding='utf-8-sig') as f:
            rows = list(csv.DictReader(f,delimiter=';'))
        assert len(rows)==len(ps)*3==len({(r['Аккумулятор'],r['Позиция']) for r in rows})
        assert all((r['Монтаж']=='Не паять') == (not r['Номинал или тип']) for r in rows)
        summary.update(csv=csvfile.name,csv_sha256=sha256(csvfile),rows=len(rows),
                       fitted={k:sum(r['Аккумулятор']==k and r['Монтаж']=='Установить' for r in rows) for k in PROF_NAMES})
    print(ed,summary['pages'],jumps,count,summary.get('fitted'),flush=True)
    return summary


if __name__=='__main__':
    results = {ed:check(ed) for ed in ROLES}
    (TMP/'checks.json').write_text(json.dumps(results,indent=2,ensure_ascii=False),encoding='utf8')
