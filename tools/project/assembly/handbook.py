"""Original board handbooks. Uses only current project.json and the matching KiCad/BOM views."""
from content import *
from sheets import PAGES
from assembly_guide import W,H,INK,MUTED,GREEN,PALE,fonts,text,block,rule,link,button,sorted_ref
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen.canvas import Canvas
from PIL import Image,ImageChops
from contextlib import ExitStack
import math
import pymupdf as pdf
EDITION={'v1.37':'R02','v2.22':'R01'}
STACK=TMP.parent/'originalstack'
ROLES={'MAIN':['MAIN'],'ALL':['POWER','LOGIC'],'POWER':['POWER'],'LOGIC':['LOGIC']}
CODES={'MAIN':'v1','ALL':'v2','POWER':'v2','LOGIC':'v2'}
TITLES={'MAIN':'Сборка одноплатного ретранслятора','ALL':'Сборка двухплатного ретранслятора','POWER':'Плата питания и зарядки','LOGIC':'Контроллер и радиомодем'}
GOLD='#895213'; YELLOW='#fff2ce'
def band(c,x,y,w,h,fill=PALE):
    c.setFillColor(HexColor(fill));c.rect(x,y,w,h,fill=1,stroke=0)
def image(c,path,box):
    im=Image.open(path).convert('RGBA')
    if im.getextrema()[3][0]<255: bounds=im.getbbox()
    else: bounds=ImageChops.difference(im.convert('RGB'),Image.new('RGB',im.size,im.getpixel((0,0))[:3])).point(lambda v:255 if v>22 else 0).getbbox()
    if bounds: im=im.crop(bounds)
    x,y,w,h=box; a=min(w/im.width,h/im.height)
    c.drawImage(ImageReader(im),x+(w-im.width*a)/2,y+(h-im.height*a)/2,im.width*a,im.height*a,mask='auto')
def marker(c,x,y):
    c.setStrokeColor(HexColor('#704125'));c.setLineWidth(1)
    c.setFillColor(HexColor('#ffca56')); c.circle(x,y,6,fill=1)
    c.setFillColor(HexColor('#3c281c'));c.setFont('MeshGuideBold',8);c.drawCentredString(x,y-2.7,'1')
@lru_cache(maxsize=3)
def first_pads(b):
    ans={}
    for fp in children(sexpr(engine(b)._board()[2]),'footprint'):
        ref=properties(fp)['Reference']
        if not (ref.startswith(('U','D','J')) or ref in ('C8','C15','C16','C69','C70','M2','FL1')):continue
        pos=one(fp,'at');x,y=map(float,pos[1:3])
        ang=math.radians(float(pos[3]) if len(pos)>3 else 0)
        pad,=[p for p in children(fp,'pad') if value(p[1])=='1']
        a,d=map(float,one(pad,'at')[1:3])
        ans[ref]=(x+a*math.cos(ang)+d*math.sin(ang),y-a*math.sin(ang)+d*math.cos(ang))
    return ans
def map_panel(c,b,refs,box):
    e=engine(b)
    labels={r:label(b,r) for r in refs}
    m=e.draw_map(c,box,refs,labels,table_link='chemistry',empty_refs=EMPTY)
    px,py,w,h=box
    x0,y0,x1,y1=m['world']; scale=(w-2)/(x1-x0)
    m['pins']={}
    for r in refs:
        if r not in first_pads(b):continue
        x,y=first_pads(b)[r]
        cx=px+1+(x-x0)*scale;cy=py+51+(y1-y)*scale
        if any(e._overlap([cx-6,cy-6,cx+6,cy+6],area)>0 for area in m['label_areas'].values()):
            raise ValueError(f'Caption covers pin 1 of {b}/{r}')
        marker(c,cx,cy)
        m['pins'][r]=(cx,cy)
    m['qa']=maps._check_image(b,tuple(m['fitted']))
    return m
def append_cards(c,s,number,refpage):
    b=s['board']; panels=s['panels']; k=s['id']
    boxes=[(39,85,754,616)] if len(panels)==1 else [(39,85,372,616),(421,85,372,616)]
    info=[map_panel(c,b,p,box) for p,box in zip(panels,boxes)]
    x=821;y=675;w=330
    title='Не паять' if k=='spare' else 'Дополнительная деталь' if k in OPTIONS else 'Что припаять'
    text(c,x,y,title,19,bold=True);y-=36
    for r in s['refs']:
        top=y
        text(c,x,y,r,15,bold=True,color=GREEN)
        y=block(c,x+53,y,w-54,detail(b,r),14,17)
        link(c,refpage[r],x-1,top-5,49,21)
        if r in STARS:link(c,'chemistry',x+51,y+5,w-51,top-y+10)
        rule(c,x,y+7,x+w,y+7);y-=13
    y-=9
    if k in COLD|LTO or (set(s['refs']) & STARS):
        msg='*  '+('Только натрий с COLD' if k in COLD else 'Только LTO 2S' if k in LTO else 'Выбрать аккумулятор')
        msg+=f'   ·   стр. {number["chemistry"]}   ›'
        band(c,x,y-9,w,29,YELLOW);text(c,x+9,y,msg,13,bold=True,color=GOLD);link(c,'chemistry',x,y-9,w,29)
        y-=35
    y=block(c,x,y,w,note(s),15.5,22)-11
    if k in ('cold1','mid','cold5'):
        start=y-5
        if k=='cold1':
            button(c,'Для LTO перейти к защите середины  ›','mid',x,start)
            button(c,'Для натрия без COLD перейти к дросселю  ›','bulk',x,start-27)
            y-=55
        else:
            button(c,'Для натрия перейти к дросселю L1  ›','bulk',x,start)
            y-=26
    if k=='isp':
        band(c,x,y-80,w,92)
        text(c,x+10,y-9,'Для записи через J10',14,bold=True,color=GREEN)
        block(c,x+10,y-31,w-20,'Питание от программатора отключить. Уровни 3,3 В. Сначала watchdog.hex, затем LFUSE 0x73 и HFUSE 0xFB.',13,17)
        y-=92
    assert y>125,(k,b,y)
    if any(v['pins'] for v in info):
        marker(c,x+7,120)
        text(c,x+21,115,'Первый контакт на плате',13,color=MUTED)
    text(c,x,89,'Нажмите на позицию в списке для перехода к схеме.',12,color=MUTED)
    return info
def colors(c,txt,x,y,w,dest=None):
    text(c,x,y,txt,15,bold=True,color=GREEN if dest else INK)
    if dest:link(c,dest,x,y-6,w,23)
def chemistry(c,refs):
    text(c,40,686,'Выберите один столбец и следуйте ему до конца сборки. Нажмите на позицию слева, чтобы открыть карту.',16,color=MUTED)
    cols=[40,344,608,910,1151]
    band(c,40,622,1111,43,'#143d33')
    for x,s in zip(cols,['Место на плате',*PROF_NAMES]):text(c,x+12,636,s,16,bold=True,color='#FFFFFF')
    t=[
        ('R3 · напряжение заряда','feedback','R3'),('C30 · зарядник','feedback','C30'),
        ('R15 · отключение','enable','R15'),('R56 · ток на холоде','diodes','R56'),
        ('Узел COLD · P14–P18','cold1',['Паять','Не паять','Не паять']),
        ('Защита середины · F2, D7','mid',['Не паять','Не паять','Паять']),
        ('Балансир · P20 и P21','lower',['Не паять','Не паять','Паять']),
        ('J8 · колодка на 2 контакта','pack',['Паять','Паять','Паять, оставить свободной']),
        ('J12 · колодка на 3 контакта','pack',['Не паять','Не паять','Паять']),
        ('Куда подключить батарею','start',['J8','J8','J12 · с серединой'])]
    for i,(name,key,values) in enumerate(t):
        y=594-i*36
        if i%2==0:band(c,40,y-10,1111,36,'#edf5f2')
        colors(c,name,52,y,282,key)
        if isinstance(values,str):
            values=[component(refs[values]['Board'],values,i)[0] for i in range(3)]
        for x,v in zip(cols[1:],values):text(c,x+12,y,v,15,bold=i<4 or i==9,color=MUTED if v=='Не паять' else INK)
        rule(c,40,y-10,1151,y-10)
    text(c,41,216,'Важно при пайке',18,bold=True,color=GREEN)
    block(c,41,189,521,'R75, R76 и R77 — по 0 Ом. На R56 тоже нужна деталь, даже когда в таблице стоит 0 Ом. C54, C55, C67 и C68 оставьте свободными.',16,23)
    text(c,610,216,'Заряд от панели',18,bold=True,color=GREEN)
    block(c,610,189,540,'COLD уменьшает ток при охлаждении платы. Полностью заряд он не отключает. При температуре вне допустимого для батареи диапазона отсоедините панель.',16,23)
    band(c,40,78,1111,42,YELLOW)
    text(c,53,92,'Подключайте только один аккумулятор. Для LTO используйте три провода. Балансир не отключает отдельную ячейку.',15,bold=True)
def welcome(c,edition,boards,ns):
    main=edition=='MAIN';logic=edition=='LOGIC'
    source=STACK/'assembled.png' if edition=='ALL' else overview(edition)
    image(c,source,(562,240,575,465))
    cap={'MAIN':'MAIN · Вид со стороны деталей, вариант Na-ion с COLD.',
         'ALL':'Сборка LTO 2S. Плата питания снизу, экран посередине, плата управления сверху.',
         'POWER':'Вид со стороны деталей, вариант Na-ion с COLD.',
         'LOGIC':'Вид со стороны деталей. В собранном устройстве эта сторона обращена к экрану.'}[edition]
    block(c,564,209,575,cap,14,20,color=MUTED)
    rows=[]
    if not logic:rows+=[('Выберите аккумулятор','Для натрия есть два варианта. Для LTO нужны две ячейки и провод от их середины.','chemistry')]
    if main or 'POWER' in boards:rows+=[('Питание и заряд','Начните с мелких деталей преобразователя и зарядника. Дроссели и разъёмы ставьте позже.','menuP')]
    if main or 'LOGIC' in boards:rows+=[('Управление и радиосвязь','Сначала установите обвязку модулей, затем сам модем и контроллер Nice!Nano.','menuL')]
    if not main:rows+=[('Как соединить платы','Сложите POWER, экран и LOGIC. Стойки и порядок установки показаны на рисунках.','stack1')]
    if len(rows)<4:rows+=[('Первое включение','Подключите антенну и аккумулятор. Для USB снимите перемычку J11.','start')]
    y=668
    for i,(title,body,dest) in enumerate(rows):
        text(c,39,y,f'{i+1:02}',18,bold=True,color=GREEN)
        text(c,89,y,title+'   ›',20,bold=True)
        link(c,dest,39,y-8,489,33)
        block(c,89,y-28,437,body,16,22,color=MUTED)
        y-=116
    band(c,39,76,W-78,85)
    text(c,54,132,'Как читать карту',17,bold=True,color=GREEN)
    marker(c,61,103)
    s='Цифра 1 отмечает первый контакт. На каждом рисунке видны только детали этого шага.'
    if not logic:s+=' Звёздочка открывает таблицу батарей.'
    text(c,78,98,s,15)
def menu(c,group,number):
    text(c,40,683,'Нажмите на название узла. Справа указан номер страницы.',16,color=MUTED)
    rows=(len(group)+1)//2
    for i,s in enumerate(group):
        col,row=divmod(i,rows); x=40+col*565;y=638-row*34
        color=GOLD if s['id'] in COLD|LTO|OPTIONS else GREEN
        text(c,x,y,s['code'],14,bold=True,color=color)
        name=s['title']
        if s['id'] in COLD:name='COLD  ·  '+name
        if s['id'] in LTO:name='LTO  ·  '+name
        if s['id'] in OPTIONS:name+='  ·  по желанию'
        text(c,x+49,y,name,14,bold=True)
        text(c,x+493,y,str(number[s['id']]),14,color=MUTED)
        rule(c,x,y-9,x+532,y-9);link(c,s['id'],x,y-8,532,29)
    y=115
    if group[0]['code'][0]=='P':
        band(c,39,79,1112,56)
        text(c,55,101,'*   Для натрия без COLD пропустите карты P14–P21. Для натрия с COLD пропустите P19–P21. Для LTO пропустите P14–P18.',15,bold=True,color=GREEN)
        link(c,'chemistry',39,79,1112,56)
    else:
        text(c,40,158,'Разъёмы J3 и J5',17,bold=True)
        block(c,40,128,1020,'J3 предназначен для I²C, J5 — для последовательного порта. У этих двух разъёмов питание и минус расположены в разном порядке. Смотрите карту внешних разъёмов.',16,23,color=MUTED)
        link(c,'ports',40,83,1030,90)
def startup(c,m):
    unit='' if m else ' на POWER'
    rows=[
      ('Антенна','Подсоедините антенну к резьбовому разъёму J13.'+('' if m else ' Платы уже должны быть соединены через окно в экране.')),
      ('Перемычка питания','При отключённых USB, батарее и панели наденьте колпачок на оба штыря J11'+unit+'.'),
      ('Один аккумулятор','Для натрия используйте J8. Контакт 1 — плюс, 2 — минус. Для LTO используйте только J12. Контакт 1 — плюс, 2 — середина, 3 — минус.'),
      ('Солнечная панель','Подключите панель к J7 последней. Контакт 1 — плюс, 2 — минус. Перед снятием батареи сначала отключите панель. Не оставляйте плату с одной панелью без аккумулятора.')]
    y=666
    for i,(title,body) in enumerate(rows,1):
        text(c,41,y,f'{i:02d}',22,bold=True,color=GREEN);text(c,106,y,title,22,bold=True)
        y=block(c,106,y-32,996,body,18,24)-31
    band(c,40,97,W-80,96,YELLOW)
    text(c,56,154,'Перед подключением USB снимите перемычку J11'+unit+'.',21,bold=True)
    text(c,56,120,'Иначе можно повредить стабилизатор Nice!Nano. Верните перемычку только после отключения USB.',16)
@lru_cache(maxsize=3)
def scheme_labels(b):
    # Text anchors in the KiCad file disambiguate e.g. U2 pin L1 vs the charge inductor L1.
    directory=TMP/'sheets'/b
    base=directory/Path(SPECS[b]['schematic']).name
    sheets={1:base}
    for node in children(sexpr(base.read_text('utf8')),'sheet'):
        p=properties(node); sheets[int(p['Sheetname'].split('.')[0])]=directory/p['Sheetfile']
    ans={}
    with pdf.open(directory/'doc.pdf') as doc:
        for i,path in sheets.items():
            raw=sexpr(path.read_text('utf8'));page=doc[i-1]
            for sym in children(raw,'symbol'):
                r=properties(sym)['Reference']
                if r not in parts(b):continue
                field=next(q for q in children(sym,'property') if value(q[1])=='Reference')
                x,y=[float(v)*72/25.4 for v in one(field,'at')[1:3]]
                def err(w):return math.hypot((w[0]+w[2])/2-x,(w[1]+w[3])/2-y)
                w=min([w for w in page.get_text('words') if w[4]==r],key=err)
                assert err(w)<16,(b,r,w,err(w))
                assert r not in ans
                ans[r]=(f'sch{b}{i}',w[:4])
    assert ans.keys()==parts(b).keys()
    return ans
def header(c,version,i,total,p):
    text(c,39,H-32,'MESH REPEATER    /    '+version,13,bold=True,color=GREEN)
    text(c,750,H-32,'Инструкция по сборке   ·   '+EDITION[version],13,color=MUTED)
    text(c,1063,H-32,f'{i} / {total}',13,bold=True,color=MUTED)
    rule(c,39,H-45,W-39,H-45)
    text(c,39,H-73,p['section'],14,bold=True,color=GREEN)
    text(c,37,H-113,p['title'],31,bold=True)
def footer(c,pages,i,version,number):
    rule(c,39,55,W-39,55)
    x=39
    for name,dest in [('Начало','cover'),('Питание','menuP'),('Связь','menuL'),('Батарея *','chemistry'),('Экран','stack1'),('Первый пуск','start'),('Найти деталь','find1'),('Схемы','circuits')]:
        if dest not in number or pages[i]['id']==dest: continue
        x+=button(c,name,dest,x,29)+22
    assert x<782,x
    if i:button(c,'‹  Назад',pages[i-1]['id'],791,29)
    if i+1<len(pages):button(c,'Далее  ›',pages[i+1]['id'],886,29)
    text(c,1014,29,f'{version}  ·  {i+1} / {len(pages)}',11,color=MUTED)
def index(c,p,owner,number):
    text(c,40,682,'Нажмите на строку, чтобы увидеть деталь на плате.'+(' Звёздочка означает выбор по аккумулятору.' if 'chemistry' in number else ''),15,color=MUTED)
    refs=p['refs']
    count=(len(refs)+2)//3
    for i,r in enumerate(refs):
        col,row=divmod(i,count);x=40+col*376;y=641-row*30
        s=owner[r]
        txt='Не паять' if r in EMPTY else label(s['board'],r)
        if s['id'] in OPTIONS:txt+=' · опция'
        if s['id'] in COLD:txt+=' · COLD'
        if s['id'] in LTO:txt+=' · LTO'
        assert pdfmetrics.stringWidth(txt,'MeshGuide',13)<169,(r,txt)
        text(c,x,y,r,14,bold=True)
        text(c,x+59,y,txt,13,color=GOLD if r in EMPTY or r in STARS else MUTED)
        text(c,x+231,y,f'{s["code"]}   ·   стр. {number[s["id"]]}  ›',13,bold=True,color=GREEN)
        rule(c,x,y-8,x+347,y-8);link(c,s['id'],x,y-8,342,26)
    x=40
    for k in range(1,4):
        if 'find'+str(k) in number and p['id']!='find'+str(k):x+=button(c,'Список деталей  ·  часть '+str(k)+'  ›','find'+str(k),x,82)+38
def sheet_menu(c,boards,number):
    text(c,40,678,'На схеме нажмите на позицию детали, чтобы открыть её монтажную карту.',16,color=MUTED)
    for n,b in enumerate(boards):
        x=40+n*568
        text(c,x,630,b,18,bold=True,color=GREEN)
        for i,title in enumerate(PAGES[b],1):
            t=f'sch{b}{i}';y=586-(i-1)*47
            text(c,x,y,f'{i:02d}',16,bold=True,color=MUTED);text(c,x+50,y,title,17,bold=True)
            text(c,x+431,y,f'стр. {number[t]}   ›',14,color=GREEN)
            rule(c,x,y-12,x+525,y-12);link(c,t,x,y-10,520,35)
    if len(boards)==1:
        image(c,overview(boards[0]),(625,196,470,425))
        text(c,630,166,'Сторона деталей'+('   ·   Na-ion с COLD' if boards[0]!='LOGIC' else ''),15,color=MUTED)
    band(c,39,76,1112,66)
    t='Схемы показывают все узлы платы. Порядок пайки и комплектацию смотрите на монтажных картах.'
    if boards!=['LOGIC']:t+=' Для R3, R15, R56 и C30 нажмите на звёздочку в схеме или откройте раздел «Батарея».'
    block(c,53,117,1080,t,15,21)
def sheet_bottom(c,p,number):
    b=p['board']; i=p['num']
    notes={'Заряд от панели':'R3, C30 и R56 выбирают вместе по типу батареи. R77 всегда 0 Ом.',
           'Преобразователь и фильтр':'R15 выбирают по типу батареи. C54, C55, C67, C68 и D5 в обычной сборке не паять.',
           'Контроллер и модем':'Без фильтра FL1 оставьте перемычку NT1 целой. Перед подключением USB снимите J11.',
           'Часы и разъёмы':'На J3 первым идёт питание, на J5 — минус. Установите батарейку часов после пайки.',
           'Контроль зависаний':'J10 — шесть контактов. Программирование без R37. Для watchdog v1.00 нужны LFUSE 0x73 и HFUSE 0xFB.',
           'Балансир LTO':'Только LTO 2S. Подключите середину батареи к контакту 2 разъёма J12.',
           'Снижение тока на холоде':'Только Na-ion с COLD. Для двух других вариантов R56 ставят на 0 Ом, детали на этом листе не паяют.',
           'Измерение тока':'В эту версию ставят INA219 и резистор R71 на 0,1 Ом.',
           'Защита батареи':'F1 и D6 нужны для всех вариантов. F2 и D7 ставят только для LTO.',
           'Соединение с LOGIC':'Короткие концы J101 вставьте в POWER. Контакт 1 отмечен квадратом.',
           'Соединение с POWER':'Квадратная площадка J201 — контакт 1. При соединении плат совместите метки «1» на J101 и J201.'}
    t=notes[p['title']]
    band(c,39,76,W-78,42)
    text(c,52,90,t,14,bold=True,color=GREEN)
    if i in (1,2) and b!='LOGIC':
        button(c,'*   Таблица   ›','chemistry',1030,90)
def add_native(d,i,src,p,owners,number):
    b=p['board'];n=p['num']
    sheet=src[n-1]
    extent=engine(b)._union([v[1] for v in sheet.get_bboxlog() if v[0]!='ignore-text' and (n!=1 or v[1][1]<535)])
    clip=pdf.Rect(extent)+(-6,-6,6,6)
    if n==1:assert clip.y1<545
    scale=min((W-82)/clip.width,565/clip.height)
    mid=pdf.Point(W/2,423)
    view=pdf.Rect(mid.x-clip.width*scale/2,mid.y-clip.height*scale/2,mid.x+clip.width*scale/2,mid.y+clip.height*scale/2)
    target=d[i]
    matrix=clip.torect(view)
    target.show_pdf_page(view,src,n-1,clip=clip)
    linked=[]
    for r,(key,w) in scheme_labels(b).items():
        if key!=p['id']:continue
        pos=pdf.Rect(w)*matrix
        area=pos+(-1.3,-1.2,1.3,1.2)
        assert area in view,(r,area,view)
        target.insert_link({'kind':pdf.LINK_GOTO,'page':number[owners[r]['id']]-1,'from':area,'to':pdf.Point()})
        linked.append(r)
    if b!='LOGIC':
        for w in sheet.get_text('words'):
            if w[4]=='*':
                area=pdf.Rect(w[:4])*matrix+(-3,-.25,3,1)
                target.insert_link({'kind':pdf.LINK_GOTO,'page':number['chemistry']-1,'from':area,'to':pdf.Point()})
    return linked
def build(edition):
    boards=ROLES[edition];main=edition=='MAIN';version=CONFIG[CODES[edition]]['version']
    ps={r:v for b in boards for r,v in parts(b).items()}
    rc={r:v[0] for b in boards for r,v in scheme_labels(b).items()}
    steps=[s for b in boards for s in stages(b)]
    owners={r:s for s in steps for r in s['refs']}
    assert len(owners)==len(ps)==sum(len(s['refs']) for s in steps)
    byletter={a:[s for s in steps if s['code'][0]==a] for a in ('P','L')}
    pages=[]
    def add(key,kind,title,section='',**meta):
        pages.append(dict(id=key,kind=kind,title=title,section=section,**meta))
    add('cover','cover',TITLES[edition],'   /   '.join(boards) if edition!='ALL' else 'POWER   /   SHIELD   /   LOGIC')
    if byletter['P']:add('chemistry','battery','Что паять для своего аккумулятора','ВЫБОР КОМПЛЕКТАЦИИ')
    for a,title in [('P','Питание и заряд'),('L','Управление и радиосвязь')]:
        if byletter[a]:add('menu'+a,'menu',title,'МОНТАЖНЫЕ КАРТЫ   /   '+byletter[a][0]['board'],letter=a)
    for s in steps:
        add(s['id'],'card',s['title'],s['board']+'    /    КАРТА '+s['code']+'    /    '+category(s),s=s)
    if not main:
        add('stack1','stack','Соединение плат и экрана',num=1)
        add('stack2','stack','Собранный ретранслятор',num=2)
    add('start','start','Первое включение','ПОСЛЕ ПАЙКИ')
    rr=sorted(ps,key=sorted_ref)
    groups=math.ceil(len(rr)/54); size=math.ceil(len(rr)/groups)
    for n in range(groups):
        add('find'+str(n+1),'index','Где припаять деталь'+(f'   ·   Часть {n+1} из {groups}' if groups>1 else ''),'УКАЗАТЕЛЬ ДЕТАЛЕЙ',refs=rr[n*size:(n+1)*size])
    add('circuits','schemes','Электрические схемы','СПРАВОЧНЫЕ ЛИСТЫ')
    for b in boards:
        for i,title in enumerate(PAGES[b],1):add(f'sch{b}{i}','sheet',title,f'{b}   /   СХЕМА {i:02d}   /   Нажмите на позицию для перехода к карте',board=b,num=i)
    number={p['id']:i+1 for i,p in enumerate(pages)}
    assert len(number)==len(pages)
    path=TMP/(edition+'-base.pdf')
    c=Canvas(str(path),pagesize=(W,H),pageCompression=1)
    c.setTitle('Mesh Repeater '+version+'  /  '+TITLES[edition]); c.setAuthor('@Alksndritm')
    for i,p in enumerate(pages):
        k=p['kind'];c.bookmarkPage(p['id'])
        if k!='stack':header(c,version,i+1,len(pages),p)
        if k=='cover':welcome(c,edition,boards,number)
        elif k=='menu':menu(c,byletter[p['letter']],number)
        elif k=='battery':chemistry(c,ps)
        elif k=='card':p['maps']=append_cards(c,p['s'],number,rc)
        elif k=='index':index(c,p,owners,number)
        elif k=='start':startup(c,main)
        elif k=='schemes':sheet_menu(c,boards,number)
        elif k=='sheet':sheet_bottom(c,p,number)
        footer(c,pages,i,version,number)
        c.showPage()
    c.save()
    filename='Mesh_Repeater_'+version+'_Assembly'+('_'+edition if edition in ('POWER','LOGIC') else '')+'_'+EDITION[version]+'.pdf'
    result=OUT/filename
    with ExitStack() as context:
        d=context.enter_context(pdf.open(path))
        native={b:context.enter_context(pdf.open(TMP/'sheets'/b/'doc.pdf')) for b in boards}
        if not main:stack=context.enter_context(pdf.open(STACK/'stack.pdf'))
        toc=[]
        for i,p in enumerate(pages):
            k=p['kind'];title=p['title']
            if k=='stack': d[i].show_pdf_page(d[i].rect,stack,p['num']-1)
            if k=='sheet':
                p['linked']=add_native(d,i,native[p['board']],p,owners,number)
                title=p['board']+'  ·  '+title
            if k=='card': title=p['s']['code']+'  ·  '+title
            if k=='card' and (not i or pages[i-1]['kind']!='card' or pages[i-1]['s']['code'][0]!=p['s']['code'][0]):
                toc.append([1,'Пайка  ·  '+('Питание' if p['s']['code'][0]=='P' else 'Управление и связь'),i+1])
            toc.append([2 if k in ('card','sheet') else 1,title,i+1])
        d.set_toc(toc)
        d.save(result,garbage=4,deflate=True)
    print(edition,filename,len(steps),len(ps),len(pages),round(result.stat().st_size/1e6,1),flush=True)
    report={'file':filename,'version':version,'pages':pages,'sha256':sha256(result),'boards':{b:sha256(ROOT/SPECS[b]['pcb']) for b in boards}}
    (TMP/(edition+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
if __name__=='__main__':
    OUT.mkdir(exist_ok=True,parents=True)
    fonts()
    for ed in sys.argv[1:] or ROLES: build(ed)
