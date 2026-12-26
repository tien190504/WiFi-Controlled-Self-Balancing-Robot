"""Validate each rigid animated pose against the original STEP solids using OpenCascade.
Run in Python with cadquery-ocp-novtk installed, or in the local balance17-cad Docker image.
"""
from choreography import *
from OCP.STEPControl import STEPControl_Reader
from OCP.IFSelect import IFSelect_RetDone
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_SOLID
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.gp import gp_Trsf,gp_Ax1,gp_Pnt,gp_Vec,gp_Dir
from OCP.TopLoc import TopLoc_Location
from OCP.GProp import GProp_GProps
from OCP.BRepGProp import BRepGProp
from multiprocessing import get_context
import argparse,re,sys,time
parser=argparse.ArgumentParser()
parser.add_argument('--step',type=Path,default=DEFAULT.parent/'Orbit17_Giu_vo.step')
parser.add_argument('--fps',type=int,default=30)
parser.add_argument('--workers',type=int,default=4)
parser.add_argument('--report',type=Path)
options=parser.parse_args()
def solids():
    raw=options.step.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==M['source']['step_sha256']
    keys=re.findall(r"= PRODUCT\('([^']+)'",raw.decode('ascii',errors='replace'))[1:]
    reader=STEPControl_Reader()
    assert reader.ReadFile(str(options.step))==IFSelect_RetDone
    reader.TransferRoots()
    ex=TopExp_Explorer(reader.OneShape(),TopAbs_SOLID)
    shapes={}
    for k in keys:
        assert ex.More()
        shape=ex.Current()
        bb=Bnd_Box()
        BRepBndLib.AddOptimal_s(shape,bb,False,False)
        bound=bb.Get()
        exp=sum(bounds([k]),[])
        assert max(abs(x-y) for x,y in zip(bound,exp))<.08,(k,bound,exp)
        shapes[k]=shape
        ex.Next()
    assert not ex.More() and set(shapes)==set(PARTS)
    return shapes

def candidates(box,move,names):
    a,b=box
    for n in names:
        c,d=bounds([n])
        if all(min(b[i]+max(0,move[i]),d[i])-max(a[i]+min(0,move[i]),c[i])>.0001 for i in range(3)):
            yield n

def check(shot):
    k=shot['key']
    if k not in INDEX or not axis(k) or k=='lift_78':return None
    moveaxis='XYZ'.index(axis(k)[1])
    direction=1 if axis(k)[0]=='+' else -1
    move=[0,0,0]
    move[moveaxis]=direction*shot['distance']
    spin=INDEX[k]['method']=='unscrew'
    rigid=group(k)
    fixed=set(shot['visible'])-rigid
    if k=='release_plug':fixed.discard('Cable_Service')
    n=shot['last']-shot['first']
    samples=sorted(set(ease((i/n-.14)/.72) for i in range(n+1))-{0.})
    count=0
    contacts=[]
    for piece in sorted(rigid):
        base=[0,0,78 if k in ('upper_shell','release_plug') else 0]
        rbox=bounds([piece])
        ctr=PARTS[piece]['bbox']['center_mm']
        if spin:
            # Worst-case radial hull of a rotating nut or bolt.
            radial=math.sqrt(sum((rbox[1][i]-ctr[i])**2 for i in range(3) if i!=moveaxis))
            for i in range(3):
                if i!=moveaxis:rbox[0][i],rbox[1][i]=ctr[i]-radial,ctr[i]+radial
        box=[[p[i]+base[i] for i in range(3)] for p in rbox]
        partners=sorted(candidates(box,move,fixed))
        if k=='release_plug':partners=sorted(set(partners)|group('upper_shell'))
        if not partners:continue
        for t in samples:
            shift=[base[i]+move[i]*t for i in range(3)]
            tr=gp_Trsf()
            if spin:
                tr.SetRotation(gp_Ax1(gp_Pnt(*ctr),gp_Dir(*move)),4*math.pi*t)
            tr.SetTranslationPart(gp_Vec(tr.TranslationPart()).Added(gp_Vec(*shift)))
            part=SHAPES[piece].Moved(TopLoc_Location(tr))
            box=[[p[i]+shift[i] for i in range(3)] for p in rbox]
            hits=set(candidates(box,[0]*3,partners))
            if k=='release_plug':hits.update(group('upper_shell'))
            for other in sorted(hits):
                obstacle=SHAPES[other]
                if k=='release_plug' and other in group('upper_shell'):
                    lift=gp_Trsf()
                    lift.SetTranslation(gp_Vec(0,0,78))
                    obstacle=obstacle.Moved(TopLoc_Location(lift))
                count+=1
                common=BRepAlgoAPI_Common(part,obstacle)
                if not common.IsDone():raise RuntimeError((k,piece,other,t))
                props=GProp_GProps()
                BRepGProp.VolumeProperties_s(common.Shape(),props)
                if abs(props.Mass())>1e-5:
                    contacts.append(dict(moving=piece,stationary=other,fraction=round(t,5),overlap_mm3=round(props.Mass(),6)))
    if contacts:print('INTERFERENCE',k,len(contacts),contacts[0],flush=True)
    return dict(key=k,poses=len(samples),common_tests=count,distance_mm=shot['distance'],interferences=contacts)
def init():
    global SHAPES
    SHAPES=solids()
if __name__=='__main__':
    start=time.time()
    if sys.platform=='win32':context=get_context('spawn')
    else:context=get_context('fork')
    init()
    print(len(SHAPES),'STEP solids matched',flush=True)
    with context.Pool(options.workers,initializer=init if sys.platform=='win32' else None) as pool:
        items=[r for r in pool.imap_unordered(check,list(timeline(options.fps))) if r]
    items.sort(key=lambda r:list(INDEX).index(r['key']))
    report=dict(fps=options.fps,step_sha256=M['source']['step_sha256'],threshold_mm3=1e-5,
        note="Discrete rigid-body poses. Flexible routes, ties and lift are separate. No continuous or tolerance guarantee.",
        tested_actions=len(items),common_tests=sum(r['common_tests'] for r in items),
        collisions=sum(len(r['interferences']) for r in items),steps=items)
    print('RESULT',report['tested_actions'],report['common_tests'],report['collisions'],round(time.time()-start,1),flush=True)
    contents=json.dumps(report,indent=1)
    if options.report:options.report.write_text(contents,encoding='utf8')
    else:print(contents)
    sys.exit(1 if report['collisions'] else 0)
