"""Orbit 17 • headless Blender + FFmpeg. Run with python or blender -b -P ... -- --preview."""
import argparse,sys,os,subprocess,shutil,struct,math,hashlib,json
from pathlib import Path
from math import pi,cos,sin,radians
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from choreography import *
def args():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--preview',action='store_true')
    mode.add_argument('--final',action='store_true')
    p.add_argument('--input',type=Path,default=DEFAULT)
    p.add_argument('--output',type=Path,default=HERE)
    p.add_argument('--proof',action='store_true',help='Only three camera checks per action')
    p.add_argument('--samples',type=int)
    p.add_argument('--blender',default=os.getenv("BLENDER_EXE"))
    p.add_argument('--font',type=Path,default=Path('C:/Windows/Fonts/segoeuib.ttf'))
    p.add_argument('--frames-only',action='store_true')
    p.add_argument('--encode-only',action='store_true')
    p.add_argument('--range',nargs=2,metavar=('FIRST','LAST'),type=int)
    p.add_argument('--only',nargs='+',help='Render selected chapter keys for checking')
    return p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:])
opt=args()
src=opt.input.resolve()
out=opt.output.resolve()
verify(src)
out.mkdir(parents=True,exist_ok=True)
fps,w,h,mode=(24,1280,720,'preview') if opt.preview else (30,1920,1080,'final')
samples=opt.samples or (2 if opt.preview else 4)
if opt.proof: mode+='_proof'
cache=out/('frames_'+mode)
cache.mkdir(exist_ok=True)
plan=list(timeline(fps,opt.proof))
def file(num):return cache/f'{num:04d}.jpg'
def encode():
    from encode_video import export
    export(out,cache,plan,w,h,fps,mode,opt.font.resolve())
if opt.encode_only:
    encode()
    sys.exit(0)
if 'bpy' not in sys.modules and not hasattr(sys,'_bpy') and 'blender' not in Path(sys.executable).stem.lower():
    search=list(Path('C:/Program Files/Blender Foundation').glob('Blender */blender.exe'))
    search.extend((Path.home()/'.codex'/'visualizations').glob('*/*/*/*/film/blender-4.3.2-windows-x64/blender.exe'))
    exe=opt.blender or shutil.which('blender') or next(iter(search),None)
    if not exe:raise SystemExit('Set BLENDER_EXE or --blender to blender.exe (4.3).')
    subprocess.run([str(exe),'-b','--factory-startup','--python-exit-code','1','-P',__file__,'--',*sys.argv[1:]],check=True)
    sys.exit(0)
import bpy as B
from mathutils import Vector as V
import numpy as np
B.ops.wm.read_factory_settings(use_empty=True)
S=B.context.scene
S.render.engine='BLENDER_EEVEE_NEXT'
S.eevee.taa_render_samples=samples
S.render.resolution_x,S.render.resolution_y=w,h
S.render.resolution_percentage=100
S.render.image_settings.file_format='JPEG'
S.render.image_settings.quality=97
S.render.fps=fps
S.render.filepath=str(cache/'####')
S.render.use_file_extension=True
S.render.use_persistent_data=True
S.render.use_overwrite=False
S.render.use_lock_interface=True
S.unit_settings.system='METRIC'
S.unit_settings.scale_length=.1
S.view_settings.view_transform='AgX'
S.view_settings.look='AgX - Medium High Contrast'
S.view_settings.exposure=.10
world=B.data.worlds.new('Studio')
S.world=world
world.use_nodes=True
bg=world.node_tree.nodes['Background']
bg.inputs[0].default_value=(.62,.71,.8,1)
bg.inputs[1].default_value=.41
def new(k,data,parent=None):
    obj=B.data.objects.new(k,data)
    S.collection.objects.link(obj)
    obj.parent=parent
    return obj
root=new('CAD → +Y front',None)
root.rotation_euler.z=pi
def linear(hex):
    return tuple((a/255)**2.2 for a in bytes.fromhex(hex.strip('#')))+(1.,)
mats={}
def surface(color,rough=.4,metal=0,xray=False,grain=False):
    tag=(color,rough,metal,xray,grain)
    if tag in mats:return mats[tag]
    m=B.data.materials.new('PBR '+color)
    mats[tag]=m
    m.use_nodes=True
    t=m.node_tree
    node=t.nodes.new
    link=t.links.new
    bs=t.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=linear(color)
    bs.inputs['Metallic'].default_value=metal
    bs.inputs['Roughness'].default_value=rough
    inf=node('ShaderNodeObjectInfo')
    layer=node('ShaderNodeLayerWeight')
    # Fresnel highlight, driven separately for each object by the pose evaluator.
    power=node('ShaderNodeMath')
    power.operation='MULTIPLY_ADD'
    power.inputs[1].default_value=3.5
    power.inputs[2].default_value=.19
    link(layer.outputs['Facing'],power.inputs[0])
    link(inf.outputs['Color'],bs.inputs['Emission Color'])
    link(power.outputs[0],bs.inputs['Emission Strength'])
    if xray:
        m.surface_render_method='BLENDED'
        m.use_transparency_overlap=False
        link(inf.outputs['Alpha'],bs.inputs['Alpha'])
    if grain:
        noise=node('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value=165
        noise.inputs['Detail'].default_value=2
        bump=node('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.27
        bump.inputs['Distance'].default_value=.00045
        link(noise.outputs['Fac'],bump.inputs['Height'])
        link(bump.outputs['Normal'],bs.inputs['Normal'])
    return m
panels={'batteryDeck','lowerDeck','electronicsDeck','battery','packStop','mountL','mountR','motorL','motorR',
        'wheelL','wheelR','Tie_L','Tie_R','Lock_L','Lock_R','railLft','railRgt','Plug_free'}
def paint(k):
    part=PARTS[k]
    c=part['color_hex']
    rough=.4
    metal=0
    rubber=k in ('wheelL','wheelR') or k.endswith('_Sidewall')
    if k.startswith(('Screw','Washer','Nut','spindle','boss','hub','ESP_USB','ESP_can','heatsink')) or k.endswith('_Silver'):
        rough,metal=.28,.83
        if k.startswith('Screw'):c='#A3B5C5'
    elif k.startswith('motor'):c,metal,rough='#8594A2',.72,.31
    elif k in ('mountL','mountR'):metal,rough=.48,.32
    elif k in boards:
        c={'esp':'#163F38','imu':'#175B8A','buck':'#115345'}.get(k,'#172B30')
        rough=.52
    elif k=='faceplate':rough,metal=.14,.19
    elif 'Eye' in k:rough=.23
    elif rubber:rough=.74
    elif k.startswith('Cable'):rough=.53
    return surface(c,rough,metal,k in panels,rubber)

raw=src.read_bytes()
size=int.from_bytes(raw[12:16],'little')
glb=json.loads(raw[20:20+size])
def get(i):
    acc=glb['accessors'][i]
    buf=glb['bufferViews'][acc['bufferView']]
    pos=28+size+buf.get('byteOffset',0)+acc.get('byteOffset',0)
    assert not buf.get('byteStride')
    return np.frombuffer(raw,{5126:'<f4',5123:'<u2',5125:'<u4'}[acc['componentType']],
             count=acc['count']*(3 if acc['type']=='VEC3' else 1),offset=pos).reshape(-1,3)
obj={}
rest={}
for ms in glb['meshes']:
    k=ms['name']
    pr=ms['primitives'][0]
    p=get(pr['attributes']['POSITION'])
    f=get(pr['indices'])
    box=PARTS[k]['bbox']
    assert np.allclose(p.min(axis=0),box['min_mm'],atol=.0001) and np.allclose(p.max(axis=0),box['max_mm'],atol=.0001)
    rest[k]=V(box['center_mm'])
    mesh=B.data.meshes.new(k)
    mesh.from_pydata(((p-np.array(rest[k]))*.01).tolist(),[],f.tolist())
    mesh.update()
    mesh.shade_smooth()
    mesh.set_sharp_from_angle(angle=.44)
    ob=obj[k]=new(k,mesh,root)
    mesh.materials.append(paint(k))
    ob.location=rest[k]*.01
    ob.color=(0,0,0,1)
assert len(obj)==233 and set(PARTS)==set(obj)
del raw
plug_standard=obj['Plug_free'].data.materials[0]
plug_solid=surface('#718CA2',.34,.15,False)
B.ops.mesh.primitive_plane_add(size=150)
floor=B.context.object
floor.name='Studio • matte satin'
floor.data.materials.append(surface('#ACBDC7',.42,.06))
floor.color=(0,0,0,1)
lights=[]
for name,loc,power,sz,col in [('Key',(-3.2,-3.7,5.5),440,4.5,(1,.958,.89)),
        ('Rim',(1.9,3.6,4.5),565,3,(.76,.88,1)),('Fill',(4,-2.8,2.3),220,2.8,(.88,.93,1))]:
    light=B.data.lights.new(name,'AREA')
    light.energy=power
    light.shape='DISK'
    light.size=sz
    light.color=col
    lights.append((new(name,light,root),V(loc)))
cam=B.data.cameras.new('Camera')
camera=new('Orbit 17',cam,root)
S.camera=camera
cam.type='ORTHO'
cam.clip_start=.01
cam.clip_end=100

routes={c['name']:c for c in read(src.parent/'checks.json')['cable_routes']}
opening=read(src.parent/'opening.json')['snapshots']
def fillet(points,radii):
    p=list(map(V,points))
    out=[p[0]]
    for i,r in enumerate(radii,1):
        a,b,c=p[i-1:i+2]
        f,g=(b-a).normalized(),(c-b).normalized()
        theta=f.angle(g)
        d=r*math.tan(theta*.5)
        center=b+(g-f).normalized()*r/math.cos(theta*.5)
        start=b-d*f-center
        out.extend(center+start*cos(theta*j/14)+r*f*sin(theta*j/14) for j in range(15))
    out.append(p[-1])
    return out
curves={}
def wire(name,points):
    path=fillet(points,routes[name]['bends_mm'])
    if name not in curves:
        data=B.data.curves.new(name+' • route','CURVE')
        data.dimensions='3D'
        data.bevel_depth=routes[name]['diameter_mm']*.005
        data.bevel_resolution=4
        data.use_fill_caps=True
        data.bevel_factor_mapping_end='SPLINE'
        data.bevel_factor_mapping_start='SPLINE'
        data.splines.new('POLY').points.add(len(path)-1)
        data.materials.append(paint(name))
        curves[name]=new('Path • '+name,data,root)
        curves[name].hide_render=True
    ob=curves[name]
    ob.data.splines[0].points.foreach_set('co',[x for pt in path for x in (*(.01*pt),1.)])
    return ob
for name,v in routes.items():wire(name,v['points_mm'])
from lead import controls
def cord(k,t):
    pts=list(map(V,controls(opening,k,t)))
    wire('Cable_Service',pts)
    return pts[0]-V((2,68,114))

# Orthographic composition fits the swept footprint into the area below the title.
def framing(k):
    preset={'hero':(16,18,458),'end':(18,47,318),'lid_bolts':(24,31,325),
       'lid':(30,22,364),'visor':(-36,15,307),'frame_nuts':(5,-68,342),
       'frame_washers':(8,-66,338),'frame_screws':(22,20,480),'lift_78':(143,13,490),
       'release_plug':(96,-14,68),'stow_plug':(123,-9,273),
       'upper_shell':(128,17,475),'upper_posts':(24,30,370),'orange':(26,23,397),
       'cross_deck':(24,44,286),'lid_harness':(145,-47,258),'ties':(25,47,221),
       'rails':(30,-37,280),'pack':(28,38,279),'rim':(22,47,246),'rocker':(34,22,151),
       'fixed_plug':(158,-31,188),'service':(154,37,180),'signal':(-18,50,109),
       'power':(24,56,279),'splice':(153,44,125),'short_posts':(26,36,321)}
    if k in preset:return preset[k]
    direction=-1 if k.endswith('_L') else 1
    if k.startswith('wheel'):return direction*50,18,242
    if k.startswith('hub'):return direction*50,23,144
    if k.startswith('nema'):return direction*38,-23,250
    if k.startswith('motor_bolts'):return direction*60,21,146
    if k.startswith('mount'):return direction*45,14,235
    if k.startswith('foot'):return direction*32,(-65 if 'bolts' not in k else 58),187
    if k.startswith('imu_') and k.endswith(('_nut','_washer')):return -3,-31,83
    b=k.split('_')[0]
    return {'esp':17,'driverL':-26,'driverR':24,'buck':154,'imu':15}[b],(-49 if k.endswith(('_nut','_washer')) else 47),{'esp':201,'driverL':148,'driverR':148,'buck':140,'imu':99}[b]
def aim(k,shot,f):
    az,el,width=framing(k)
    u=ease(f)
    az+=u*(26 if k=='hero' else (7 if az>0 else -7))
    el+=u*(6 if el>0 else -4)
    if k=='hero':
        center=V((0,0,54))
        width=520-u*34
    elif k=='end':center=rest['lowerDeck']
    else:
        n=group(k)
        a,b=map(V,bounds(n))
        if k=='upper_shell':
            a.z+=78
            b.z+=78
        if k=='release_plug':
            a,b=map(V,bounds(['Plug_fixed','Plug_free']))
            a.z+=78
            b.z+=78
        if k=='stow_plug':b.z+=78
        if axis(k):
            v='XYZ'.index(axis(k)[1])
            if axis(k)[0]=='+':b[v]+=shot['distance']
            else:a[v]-=shot['distance']
        center=(a+b)/2
        if k=='lift_78': center.z-=17
        if k=='upper_shell':center.z-=30
        if k=='orange':center.z-=16
        if k=='wheel_L':center.x+=13
        if k=='wheel_R':center.x-=13
    az,el=radians(az),radians(el)
    look=V((sin(az)*cos(el),-cos(az)*cos(el),sin(el)))
    up=V((-sin(az)*sin(el),cos(az)*sin(el),cos(el)))
    right=V((cos(az),sin(az),0))
    if k not in ('hero','end'):
        ext=b-a
        height=sum(abs(up[i])*ext[i] for i in range(3))
        span=sum(abs(right[i])*ext[i] for i in range(3))
        width=max(width,height*2.295,span*1.31)
    width*=1.046-.046*u
    center+=up*(width*.047)
    camera.location=center*.01+look*8
    camera.rotation_euler=(-look).to_track_quat('-Z','Y').to_euler()
    cam.ortho_scale=width*.01
    under=el<0
    floor.location.z=3.9 if under else (-.401 if k in ('hero','lid','lid_bolts','visor','frame_screws','wheel_L','wheel_R','hub_L','hub_R') else -1.22)
    floor.rotation_euler.x=pi if under else 0
    for light,base in lights:
        light.location=V((base.x,base.y,1.2-base.z if under else base.z))
        light.rotation_euler=(V((0,0,.6))-light.location).to_track_quat('-Z','Y').to_euler()

def reveal(k):
    ghost=set()
    if k in ('lift_78','release_plug','stow_plug','lid_harness','ties','rails','rocker','fixed_plug'):ghost.add('batteryDeck')
    if k in ('lid_harness','ties'):ghost|={'battery','packStop','railLft','railRgt'}
    if k in ('cross_deck','service','signal','power'):ghost|={'electronicsDeck','lowerDeck'}
    if k in ('frame_nuts','frame_washers','cross_deck') or k.startswith(('foot_nuts','foot_washers')):
        ghost|={'motorL','motorR','wheelL','wheelR'}
    if k.startswith('foot_bolts'):ghost|={'lowerDeck'}
    if k in ('imu_nut','imu_washer'):ghost|={'motorL','motorR'}
    if k.startswith('nema_'):ghost.add('lowerDeck')
    return ghost
mapping={i:s for s in plan for i in range(s['first'],s['last']+1)}
def pose(scene,*unused):
    if scene.frame_current not in mapping:return
    shot=mapping[scene.frame_current]
    k=shot['key']
    visible=set(shot['visible'])
    active=group(k) if k in INDEX else set()
    f=(scene.frame_current-shot['first'])/(shot['last']-shot['first'])
    # Give each end a glow lead-in, including when played backwards.
    t=ease((f-.14)/.72)
    glow=.045+.67*max(0,1-abs(f-.14)*4.3,1-abs(f-.86)*4.3)
    aim(k,shot,f)
    ghost=reveal(k)-active
    offsets={}
    travelvec=V((0,0,0))
    if active and axis(k):
        travelvec['XYZ'.index(axis(k)[1])]=(1 if axis(k)[0]=='+' else -1)*shot['distance']
    for n in active:offsets[n]=travelvec*t
    for ob in curves.values():ob.hide_render=True
    if k in ('release_plug','stow_plug','upper_shell'):
        for n in group('upper_shell'):offsets[n]=offsets.get(n,V((0,0,0)))+V((0,0,78))
    if k=='lift_78':ghost.add('batteryDeck')
    # Keep the moving half in the opaque pass behind the translucent outer shell.
    obj['Plug_free'].data.materials[0]=plug_solid if k in ('lift_78','release_plug','stow_plug') else plug_standard
    if k in ('lift_78','release_plug','stow_plug'):
        offsets['Plug_free']=cord(k,t)
        active.add('Cable_Service')
    elif k=='service':
        wire('Cable_Service',routes['Cable_Service']['points_mm'])
    wires=sorted(active & routes.keys())
    for n in visible:
        ob=obj[n]
        ob.hide_render=False
        offset=offsets.get(n,V((0,0,0)))
        ob.location=(rest[n]+offset)*.01
        ob.rotation_euler=(0,0,0)
        if n in active and INDEX[k]['method']=='unscrew':
            a=axis(k)
            ob.rotation_euler['XYZ'.index(a[1])]=(1 if a[0]=='+' else -1)*4*pi*t
        alpha=.20 if n in ghost else 1.
        hot=glow if n in active else 0
        if k=='ties' and n in active:alpha=1-t
        if k=='service' and n=='Plug_free':alpha=1-ease(t*3)
        if n in wires and k not in ('orange','upper_shell','lift_78') or n=='Cable_Service' and k=='lift_78':
            ob.hide_render=True
            ob=curves[n]
            ob.hide_render=False
            ob.data.bevel_factor_end=1
            ob.data.bevel_factor_start=0
            if k not in ('lift_78','release_plug','stow_plug'):
                u=ease((f-.1)*1.25*(1+.35*(len(wires)-1))-.35*wires.index(n))
                if k=='service':ob.data.bevel_factor_start=u
                else:ob.data.bevel_factor_end=1-u
                ob.hide_render=u>=.9999
        ob.color=(*((hot*.23,hot*.75,hot) if n in active and k!='cross_deck' else
              ((hot,hot*.38,.05) if n in active else ((.01,.14,.12) if 'Eye' in n else (0,0,0)))),alpha)
    for n in obj.keys()-visible:obj[n].hide_render=True

B.app.handlers.frame_change_pre.append(pose)
stamp={'sha256':M['source']['sha256'],'version':B.app.version_string,'samples':samples,'width':w,'fps':fps,
       'code':hashlib.sha256(Path(__file__).read_bytes()+(HERE/'choreography.py').read_bytes()+(HERE/'lead.py').read_bytes()+(src.parent/'opening.json').read_bytes()+(src.parent/'checks.json').read_bytes()).hexdigest()}
if (cache/'build.json').exists() and read(cache/'build.json')!=stamp:
    raise RuntimeError('Different scene settings in '+str(cache)+'. Archive that frames folder or use a fresh --output.')
(cache/'build.json').write_text(json.dumps(stamp,indent=2))
(out/('shots_'+mode+'.json')).write_text(json.dumps(plan,indent=1,ensure_ascii=False),encoding='utf8')
ranges=[opt.range or (1,plan[-1]['last'])]
if opt.only:
    if set(opt.only)-{x['key'] for x in plan}:raise ValueError('Unknown chapter key')
    ranges=[(x['first'],x['last']) for x in plan if x['key'] in opt.only]
for first,last in ranges:
    S.frame_end=last
    S.frame_start=first
    S.frame_set(first)
    print('Rendering',mode,'frame range',first,last,flush=True)
    B.ops.render.render(animation=True)
B.app.handlers.frame_change_pre.remove(pose)
if not opt.frames_only and not opt.proof and not opt.range and not opt.only:encode()
