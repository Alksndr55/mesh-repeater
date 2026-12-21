import csv,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
DEV=ROOT/'development/v2-next'
TMP=ROOT/'output/assembly-check/original'
OUT=ROOT/'output/pdf'
sys.path[:0]=[str(DEV),str(DEV/'assembly_v21'),str(ROOT/'tools/project')]
import maps
from circuit_io import children,one,properties,sexpr,value,sha256
CONFIG=json.loads((ROOT/'project.json').read_text('utf-8'))['products']
SPECS={b['name']:b|{'id':k,'version':p['version'],'bom':p['bom']} for k,p in CONFIG.items() for b in p['boards'] if b['schematic']}
PROFILES=('NaIon_COLD','NaIon_NoCOLD','LTO_2S')
maps.WORK=TMP/'maps'
maps.PROJECTS['MAIN']='MeshRepeater_v1'
maps.MOUNTS['MAIN']=maps.MOUNTS['POWER']
maps.DETAILS=()
from functools import lru_cache,partial
base_engine=maps._engine
@lru_cache(maxsize=3)
def engine(b):
    e=base_engine(b)
    e.M1_SIDE_ROWS_ONLY=True
    e.BOARD=ROOT/SPECS[b]['pcb']
    if b=='MAIN': e.WIDTH,e.HEIGHT=2300,2470
    return e
maps._engine=engine
@lru_cache(maxsize=3)
def parts(b):
    cfg=SPECS[b]
    rows={r['Reference']:r for r in csv.DictReader((ROOT/cfg['bom']).open(encoding='utf-8-sig')) if r['Board']==b}
    data={p['ref']:p for p in json.loads((ROOT/cfg['pcb']).with_name('model.json').read_text('utf8'))['parts']}
    fp,outline,raw,_=engine(b)._board()
    assert set(rows)==set(data)==set(fp)
    for it in children(sexpr(raw),'footprint'):
        r=properties(it)['Reference']
        row=rows[r]
        assert value(it[1])==row['Footprint'] and row['Layer']==fp[r]['face']
        assert all(abs(n-float(row[t]))<.0001 for n,t in zip(fp[r]['at'],('X_mm','Y_mm')))
        p=data[r]
        for k,key in zip(PROFILES,('naion','naion_no_cold','lto2s')):
            assert row['Value_'+k]==p.get('value_'+key,p['value']),r
            assert row['MPN_'+k]==p.get('mpn_'+key,p.get('mpn','')),r
            assert (row['Fit_'+k]=='yes')==p.get('fit_'+key,not p.get('dnp',False)),r
    return {r:q for r,q in rows.items() if not r.startswith(('H','NT','TP'))}
def overview(b):
    return engine(b)._render(tuple(r for r,p in parts(b).items() if p['Fit_NaIon_COLD']=='yes'))
if __name__=='__main__':
    for b in SPECS:
        try:
            e=engine(b); fps,outline,raw,digest=e._board()
            print(b,len(parts(b)),outline, [r for r in parts(b) if not fps[r]['models']])
            print(maps._registration(b),overview(b))
        except Exception as x:
            import traceback
            traceback.print_exc()
            print(getattr(x,'stderr',''))
