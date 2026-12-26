import bpy as b, json,struct, math,sys
from math import cos,sin,pi,radians
from mathutils import Vector,Quaternion
b.ops.wm.read_factory_settings(use_empty=True)
S=b.context.scene
S.render.engine='CYCLES'
S.cycles.samples=14
S.cycles.max_bounces=4
S.cycles.use_denoising=False
S.cycles.use_adaptive_sampling=True
S.cycles.adaptive_threshold=.028
S.render.resolution_percentage=100
S.render.image_settings.file_format='PNG'
S.view_settings.view_transform='AgX'
S.view_settings.look='AgX - Medium High Contrast'
S.view_settings.exposure=.05
world=b.data.worlds.new('Studio'); S.world=world;world.use_nodes=True
bg=world.node_tree.nodes['Background']
bg.inputs[0].default_value=(.59,.69,.79,1);bg.inputs[1].default_value=.38
def linear(v):
    return tuple((a/255)**2.2 for a in bytes.fromhex(v.strip('#')))+(1.,)
def mat(col,rough=.35,metal=0,glow=0):
    m=b.data.materials.new(col);m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF")
    bs.inputs['Base Color'].default_value=linear(col)
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Metallic'].default_value=metal
    if glow:
        bs.inputs['Emission Color'].default_value=linear(col)
        bs.inputs['Emission Strength'].default_value=glow
    return m
chalk=mat('F7F5EC',.32)
ink=mat('18222E',.32)
cap=mat('25323F',.27)
accent=mat('FF600D',.29)
glass=mat('0D1521',.15,.2)
eye=mat('13F0D8',.23,.12,.56)
rubber=mat('13161C',.55)
graphite=mat('303741',.28,.45)
metal=mat('8092A4',.24,.84)
shadow=mat('070D14',.4)
floor=mat('ACBDC7',.72)
def shade(o,m,r=0):
    o.data.materials.append(m)
    if r:
        bevel=o.modifiers.new(name='edge',type='BEVEL')
        bevel.width=r*.01;bevel.segments=3;bevel.limit_method='ANGLE';bevel.angle_limit=.46
        bevel.harden_normals=True;bevel.use_clamp_overlap=True
        n=o.modifiers.new(name='normals',type='WEIGHTED_NORMAL');n.keep_sharp=True
    return o
meta=json.load(open('groups.json',encoding="utf-8"))
raw=open('lap.glb','rb').read()
size=int.from_bytes(raw[12:16],'little');a=json.loads(raw[20:20+size])
def get(i,type):
    s=a['accessors'][i];v=a['bufferViews'][s['bufferView']]
    pos=28+size+v.get('byteOffset',0)+s.get('byteOffset',0)
    return list(struct.iter_unpack('<'+type,raw[pos:pos+v['byteLength']]))
main={}
for ms in a['meshes']:
    k=ms['name'];pr=ms['primitives'][0]

    v=[Vector(p)*.01 for p in get(pr['attributes']['POSITION'],'fff')]
    f=get(pr['indices'],'III')
    mesh=b.data.meshes.new(k);mesh.from_pydata(v,[],f);mesh.update()
    ob=b.data.objects.new(k,mesh);S.collection.objects.link(ob);main[k]=ob
    category=meta[k]['group']
    rgb=meta[k]['hex']
    m={'#13161C':rubber,'#18222E':ink,'#303741':graphite,'#070D14':shadow,'#FF600D':accent,'#8092A4':metal,'#F7F5EC':chalk,'#25323F':cap,'#0D1521':glass,'#13F0D8':eye}.get(rgb)
    if not m:
        m=mat(rgb,.33,.6 if category=='hardware' and not k.startswith('Spacer') else 0)
    shade(ob,m,0)
    for f in mesh.polygons:
        f.use_smooth=True
    for e in mesh.edges:
        e.use_edge_sharp=False
    b.context.view_layer.objects.active=ob
    ob.select_set(True)
    b.ops.object.shade_smooth_by_angle(angle=.44)
    ob.select_set(False)
b.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.4))
shade(b.context.object,floor)
def area(name,loc,power,sz,col,target=(0,0,.6),height=None):
    light=b.data.lights.new(name,'AREA');light.energy=power;light.shape='DISK' if not height else 'RECTANGLE';light.size=sz;light.color=col
    if height:light.size_y=height
    o=b.data.objects.new(name,light);S.collection.objects.link(o);o.location=loc
    o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('key',(-3.2,-3.7,5.5),420,4.5,(1,.958,.89))
area('rim',(1.9,3.6,4.5),560,3.0,(.76,.88,1))
area('fill',(4,-2.8,2.3),175,2.8,(.88,.93,1),height=3.8)
area('strip',(-3,.3,1.7),58,.65,(1,.87,.66),height=3)
cam=b.data.cameras.new('Camera');o=b.data.objects.new('Camera',cam);S.collection.objects.link(o);S.camera=o
cam.type='ORTHO'
def view(file,az,el,size,w,h,q):
    cam.ortho_scale=size
    center=Vector((0,-.03,.53))
    o.location=center+Vector((sin(radians(az))*cos(radians(el)),-cos(radians(az))*cos(radians(el)),sin(radians(el))))*7
    o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler()
    S.render.resolution_x=w;S.render.resolution_y=h;S.cycles.samples=q
    S.render.filepath='/cad/'+file+'.png'
    b.ops.render.render(write_still=True)
view('Khop_mau',31,20,3.38,1248,1040,52)
