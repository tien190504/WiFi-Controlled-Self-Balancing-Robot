"""Orbit 17 V2.1, service assembly. Run from the output directory.
The paths are physical envelopes, not an electrical design or a pinout.
"""
from frame21 import *
from OCP.gp import gp_Circ
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipe
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from collections import Counter
import csv, io
from functools import lru_cache

# Metadata also drives the filters in the offline viewer.
meta={}
frame=list(items)[:20]
assert len(items)==43
assert abs(sum(vol(items[n][0]) for n in frame)-576439.2961) < .02
for n in items:
    if n in ['batteryDeck','cover','faceplate','leftEye','rightEye','battery','switchBody','packStop','railLft','railRgt']: level=3
    elif n.startswith(('electronics','long','cap','heatsink','driver','esp','buck')): level=2
    else: level=1
    category='frame' if n in frame else 'parts'
    if n in ['batteryDeck','faceplate','leftEye','rightEye','cover','lowerDeck']:category='body'
    if n.startswith('wheel'):category='wheel'
    meta[n]=dict(group=category,level=level)
steel='#9FABBC'
silver='#CCD5DF'
dark='#3E4F62'
gold='#E5AA4D'
nylon='#E8DBC3'
terminal='#185965'
labels={}
quantities=Counter()
def add(n,s,col,level,group='parts',description=None):
    assert n not in items,n
    items[n]=(s,col)
    meta[n]=dict(group=group,level=level)
    if description:
        labels[n]=description
        quantities[description]+=1
def replace_shape(n,s):
    items[n]=s,items[n][1]
def detail(n,s,level,clr=terminal):
    add(n,s,clr,level)
def at(shape,x,y,z):
    return movePart(shape,[x,y,z])
def hexagon(af,z,h):
    return spin(hexStock([af,af*hexFactor,z,h]),(0,1,0),-90)
def ring(d,di,h):
    return subtract(peg([0,0,0,d,h]),[peg([0,0,-1,di,h+2])])
def edge_round(s,z,r):
    fil=BRepFilletAPI_MakeFillet(s)
    es=TopExp_Explorer(s,TopAbs_EDGE)
    while es.More():
        e=TopoDS.Edge_s(es.Current())
        if np.max(np.abs(bounds(e)[:,2]-z))<1e-5:
            fil.Add(r,e)
            fil.Build()
            if fil.IsDone():return fil.Shape()
        es.Next()
    raise ValueError('head fillet')
@lru_cache(None)
def socket_screw(length):
    # Under-head bearing plane at local Z=0. No thread helices.
    if length in [40,100]:
        head=edge_round(peg([0,0,0,6,1.5]),1.5,.52)
        stem=peg([0,0,-length,3,length+.12])
        return subtract(union([head,stem]),[hexagon(2.13,.48,1.2)])
    head=edge_round(peg([0,0,0,5.5,3]),3,.28)
    stem=peg([0,0,-length,3,length+.12])
    return subtract(union([head,stem]),[hexagon(2.5,1.6,2.0)])
nut_body=subtract(hexagon(5.5,0,2.4),[peg([0,0,-1,3.08,5])])
washer_shape=ring(7,3.2,.5)
def nut(n,x,y,z,l):
    add('Nut_'+n,at(nut_body,x,y,z),gold,l,'hardware','Tán M3 · 5,5 × 2,4')
def washer(n,x,y,z,l):
    add('Washer_'+n,at(washer_shape,x,y,z),silver,l,'hardware','Long đen M3 · Ø7 × 0,5')
def screw(n,x,y,z,length,l,horizontal=0):
    s=socket_screw(length)
    if horizontal:s=spin(s,(0,1,0),90*horizontal)
    if length in [40,100]:
        add('Screw_M3x%d_'%length+n,at(s,x,y,z),'#303741',l,'hardware','Vít đầu thấp đen M3 × %d'%length)
        return
    add('Screw_M3x%d_'%length+n,at(s,x,y,z),'#303741' if horizontal else steel,l,'hardware','Vít lục giác trụ M3 × %d'%length)
def nut_under(n,x,y,z,l):
    washer(n,x,y,z-.5,l)
    nut(n,x,y,z-2.9,l)

for sign,side in [(-1,'L'),(1,'R')]:
    for j,tag in [(-1,'F'),(1,'B')]:
        n=side+tag
        x,y=sign*postX,j*postY
        screw('Stack_'+n,x,y,plateZ,100,0)
        nut_under('Rod_'+n,x,y,z1,1)
        for k,dx in enumerate([fastA,fastB]):
            joint='Foot_'+n+str(k+1)
            screw(joint,sign*dx,j*fastY,z1+floorT,12,1)
            nut_under(joint,sign*dx,j*fastY,z1-earT,1)
    cuts=[]
    for i,(y,z) in enumerate(itertools.product([-15.5,15.5],repeat=2)):
        screw('NEMA_'+side+str(i+1),sign*outsideX,y,z,8,1,sign)
        # Simplified tapped motor bore. Depth must be confirmed on the actual motor.
        cuts.append(axle([halfSpan-3.6 if sign>0 else -halfSpan-1,y,z,3.08,4.6]))
    replace_shape('motor'+side,subtract(items['motor'+side][0],cuts))
    screw('Lid_'+side,sign*lidFast,0,plateZ+lidH,40,3)
    nut('Lid_'+side,sign*lidFast,0,z3-2.4,3)

# The original ESP and regulator envelopes are divided into base PCB and modules.
replace_shape('esp',block([0,espY,pcbZ,espW,espD,pcbT]))
replace_shape('buck',block([0,buckY,pcbZ,buckW,buckD,pcbT]))
def board(n,holes,level=2):
    top=z1+floorT if level==1 else z2+floorT
    height=imuRise if level==1 else pcbRise
    cuts=[]
    for idx,(x,y) in enumerate(holes):
        tag=n+'_'+str(idx+1)
        cuts.append(peg([x,y,top+height-1,3.4,pcbT+2]))
        add('Spacer_'+tag,at(ring(5.3,3.4,height),x,y,top),nylon,level,'hardware','Cữ cách điện M3 × %d'%height)
        screw(tag,x,y,top+height+pcbT,14 if level==1 else 16,level)
        nut_under(tag,x,y,top-floorT,level)
    replace_shape(n,subtract(items[n][0],cuts))
board('imu',[(-imuPitch/2,imuRow),(imuPitch/2,imuRow)],1)
board('esp',[(i*espPitchX/2,espY+j*espPitchY/2) for i,j in itertools.product([-1,1],repeat=2)])
board('buck',[(-buckPitchX/2,buckY-buckPitchY/2),(buckPitchX/2,buckY+buckPitchY/2)])
for sign,ltr in [(-1,'L'),(1,'R')]:
    board('driver'+ltr,[(sign*driverX+i*driverPitch/2,driverY+j*driverPitch/2) for i,j in itertools.product([-1,1],repeat=2)])
    detail('MotorJack_'+ltr,pad([sign*41,15,72.6,9,17,9,.8]),2)
    detail('LogicJack_'+ltr,pad([sign*12.5,5,72.6,10,8,8,.65]),2)
    detail('PowerJack_'+ltr,pad([sign*13,24,72.6,8,8,9,.6]),2)
    detail('ESP_Header_'+ltr,pad([sign*15,-49,72.6,4,48,7,.55]),2,dark)
    detail('ESP_Signal_'+ltr,pad([sign*12.5,-18,72.6,10,7,8,.6]),2)
detail('IMU_header',pad([0,5,39.6,9,4,5,.5]),1)
detail('ESP_module',pad([0,-49,79.6,31,50,1.6,.7]),2,'#274353')
detail('ESP_can',pad([0,-42,81.2,18,21,3,.8]),2,silver)
detail('ESP_USB',block([0,-77,77,11,6,4.2]),2,steel)
detail('ESP_IMU',pad([0,-18,72.6,8,7,8,.65]),2)
detail('ESP_feed',pad([22,-36,72.6,7,12,8,.7]),2)
detail('BuckIn',pad([-12,58,72.6,7,10,9,.45]),2)
detail('BuckOut',pad([12,60,72.6,7,10,9,.45]),2)
detail('BuckCoil',peg([0,61,72.6,12,10]),2,dark)
detail('PowerSplice',pad([0,42,65,21,9,13,1.3]),2,'#394858')
# Straps pass through the rim, upper deck and nut retainers in the four slots.
def strap(x):
    mid=(146+115.8)/2
    outer=pad([mid,0,-2,32.4,71.2,4,2.1])
    inner=pad([mid,0,-3,30.2,69,6,1.0])
    return at(spin(subtract(outer,[inner]),(0,1,0),-90),x,0,0)
for sign,ltr in [(-1,'L'),(1,'R')]:
    add('Tie_'+ltr,strap(sign*tieX),'#313D4E',3,'ties','Dây rút bản 4 mm')
    add('Lock_'+ltr,pad([sign*tieX,-18,110.9,6,7,3.8,.65]),'#313D4E',3,'ties')
# Match the hardware, rocker, wheel and USB detail from the existing Orbit render.
# Only matching commercial hardware is represented here. No wheel file goes to the printer.
from OCP.TopTools import TopTools_ListOfShape
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.TopExp import TopExp
from OCP.TopTools import TopTools_IndexedMapOfShape
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.GeomAbs import GeomAbs_Circle
rubber='#13161C'
ink='#18222E'
graphite='#303741'
shadow='#070D14'
orange='#FF600D'
metal='#8092A4'
def round_edges(s,r,predicate=None):
    es=TopTools_IndexedMapOfShape()
    TopExp.MapShapes_s(s,TopAbs_EDGE,es)
    fil=BRepFilletAPI_MakeFillet(s)
    for i in range(1,es.Extent()+1):
        e=TopoDS.Edge_s(es.FindKey(i))
        if predicate is None or predicate(e):fil.Add(r,e)
    fil.Build()
    assert fil.IsDone()
    return fil.Shape()
def disk(x,r,h):
    return axle([x,0,0,2*r,h])
def rounded_box(v,r):
    return round_edges(block(v),r)
def bezel(x,r,width):
    end=x+width
    stock=subtract(disk(x,r+width,width),[disk(x-.1,r-width,width+.2)])
    return round_edges(stock,width-.008,lambda e:bounds(e)[0,0]>end-.0001)
def wheel_reference():
    tyre=round_edges(disk(70,38.9,25.68),2.2,lambda e:BRepAdaptor_Curve(e).GetType()==GeomAbs_Circle)
    tyre=subtract(tyre,[disk(69,3,29)])
    # Keep the original outside tangent at 39.91. Bury the two lower fillets
    # fully inside the tire to avoid sliver faces along the seam.
    ridge=rounded_box([83,39.08,-1.675,21,1.66,3.35],.48)
    main=TopTools_ListOfShape()
    treads=TopTools_ListOfShape()
    main.Append(tyre)
    for j in range(54):
        treads.Append(spin(ridge,(1,0,0),360*j/54))
    op=BRepAlgoAPI_Fuse()
    op.SetArguments(main)
    op.SetTools(treads)
    op.Build()
    assert op.IsDone() and solid_count(op.Shape())==1
    return op.Shape()
def c_hex(x,r,h):
    angles=[math.pi*i/3 for i in range(6)]
    return prism([(r*math.cos(a),r*math.sin(a)) for a in angles],lambda y,z:gp_Pnt(x,y,z),(h,0,0))
print('Building the wheel reference',flush=True)
master=wheel_reference()
inset=rounded_box([96.3275,16,-2.9,.255,10.9,5.8],.11)
inset=at(spin(at(inset,0,-16,0),(1,0,0),math.degrees(.34)),0,16,0)
artwork=[
 ('Sidewall',disk(95.68,28,.32),shadow),
 ('Center',disk(96,25,.2),graphite),
 ('Orange',bezel(96,26.6,.58),orange),
 ('Silver',bezel(96.2,22.9,.42),metal),
 ('Boss',disk(96.2,9,.375),ink),
 ('Hex',c_hex(96.575,5,.275),metal),
 ('Inset',c_hex(96.85,2.7,.14),shadow)]
for j in range(8):
    artwork.append(('Ray%02d'%j,spin(inset,(1,0,0),45*j),ink))
for side in ['L','R']:
    def on_side(s):return s if side=='R' else flipZ(s)
    items['wheel'+side]=(on_side(master),rubber)
    for name,s,c in artwork:
        add('wheel'+side+'_'+name,on_side(s),c,1,'wheel')
# The exposed pieces use the same centers, heights and finish as the reference.
items['switchBody']=(block([0,-61,102,19,13,23]),ink)
detail('RockerFoot',rounded_box([0,-61,125,22,16,.55],.26),3,ink)
detail('RockerKey',rounded_box([0,-61,125.55,19.1,13.1,2.75],.75),3,orange)
detail('RockerDot',rounded_box([0,-56.8,128.3,4,.65,.13],.05),3,'#F7F5EC')
usb_cut=block([0,-79,77.65,9.6,5.4,4.7])
replace_shape('ESP_USB',subtract(rounded_box([0,-77.575,76.4,12,7.15,7.2],.55),[usb_cut]))
items['ESP_USB']=(items['ESP_USB'][0],metal)
detail('USB_black',block([0,-78.15,77.65,9.6,3.7,4.7]),2,shadow)
detail('USB_tongue',block([0,-80.70,79.45,7,1.4,1.1]),2,graphite)
for n,c in {'lowerDeck':ink,'electronicsDeck':orange,'batteryDeck':'#F7F5EC','cover':'#25323F',
            'faceplate':'#0D1521','leftEye':'#13F0D8','rightEye':'#13F0D8',
            'mountL':graphite,'mountR':graphite,'motorL':graphite,'motorR':graphite}.items():
    items[n]=(items[n][0],c)
# Adhesive backing underneath the power distribution envelope, taking no new hole.
replace_shape('PowerSplice',pad([0,42,65.8,21,9,12.2,1.3]))
detail('Bond_splice',pad([0,42,65,20,8,.8,1]),2,dark)
# Connector kept inside at the rear. A rearward withdrawal releases the plug.
detail('Bond_plug',pad([2,53,119,13,9,2,1]),3,dark)
detail('Plug_fixed',pad([2,53,109,14,10,10,1]),3,'#274658')
detail('Plug_free',pad([2,63,109,14,10,10,1]),3,'#536C7F')

print('Hardware:',dict(quantities),'total solids',len(items),flush=True)

# Sweep circular cable envelopes along straight segments and tangent arcs.
# The cable diameter describes its outside envelope, never the copper gauge.
routes=[]
def wire(tag,title,ends,col,diameter,points,radii,family):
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
    circle=gp_Circ(gp_Ax2(pt(p[0]),gp_Dir(*(p[1]-p[0]))),diameter/2)
    profile=BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(circle).Edge()).Wire()
    pipe=BRepOffsetAPI_MakePipe(path.Wire(),BRepBuilderAPI_MakeFace(profile).Face())
    pipe.Build()
    assert pipe.IsDone(),tag
    s=pipe.Shape()
    assert abs(vol(s)/(math.pi*(diameter/2)**2*total)-1)<.0001,tag
    name='Cable_'+tag
    add(name,s,col,0,'wire')
    meta[name].update(title=title,ends=ends,length=round(total,1),od=diameter,family=family)
    routes.append(dict(name=name,title=title,ends=ends,length_mm=round(total,1),diameter_mm=diameter,bends_mm=radii,points_mm=points))
    print(tag,round(total,1),'mm',flush=True)
for side,ltr,vi,pin in [(-1,'L','trái',(25,26)),(1,'R','phải',(32,33))]:
    wire('NEMA_'+ltr,'Bó động cơ '+vi,'NEMA 17 → A4988 '+vi,'#237BE2' if side<0 else '#9253F1',4.2,
         [(side*11,8,0),(side*11,19,0),(side*11,19,48),(side*54,19,48),(side*54,19,93),(side*41,13,93),(side*41,13,81.6)],
         [8,10,10,6.7,6.7],'motor')
    for k,(kind,color) in enumerate([('STEP','#F1AB0B'),('DIR','#F47621')]):
        x=side*(11+3*k)
        wire(kind+'_'+ltr,kind+' '+vi+' · GPIO '+str(pin[k]),'ESP32 → A4988 '+vi,color,1.65,
             [(x,-18,80.6),(x,-18,91),(x,5,91),(x,5,80.6)],6,'signal')
wire('I2C','Bó I²C · SDA 21 / SCL 19','GY-521 → ESP32','#0FB4A2',3.1,
     [(0,5,44.6),(0,5,87),(0,-18,87),(0,-18,80.6)],5.4,'signal')
wire('Pack_Switch','Khay pin → công tắc','Khe sau khay → mặt sau công tắc','#E73950',2.2,
     [(-4,30.5,136),(-4,35,136),(-4,35,110),(-4,-54.5,110)],[3.9,9],'power')
wire('Switch_Node','Công tắc → giắc','Công tắc → giắc trên vỏ','#E73950',2.2,
     [(0,-54.5,114),(0,48,114)],[],'power')
wire('Pack_Node','Khay pin → giắc','Khe sau khay → giắc trên vỏ','#334A65',2.2,
     [(4,30.5,136),(4,35,136),(4,35,114),(4,48,114)],[3.9,7],'power')
wire('Service','Bó nguồn tháo vỏ','Giắc tháo rời → vùng chia dây','#304963',3.6,
     [(2,68,114),(2,80,114),(-37,80,114),(-37,45,104),(2,45,104),(2,45,78)],[7,9,9,9],'power')
for side,ltr,vi in [(-1,'L','trái'),(1,'R','phải')]:
    wire('DriverSupply_'+ltr,'Bó nguồn driver '+vi,'Điểm gom → A4988 '+vi,'#C82E5C',3.3,
         [(side*7.8,40.5,78),(side*7.8,40.5,89),(side*13,24,89),(side*13,24,81.6)],5.6,'power')
wire('RegIn','Bó vào hạ áp','Điểm gom → LM2596','#C82E5C',3.3,
     [(-5,44,78),(-5,44,97),(-12,58,97),(-12,58,81.6)],6,'power')
wire('RegOut','Bó nguồn ESP32','LM2596 → đế ESP32','#31A04D',3.2,
     [(12,60,81.6),(12,60,103),(40,60,103),(40,-36,103),(22,-36,103),(22,-36,80.6)],7,'power')

# Physical finishes for the assembled view. Separate colours help trace the
# routes in the service viewer, without bright insulation in the vent slots.
for name,(s,colour) in list(items.items()):
    if name.startswith('Cable_'):
        meta[name]['trace']=colour
        items[name]=(s,'#19202B')
    if name in ['esp','ESP_module','MotorJack_L','MotorJack_R','heatsinkL','heatsinkR',
                'capL','capR','driverL','driverR','buck','ESP_feed','PowerSplice']:
        items[name]=(s,'#202B35')
    if name.startswith(('Nut_Foot_','Washer_Foot_','Nut_Rod_','Washer_Rod_')):
        items[name]=(s,graphite)
report={'collisions':[],'fasteners':dict(quantities),'cable_routes':routes,
        'frame_solids':len(frame),'hardware_solids':sum(o['group']=='hardware' for o in meta.values()),
        'caution':'Routing concept only. Cable OD and connector locations assumed. Nominal M3 bodies without helical threads.'}
print('Checking solids and pairs',flush=True)
bb={name:bounds(s) for name,(s,c) in items.items()}
for n,(s,c) in items.items():
    assert BRepCheck_Analyzer(s).IsValid() and solid_count(s)==1,n
checked=0
for i,j in itertools.combinations(items,2):
    checked+=1
    if np.min(np.minimum(bb[i][1],bb[j][1])-np.maximum(bb[i][0],bb[j][0]))<=1e-6: continue
    op=BRepAlgoAPI_Common(items[i][0],items[j][0])
    assert op.IsDone()
    common=abs(vol(op.Shape()))
    if common>1e-5: report['collisions'].append([i,j,common])
report.update(solids=len(items),solid_pairs=checked,volume_mm3=round(sum(vol(s) for s,c in items.values()),5))
print('intersection',report['collisions'],'volume',report['volume_mm3'],flush=True)
def ground(deg):
    t=gp_Trsf()
    t.SetRotation(gp_Ax1(gp_Pnt(),gp_Dir(1,0,0)),math.radians(deg))
    return min((round(float(wheelD/2+bounds(BRepBuilderAPI_Transform(s,t,True).Shape())[0,2]),4),n) for n,(s,c) in items.items() if not n.startswith('wheel'))
report['min_ground_mm']={str(v):ground(v) for v in (-leanLimit,0,leanLimit)}
print('ground',report['min_ground_mm'],flush=True)
assert min(x[0] for x in report['min_ground_mm'].values())>0
assert not report['collisions'],report['collisions']
report['assembly_groups']=dict(Counter(m['group'] for m in meta.values()))
scene=trimesh.Scene()
with tempfile.TemporaryDirectory() as temp:
    for name,(s,c) in items.items():
        mesh=stl(s,Path(temp)/'part.stl')
        assert mesh.is_watertight and mesh.body_count==1 and mesh.is_volume,(name,mesh.is_watertight,mesh.body_count)
        mesh.visual.face_colors=np.array(list(bytes.fromhex(c[1:]))+[255],dtype=np.uint8)
        scene.add_geometry(mesh,geom_name=name,node_name=name)
        meta[name].update(hex=c)
scene.export('lap.glb')
Path('checks.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
Path('groups.json').write_text(json.dumps(meta,ensure_ascii=False),encoding='utf-8')
with open('Phu_kien.csv','w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f)
    w.writerow(['Phụ kiện','Số lượng','Tên khối STEP'])
    for desc,count in sorted(quantities.items()):
        w.writerow([desc,count,' | '.join(n for n,d in labels.items() if d==desc)])
with open('Duong_day.csv','w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f)
    w.writerow(['Tên khối STEP','Tuyến','Hai đầu mô phỏng','Ø bao (mm)','Dài theo tâm CAD (mm)','Bán kính uốn nhỏ nhất (mm)'])
    for d in routes:w.writerow([d['name'],d['title'],d['ends'],d['diameter_mm'],d['length_mm'],min(d['bends_mm'],default='')])
print('MESH',report['assembly_groups'],flush=True)
report['STEP']=export_step(items,'Orbit17_Giu_vo')
Path('checks.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('DONE',report['assembly_groups'],flush=True)
