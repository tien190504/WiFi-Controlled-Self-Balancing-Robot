"""Compare the assembly B-reps to the released print frame, ignoring STEP entity numbering."""
from pathlib import Path
from functools import lru_cache
import re, hashlib,json,sys
def geometry(path):
    raw=path.read_text(encoding='ascii')
    ids={int(i):''.join(v.split()) for i,v in re.findall(r'^#(\d+)\s*=\s*([^;]+);',raw,re.MULTILINE)}
    @lru_cache(None)
    def digest(index):
        record=re.sub(r'#(\d+)',lambda m:'#'+digest(int(m[1])),ids[index])
        return hashlib.sha256(record.encode()).hexdigest()
    names=[v.split("'")[1] for v in ids.values() if v.startswith("PRODUCT(")][1:]
    solids=[index for index,v in ids.items() if v.startswith("MANIFOLD_SOLID_BREP(")]
    assert len(names)==len(solids)
    assert 'SI_UNIT(.MILLI.,.METRE.)' in ''.join(raw.split())
    signatures={n:{'solid':digest(k),'placement':digest(15+i*4)} for i,(n,k) in enumerate(zip(names[:20],solids[:20]))}
    return signatures
baseline=Path(sys.argv[1] if len(sys.argv)>1 else '../Orbit17_frame.step')
target=Path('Orbit17_Giu_vo.step')
original=geometry(baseline)
actual=geometry(target)
print('Same geometry and placement:',[n for n,v in actual.items() if v==original.get(n)])
assert original==actual and len(original)==20
report={'original':baseline.name,'assembly':target.name,'matching_frame_parts':20,'step_entity_hashes':actual}
Path('frame_check.json').write_text(json.dumps(report,indent=2))
