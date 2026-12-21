"""Diagnostic copies for the handbook only. Compare every pin back to the untouched sources."""
from original import *
import subprocess,shutil,re,os
from circuit_io import netlist, source_files
import pymupdf as pdf
KI=shutil.which("kicad-cli") or os.path.join(os.environ['ProgramFiles'],"KiCad/10.0/bin/kicad-cli.exe")
PAGES={
 'MAIN':['Заряд от панели','Преобразователь и фильтр','Контроллер и модем','Часы и разъёмы','Контроль зависаний','Балансир LTO','Снижение тока на холоде','Измерение тока','Защита батареи'],
 'POWER':['Заряд от панели','Преобразователь и фильтр','Балансир LTO','Снижение тока на холоде','Измерение тока','Соединение с LOGIC','Защита батареи'],
 'LOGIC':['Контроллер и модем','Часы и разъёмы','Контроль зависаний','Соединение с POWER']}
SHORT={'Converter':'Преобразователь','Modules':'Контроллер','RTC_IO':'Часы и GPS','Watchdog':'Контроль зависаний','LTO_Balancer':'Балансир LTO','Thermal':'Ток на холоде','BatteryMonitor':'Измерение тока','BatteryProtection':'Защита батареи','Interconnect':'Соединение плат'}
def prepare(file):
    raw=file.read_text('utf-8-sig')
    # Draw circuits as a reference appendix. Values that change with the cell
    # are represented by a star and linked to the installation table.
    def keep_header(m):
        return m[0] if m[1] in ('Верхняя ячейка','Нижняя ячейка','Плюсовая цепь J8/J12','Средняя точка J12 / только LTO 2S') else ''
    raw=re.sub(r'^\t\(text "([^"\n]*)".*?^\t\)\n',keep_header,raw,flags=re.M|re.S)
    assert not [t for t in children(sexpr(raw),'text') if len(value(t[1]))>40]
    def symbol(m):
        s=m[0]
        ref=re.search(r'\(property "Reference" "([^"]+)"',s)[1]
        s=s.replace('(dnp yes)','(dnp no)')
        s=re.sub(r'^\t\t\(property "(?:MPN|Datasheet)" .*?^\t\t\)\n','',s,flags=re.M|re.S)
        if ref=='R3':
            s=re.sub(r'\(property "Value display 1" "[^"]+"','(property "Value display 1" "*"',s)
        def val(q):
            label=q[1].split(' / DNP')[0]
            if ref in ('C30','R15','R3','R56'):label='*'
            if ref in ('C54','C55','C67','C68'):label='резерв'
            if ref=='M1':label='Nice!Nano'
            if ref=='J12':label='LTO 2S'
            if ref=='J8':label='Na-ion 1S'
            if ref=='U6':label='ATtiny13A'
            if ref=='NT1':label='Медь'
            return '(property "Value" "'+label+'"'
        return re.sub(r'\(property "Value" "([^"]*)"',val,s)
    raw=re.sub(r'^\t\(symbol\n.*?^\t\)\n',symbol,raw,flags=re.M|re.S)
    def sheet(m):
        s=m[0]; title=re.search(r'\(property "Sheetname" "([^"]+)"',s)[1]
        n,name=title.split('. ',1)
        s=s.replace('"Sheetname" "'+title+'"','"Sheetname" "'+n+'. '+SHORT.get(name,name)+'"')
        return s
    raw=re.sub(r'^\t\(sheet\n.*?^\t\)\n',sheet,raw,flags=re.M|re.S)
    return raw
def run():
    for b,cfg in SPECS.items():
        dest=TMP/'sheets'/b
        dest.mkdir(exist_ok=True,parents=True)
        project=ROOT/cfg['schematic']
        for f in source_files(project):
            (dest/f.name).write_text(prepare(f),encoding='utf-8')
        shutil.copyfile(project.with_suffix('.kicad_pro'),dest/project.with_suffix('.kicad_pro').name)
        def exp(kind,*args):
            subprocess.run([KI,'sch','export',kind,*args,dest/project.name],check=True)
        exp('netlist','--format','kicadxml','-o',dest/'doc.xml')
        exp('pdf','--exclude-drawing-sheet','--no-background-color','--exclude-pdf-property-popups','--default-font','Arial','-o',dest/'doc.pdf')
        def circuit(path):
            g=netlist(path)
            return sorted(g['parts']),sorted(sorted(x['endpoints']) for x in g['nets'].values())
        original=TMP/'circuit'/(cfg['id']+'_'+b+'.xml')
        assert circuit(original)==circuit(dest/'doc.xml'),b
        with pdf.open(dest/'doc.pdf') as doc:
            assert len(doc)==len(PAGES[b])
            full=' '.join(p.get_text() for p in doc)
            print(b,len(doc),set(parts(b)).difference(full.split()),flush=True)
            assert all(x not in full for x in ('0x7B','DNP','осциллограф'))
if __name__=='__main__':run()

