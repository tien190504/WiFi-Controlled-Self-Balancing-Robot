"""Kinematic sampling after undoing the four long screws. Coordinates in mm."""
from frame21 import *
from OCP.gp import gp_Circ
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipe
from scipy.optimize import brentq
import re

def form(points,shape=False):
    diameter=3.6
    radii=[7,9,9,9]
    tag='service'
    path=BRepBuilderAPI_MakeWire()
    p=np.array(points,dtype=float)
    def pt(a):return gp_Pnt(*a)
    def unit(a):return a/np.linalg.norm(a)
    if not isinstance(radii,list): radii=[radii]*(len(p)-2)
    assert len(radii)==len(p)-2 and (not radii or min(radii)>diameter/2)
    total=0.
    def segment(first,last,along):
        assert (last-first).dot(along)>1e-4,(tag,first,last)
        path.Add(BRepBuilderAPI_MakeEdge(pt(first),pt(last)).Edge())
        return float(np.linalg.norm(last-first))
    start=p[0]
    for i,r in enumerate(radii,1):
        a,b,c=p[i-1:i+2]
        f,g=unit(b-a),unit(c-b)
        angle=math.acos(np.clip(f.dot(g),-1,1))
        d=r*math.tan(angle*.5)
        s,e=b-d*f,b+d*g
        center=b+unit(g-f)*r/math.cos(angle*.5)
        mid=center-unit(g-f)*r
        total+=segment(start,s,f)
        arc=GC_MakeArcOfCircle(pt(s),pt(mid),pt(e)).Value()
        path.Add(BRepBuilderAPI_MakeEdge(arc).Edge())
        total+=angle*r
        start=e
    total+=segment(start,p[-1],unit(p[-1]-p[-2]))
    if not shape:return total
    circle=gp_Circ(gp_Ax2(pt(p[0]),gp_Dir(*(p[1]-p[0]))),diameter/2)
    profile=BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(circle).Edge()).Wire()
    pipe=BRepOffsetAPI_MakePipe(path.Wire(),BRepBuilderAPI_MakeFace(profile).Face())
    pipe.Build()
    assert pipe.IsDone(),tag
    s=pipe.Shape()
    assert abs(vol(s)/(math.pi*(diameter/2)**2*total)-1)<.0001,tag
    return s
def controls(z,width,openplug):
    zz=114+z
    c=zz-.31*z
    d=c-10-.35*z
    e=d-.26*z
    return [(2,68+openplug,zz),(2,80,zz),(2-width,80,c),(2-width,45,d),(2,45,e),(2,45,78)]
length=form(controls(0,39,0))
def position(z,openplug):
    root=brentq(lambda width: form(controls(z,width,openplug))-length,19 if z<48 else 1,43)
    pts=controls(z,root,openplug)
    assert abs(form(pts)-length)<1.e-6
    return pts
poses=[(i,0) for i in range(0,79,6)]+[(78,2),(78,4)]
for z,gap in poses:
    path=position(z,gap)
    print(z,gap,round(path[2][0],2),flush=True)

meta=json.loads(Path('groups.json').read_text(encoding='utf-8'))
step=Path('Orbit17_Giu_vo.step')
names=re.findall(r"PRODUCT\(\s*'([^']+)'",step.read_text('ascii'))[1:]
assert list(meta)==names
reader=STEPControl_Reader()
assert reader.ReadFile(str(step))==IFSelect_RetDone
reader.TransferRoots()
shape=reader.OneShape()
it=TopExp_Explorer(shape,TopAbs_SOLID)
parts={}
for name in meta:
    assert it.More()
    parts[name]=it.Current()
    it.Next()
assert not it.More()
remove=[n for n in parts if n.startswith('Screw_M3x100_Stack_')]
move=[n for n in parts if meta[n]['level']==3 or n in ['Cable_Pack_Switch','Cable_Switch_Node','Cable_Pack_Node']]
base=[n for n in parts if n not in remove+move+['Cable_Service']]
bounds0={n:bounds(s) for n,s in parts.items()}
assert len(remove)==4 and all(abs(bounds0[n][1,2]-126.5)<1e-4 for n in remove)
assert abs(bounds0['cover'][1,2]-154.2)<1e-4 and abs(bounds0['batteryDeck'][0,2]-65)<1e-4
assert abs(bounds0['Plug_free'][1,1]-68)<1e-4
assert abs(bounds0['Plug_fixed'][1,1]-58)<1e-4
assert abs(vol(parts['Cable_Service'])-math.pi*1.8**2*length)<.005
report={'lifted':move,'removed':remove,'length_mm':length,'snapshots':[]}
for z,gap in poses:
    pts=position(z,gap)
    cable=form(pts,True)
    assert BRepCheck_Analyzer(cable).IsValid()
    moving={n:movePart(parts[n],[0,gap if n=='Plug_free' else 0,z]) for n in move}
    solids={**{n:parts[n] for n in base},**moving,'Cable_Service':cable}
    box={n:bounds0[n]+np.array([0,gap if n=='Plug_free' else 0,z]) if n in move else bounds0[n] for n in solids}
    box['Cable_Service']=bounds(cable)
    pairs=list(itertools.product(base,move))+[('Cable_Service',n) for n in base+move]
    if gap>0:pairs+=[('Plug_free',n) for n in move if n!='Plug_free']
    issues=[]
    for i,j in pairs:
        if np.min(np.minimum(box[i][1],box[j][1])-np.maximum(box[i][0],box[j][0]))<=1e-6:continue
        op=BRepAlgoAPI_Common(solids[i],solids[j])
        assert op.IsDone()
        cm=abs(vol(op.Shape()))
        if cm>1.e-5:issues.append([i,j,cm])
    print('Lift',z,'plug shift',gap,'pairs',len(pairs),'issues',issues,flush=True)
    assert not issues
    report['snapshots'].append(dict(lift=z,plug_shift=gap,polyline=pts,route_length=form(pts),pairs=len(pairs),collisions=issues))
mesh=stl(cable,'/tmp/open.stl')
assert mesh.is_volume
Path('service_mesh.json').write_text(json.dumps(dict(position=mesh.vertices.round(5).flatten().tolist(),faces=mesh.faces.flatten().tolist())))
Path('opening.json').write_text(json.dumps(report,indent=2))
