from original import *
# One step = one small area, or two close-ups of related but separated groups.
P=[
('converter','Преобразователь на 3,3 В','U2 C12 C52 C13 C14'),
('spare','Свободные места под конденсаторы','C54 C55 C67 C68'),
('enable','Порог отключения','R76 R15 R16 R75 R13 R14 R17'),
('inductor','Дроссель преобразователя','L2'),
('charger','Заряд от солнечной панели','U1 C2 C3 C1 Q1'),
('mppt','Настройка зарядника','R7 R8 R9 R5 C5 C7'),
('feedback','Напряжение заряда','R77 R3 R4 C30 C4 R6 C6'),
('diodes','Диоды и ток заряда','D1 D2 R1 R56'),
('measure','Измерение тока батареи','U12 R71 R72 R73 C63 C64'),
('protect','Защита входа батареи','F1 D6'),
('filter','Резисторы фильтра питания','R40 R41'),
('damp','Защита выхода питания','D5'),
('led','Индикаторы зарядки','D3 R10 D4 R11'),
('cold1','Снижение тока на холоде','U10 C60 C61 R59 R61 R70'),
('cold2','Резисторы датчика температуры','R60 R63 R69 R62 R64 R65 C62'),
('cold3','Управление током','R57 R68 R66 R67 Q5'),
('cold4','Ключи зарядника','Q4 Q6 Q7 R58'),
('cold5','Датчик температуры','U11 TH1'),
('mid','Средний провод батареи','F2 D7'),
('lower','Балансир нижней ячейки','U9 R51 R52 R53 R54 C59'),
('upper','Балансир верхней ячейки','U8 R47 R48 R49 R50 C58'),
('bulk','Вход зарядника и дроссель','C8 L1'),
('lc','Дроссели фильтра питания','L3 L4'),
('bank1','Первая пара конденсаторов','C15 C69'),
('bank2','Вторая пара конденсаторов','C16 C70'),
('jump','Перемычка питания','J11'),
('solar','Разъём солнечной панели','J7'),
('pack','Разъёмы аккумулятора','J8 J12'),
('pins','Штыри между платами','J101')]
L=[
('nano','Питание и сброс Nice!Nano','C21 C22 C65 R33'),
('sensing','Напряжение аккумулятора','R27 R28 C25'),
('radio','Питание модема','FB1 C23 C24'),
('data','Связь контроллера с модемом','R23 R24 R25 | R26 R35'),
('keys','Кнопки управления','SW1 R31 C26 | SW2'),
('transmit','Режим передачи','R21'),
('rf','Фильтр антенны','FL1'),
('modem','Радиомодем HT-RA62','M2'),
('sma','Разъём антенны','J13'),
('timer','Контроль зависаний','U6 C33 R36 R38 R39'),
('isp','Программатор и сброс','J10 R37'),
('rtc','Часы и подтяжки шины','U4 R29 R30 C27'),
('gps1','Питание GPS','Q2 Q3 R42 R43 R44'),
('gps2','Связь с GPS','U7 R45 R46 C56 C57'),
('gps3','Разъём GPS','J4'),
('ports','Внешние разъёмы','J3 | J5'),
('holder','Батарейка часов','BT1'),
('module','Контроллер Nice!Nano','M1'),
('socket','Ответная колодка','J201')]
def stages(b):
    def make(seq,letter):
        return [dict(id=key,title=name,code=letter+f'{n:02}',board=b,refs=s.replace('|','').split(),
                     panels=[p.split() for p in s.split('|')]) for n,(key,name,s) in enumerate(seq,1)]
    a=make(P,'P'); z=make(L,'L')
    if b=='MAIN':return a[:-1]+z[:-1]
    return a if b=='POWER' else z
EMPTY={'C54','C55','C67','C68'}
if __name__=='__main__':
    from concurrent.futures import ThreadPoolExecutor
    todo=[]
    for b in SPECS:
        tasks=stages(b)
        rr=[r for s in tasks for r in s['refs']]
        assert len(rr)==len(set(rr)) and set(rr)==set(parts(b)),(b,set(parts(b))^set(rr))
        e=engine(b)
        for s in tasks:
            for g in s['panels'] if s['id']!='spare' else []:
                todo.append((e,tuple(g)))
        print(b,len(rr),len(tasks))
    def go(t):
        e,group=t
        f=e._render(group)
        print(f.parent.parent.parent.name,f.name,flush=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(go,todo))
