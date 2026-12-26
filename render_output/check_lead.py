"""Supplement check_motion with the flexible lead, sliding plug and moving white shell.
Run in the same OCP environment. The service cable uses the CAD circular tube section.
"""
from check_motion import *
from lead import controls,length
from OCP.gp import gp_Circ,gp_Ax2
from OCP.GC import GC_MakeArcOfCircle
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge,BRepBuilderAPI_MakeWire,BRepBuilderAPI_MakeFace
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipe
from OCP.BRepCheck import BRepCheck_Analyzer
import numpy as np
def tube(points):
    p=np.array(points,dtype=float)
    def unit(a):return a/np.linalg.norm(a)
    wire=BRepBuilderAPI_MakeWire()
    first=p[0]
    for i,r in enumerate([7.,9.,9.,9.],1):
        a,b,c=p[i-1:i+2]
        f=unit(b-a)
        g=unit(c-b)
        half=math.acos(np.clip(f@g,-1,1))*.5
        d=r*math.tan(half)
        start=b-d*f
        end=b+d*g
        mid=b+unit(g-f)*r*(1/math.cos(half)-1)
        assert (start-first)@f>0
        wire.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(*first),gp_Pnt(*start)).Edge())
        arc=GC_MakeArcOfCircle(gp_Pnt(*start),gp_Pnt(*mid),gp_Pnt(*end)).Value()
        wire.Add(BRepBuilderAPI_MakeEdge(arc).Edge())
        first=end
    wire.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(*first),gp_Pnt(*p[-1])).Edge())
    circle=gp_Circ(gp_Ax2(gp_Pnt(*p[0]),gp_Dir(*(p[1]-p[0]))),1.8)
    profile=BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(circle).Edge()).Wire()
    solid=BRepOffsetAPI_MakePipe(wire.Wire(),BRepBuilderAPI_MakeFace(profile).Face()).Shape()
    assert BRepCheck_Analyzer(solid).IsValid()
    return solid
def moved(s,x,y,z):
    tr=gp_Trsf()
    tr.SetTranslation(gp_Vec(x,y,z))
    return s.Moved(TopLoc_Location(tr))
def check_flex(request):
    k,f,visible=request
    u=controls(poses,k,f)
    cable=tube(u)
    gap=u[0][1]-68
    z=u[0][2]-114
    shell_z=z if k=='lift_78' else 78
    shell=group('upper_shell')
    base=set(visible)-shell-{'Plug_free','Cable_Service'}
    shape={i:shapes[i] for i in base}
    shape.update({i:moved(shapes[i],0,0,shell_z) for i in shell})
    shape['Plug_free']=moved(shapes['Plug_free'],0,gap,z)
    shape['Cable_Service']=cable
    pairs=[('Cable_Service',i) for i in shape if i!='Cable_Service']
    pairs.extend(('Plug_free',i) for i in base|shell)
    if k=='lift_78':pairs.extend(itertools.product(shell,base))
    issues=[]
    count=0
    bb={i:np.array(bounds([i])) for i in base}
    bb.update({i:np.array(bounds([i]))+np.array([0,0,shell_z]) for i in shell})
    bb['Plug_free']=np.array(bounds(['Plug_free']))+np.array([0,gap,z])
    box=Bnd_Box()
    BRepBndLib.AddOptimal_s(cable,box,False,False)
    bb['Cable_Service']=np.array(box.Get()).reshape(2,3)
    for i,j in pairs:
        if min(np.minimum(bb[i][1],bb[j][1])-np.maximum(bb[i][0],bb[j][0]))<=.0001:continue
        count+=1
        test=BRepAlgoAPI_Common(shape[i],shape[j])
        assert test.IsDone()
        p=GProp_GProps()
        BRepGProp.VolumeProperties_s(test.Shape(),p)
        if abs(p.Mass())>1.e-5:issues.append([i,j,round(abs(p.Mass()),6)])
    return dict(key=k,fraction=round(f,6),height_mm=round(z,6),gap_mm=round(gap,6),
                length_error_mm=abs(length(u)-poses[0]['route_length']),common_tests=count,interferences=issues)
def prepare():
    global shapes,poses
    shapes=solids()
    poses=read(options.step.parent/'opening.json')['snapshots']
if __name__=='__main__':
    prepare()
    print('Testing lead, shell and plug',flush=True)
    requests=[]
    for s in timeline(options.fps):
        if s['key'] in ('lift_78','release_plug','stow_plug'):
            n=s['last']-s['first']
            for t in sorted(set(ease((i/n-.14)/.72) for i in range(n+1))):
                requests.append((s['key'],t,s['visible']))
    with get_context('spawn' if sys.platform=='win32' else 'fork').Pool(options.workers,initializer=prepare if sys.platform=='win32' else None) as pool:
        tested=pool.map(check_flex,requests)
    rep=dict(fps=options.fps,samples=len(tested),step_sha256=M['source']['step_sha256'],common_tests=sum(r['common_tests'] for r in tested),
             max_length_error_mm=max(r['length_error_mm'] for r in tested),collisions=sum(len(r['interferences']) for r in tested),poses=tested)
    print('RESULT',len(tested),rep['common_tests'],rep['collisions'],rep['max_length_error_mm'],flush=True)
    data=json.dumps(rep,indent=1)
    if options.report:options.report.write_text(data,encoding='utf8')
    else:print(data)
    sys.exit(1 if rep['collisions'] else 0)
