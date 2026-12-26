"""Phase 1 only. Audit Orbit 17's native CAD-coordinate GLB. No bpy, no video.
Run: python render_output/inspect_assembly.py
The default GLB is the per-solid export from the matching STEP assembly.
This intentionally rejects baked-in axis changes, unexpected nodes and missing parts.
"""
import argparse
import collections
import csv
import hashlib
import json
import math
import re
import struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT = HERE.parent / 'Chassis/Orbit17/Ban_giu_vo/lap.glb'
XYZ = range(3)


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def save_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False)+'\n', encoding='utf-8')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rounded(seq):
    return [round(v, 5) + 0.0 for v in seq]


def box(lo, hi):
    return {'min_mm': rounded(lo), 'max_mm': rounded(hi),
            'size_mm': rounded(b-a for a, b in zip(lo, hi)),
            'center_mm': rounded((a+b)/2 for a, b in zip(lo, hi))}


def envelope(rows):
    return box([min(r['bbox']['min_mm'][i] for r in rows) for i in XYZ],
               [max(r['bbox']['max_mm'][i] for r in rows) for i in XYZ])


def inspect(path):
    raw = path.read_bytes()
    magic, ver, total = struct.unpack_from('<4sII', raw)
    require((magic, ver, total)==(b'glTF', 2, len(raw)), 'Not a valid GLB 2.0 container')
    chunks = {}
    offset = 12
    while offset < total:
        size, kind = struct.unpack_from('<I4s', raw, offset)
        offset += 8
        require(offset+size <= total and kind not in chunks, 'Invalid GLB chunk')
        chunks[kind] = memoryview(raw)[offset:offset+size]
        offset += size
    data = json.loads(bytes(chunks[b'JSON']))
    binary = chunks[b'BIN\x00']
    require(len(data['buffers'])==1 and 'uri' not in data['buffers'][0], 'One embedded buffer expected')
    require(not data.get('animations') and not data.get('skins'), 'Static, rigid CAD export required')
    nodes = data['nodes']
    ids = data['scenes'][data['scene']]['nodes']
    require(sorted(ids)==list(range(len(nodes))), 'This assembly must be a flat, active scene')
    require(sorted(n['mesh'] for n in nodes)==list(range(len(data['meshes']))), 'Mesh instancing or inactive mesh')
    require(len(set(n['name'] for n in nodes))==len(nodes), 'Duplicate names')

    def read(index, typ):
        a = data['accessors'][index]
        v = data['bufferViews'][a['bufferView']]
        require('sparse' not in a and a['type']==typ and v['buffer']==0, 'Unexpected accessor')
        fmt = {'VEC3':{5126:'3f'}, 'SCALAR':{5121:'B',5123:'H',5125:'I'}}[typ][a['componentType']]
        decoder = struct.Struct('<'+fmt)
        stride = v.get('byteStride', decoder.size)
        rel = a.get('byteOffset',0)
        start = v.get('byteOffset',0) + rel
        span = (a['count']-1)*stride + decoder.size
        require(stride>=decoder.size and a['count']>0 and rel+span<=v['byteLength'] and
                start+span<=len(binary), 'Bad accessor extent')
        return [decoder.unpack_from(binary,start+i*stride) for i in range(a['count'])]

    rows = {}
    for i in ids:
        node = nodes[i]
        name = node['name']
        require(not set(node).intersection({'rotation','scale','translation','matrix','children','skin','weights'}),
                'Expected pre-transformed model-space vertices for '+name)
        mesh = data['meshes'][node['mesh']]
        require(mesh['name']==name and len(mesh['primitives'])==1, name+' must be a named rigid mesh')
        prim = mesh['primitives'][0]
        require(prim.get('mode',4)==4 and not prim.get('targets'), 'Sketch or morph detected in '+name)
        pos_id = prim['attributes']['POSITION']
        verts = read(pos_id,'VEC3')
        idx = [v[0] for v in read(prim['indices'],'SCALAR')]
        require(all(math.isfinite(c) for v in verts for c in v), 'Nonfinite point in '+name)
        require(len(idx)%3==0 and set(idx)==set(range(len(verts))), 'Unused or invalid vertex in '+name)
        lo = list(map(min,zip(*verts)))
        hi = list(map(max,zip(*verts)))
        require(all(b>a for a,b in zip(lo,hi)), 'Non-3D bounds on '+name)
        acc = data['accessors'][pos_id]
        require(all(abs(acc[k][j]-p[j])<.0001 for k,p in [('min',lo),('max',hi)] for j in XYZ),
                'Declared and measured bounds disagree for '+name)
        # Each undirected edge must be used exactly twice, in opposing directions.
        edges = {}
        for k in range(0,len(idx),3):
            a,b,c = idx[k:k+3]
            require(a!=b and b!=c and c!=a, 'Collapsed face in '+name)
            for u,v in ((a,b),(b,c),(c,a)):
                key = (min(u,v),max(u,v))
                direction = 1 if u<v else -1
                if key in edges:
                    require(edges[key]==-direction, 'Non-manifold or reversed winding in '+name)
                    edges[key]=0
                else:
                    edges[key]=direction
        require(not any(edges.values()), 'Open edge in '+name)
        rows[name]={'name':name,'node_index':i,'mesh_index':node['mesh'],'vertex_count':len(verts),
                    'triangle_count':len(idx)//3,'closed_edges':True,'bbox':box(lo,hi)}
    return rows


def scene_axis(axis):
    return {'+X':'-X','-X':'+X','+Y':'-Y','-Y':'+Y'}.get(axis,axis)


def subgroups(rows, meta):
    # Every mesh has exactly one owning unit. Carrier motion is recorded separately.
    groups=[]
    index={}
    def select(pattern):
        return [n for n in rows if re.fullmatch(pattern,n)]
    def add(step, key, label, members, axis, method='rigid', note=''):
        names=members.split() if isinstance(members,str) else members
        require(names and set(names)<=rows.keys(), f'Unknown or empty unit {key}: {set(names)-rows.keys()}')
        for name in names:
            require(name not in index,'More than one owner for '+name)
            index[name]=key
        require(key not in {g['id'] for g in groups},'Duplicate group '+key)
        groups.append(dict(id=key,step=step,label_vi=label,method=method,axis_cad=axis,
                           axis_scene=scene_axis(axis),names=names,notes_vi=note))
    add(1,'lid_bolts','Hai vít nắp M3 × 40','Screw_M3x40_Lid_L Screw_M3x40_Lid_R','+Z','unscrew',
        'Tán nằm trong hai thanh phía dưới, giữ tại chỗ.')
    add(1,'lid','Nắp khay pin có khe thoáng','cover','+Z')
    add(2,'visor','Mặt nạ và hai mắt trang trí','faceplate leftEye rightEye','-Y','adhesive',
        'Tách lớp dán trước khi đưa ra phía trước. Hai mắt đi cùng mặt nạ. Không có OLED hoặc cảm biến trước.')
    add(3,'frame_nuts','Bốn tán dưới thân',select(r'Nut_Rod_..'),'-Z','unscrew')
    add(3,'frame_washers','Bốn long đen dưới thân',select(r'Washer_Rod_..'),'-Z')
    add(3,'frame_screws','Bốn vít thân M3 × 100',select(r'Screw_M3x100_Stack_..'),'+Z','unscrew')
    add(3,'upper_shell','Vỏ trắng kiêm sàn pin','batteryDeck','+Z','carrier',
        'Nâng cùng khay pin, dây rút, công tắc và giắc. Dừng ở 78 mm để nhả giắc trước khi tách hẳn.')
    add(3,'upper_posts','Bốn trụ cao 56 mm',select(r'long[LR][FB]'),'+Z','sequential')
    add(3,'cross_deck','Dây motor và I²C qua sàn','Cable_NEMA_L Cable_NEMA_R Cable_I2C',None,'flex',
        'Rút đầu giắc trên, luồn dây ngược qua khe sàn trước khi nhấc. Không kéo cứng theo một trục.')
    add(3,'orange','Sàn điện tử có viền cam','electronicsDeck','+Z','carrier',
        'Viền đúc liền sàn. Nhấc cả cụm mạch và phụ kiện, tháo lẻ trên bàn ở bước 5.')
    for side,vi,axis in [('L','trái','-X'),('R','phải','+X')]:
        add(4,'wheel_'+side,'Bánh '+vi+' và chi tiết vành',select('wheel'+side+r'(?:_.*)?'),axis,'rigid',
            'Chi tiết vành và lốp thuộc cùng một bánh có sẵn. Không tách riêng từng nan.')
        add(4,'hub_'+side,'Khớp lục giác '+vi,'hub'+side,axis,'release',
            'Nhả cơ cấu khóa của khớp trước. Cơ cấu hãm chi tiết chưa được dựng.')
    add(5,'lid_harness','Dây pin và công tắc','Cable_Pack_Switch Cable_Switch_Node Cable_Pack_Node',None,'flex',
        'Tách ở đầu nối có thể tháo. Giữ dây gắn cố định với cụm tương ứng nếu đấu hàn.')
    add(5,'ties','Hai dây rút và đầu khóa','Tie_L Lock_L Tie_R Lock_R',None,'consumable',
        'Giữ thanh và tán khi nhả dây. Dùng dây rút mới khi lắp lại.')
    add(5,'rails','Hai thanh giữ tán và hai tán nắp','railLft railRgt Nut_Lid_L Nut_Lid_R','-Z','tray',
        'Hạ hai thanh, giữ tán khỏi rơi, lấy tán khỏi hốc khi đã đặt lên bàn.')
    add(5,'pack','Khay pin 3 × 18650','battery','+Z','rigid','Một khối đại diện cho cụm pin và khay.')
    add(5,'rim','Khung chặn khay','packStop','+Z')
    add(5,'rocker','Công tắc bập bênh','switchBody RockerFoot RockerKey RockerDot','+Z','release',
        'Nhả lẫy ở mặt dưới. Giữ phím, vạch chỉ và đế cùng nhau.')
    add(5,'fixed_plug','Nửa giắc trên và đệm dán','Plug_fixed Bond_plug','-Z','adhesive')
    add(5,'service','Đầu giắc dưới và dây chừa','Plug_free Cable_Service',None,'flex',
        'Ở bước 3, đầu rời dịch +4 mm theo Y gốc. Dây chừa đi theo nếp uốn. Đến bước 5 mới tách khỏi sàn.')
    add(5,'signal','Bốn dây STEP và DIR',select(r'Cable_(STEP|DIR)_[LR]'),None,'flex')
    add(5,'power','Các bó nguồn trên sàn cam','Cable_DriverSupply_L Cable_DriverSupply_R Cable_RegIn Cable_RegOut',None,'flex')
    add(5,'splice','Điểm gom dây và đệm dán','PowerSplice Bond_splice','+Z','adhesive')
    boards=[
        ('esp','ESP32 30 chân và đế', ['esp','USB_black','USB_tongue']+select('ESP_.*')),
        ('driverL','A4988 trái', 'driverL capL heatsinkL MotorJack_L LogicJack_L PowerJack_L'),
        ('driverR','A4988 phải', 'driverR capR heatsinkR MotorJack_R LogicJack_R PowerJack_R'),
        ('buck','LM2596 thường','buck BuckIn BuckOut BuckCoil'),
        ('imu','MPU6050 trên GY-521','imu IMU_header')]
    for key,vi,parts in boards:
        if key=='imu':
            add(5,'short_posts','Bốn trụ cao 27 mm',select(r'short[LR][FB]'),'+Z','sequential')
        for prefix,label,axis,mode in [('Nut_','Tán','-Z','unscrew'),('Washer_','Long đen','-Z','sequential'),
                                       ('Screw_M3x[0-9]+_','Vít','+Z','unscrew')]:
            add(5,key+'_'+prefix.split('_')[0].lower(),label+' · '+vi,
                select(prefix+key+r'_\d'),axis,mode)
        add(5,key,vi,parts,'+Z','module','Cọc, linh kiện gắn bo và các chi tiết cổng đi cùng bo.')
        add(5,key+'_spacers','Cữ kê · '+vi,select('Spacer_'+key+r'_\d'),'+Z','sequential')
    for side,vi,axis in [('L','trái','-X'),('R','phải','+X')]:
        add(5,'foot_nuts_'+side,'Tán chân gá '+vi,select('Nut_Foot_'+side+r'[FB]\d'),'-Z','unscrew')
        add(5,'foot_washers_'+side,'Long đen chân gá '+vi,select('Washer_Foot_'+side+r'[FB]\d'),'-Z','sequential')
        add(5,'foot_bolts_'+side,'Vít chân gá '+vi,select('Screw_M3x12_Foot_'+side+r'[FB]\d'),'+Z','unscrew')
        add(5,'nema_'+side,'Động cơ NEMA 17 '+vi,'motor'+side+' connector'+side+' spindle'+side+' boss'+side,
            '-Z','carrier','Đỡ và hạ cùng gá xuống khi thân đã được kê cao. Trục, gờ định tâm và jack đi cùng motor.')
        add(5,'motor_bolts_'+side,'Vít bích NEMA '+vi,select('Screw_M3x8_NEMA_'+side+r'\d'),axis,'unscrew')
        add(5,'mount_'+side,'Gá động cơ '+vi,'mount'+side,axis,'rigid','Trượt gá ra phía đầu trục trên bàn.')
    add(5,'base','Đế dưới làm chuẩn cố định','lowerDeck',None,'anchor','Giữ lại trên giá đỡ đến cuối trình tự.')
    require(set(index)==set(rows),'Unmapped meshes: '+str(sorted(set(rows)-set(index))))
    for g in groups:
        g['count']=len(g['names'])
        g['bbox']=envelope([rows[n] for n in g['names']])
    return groups,index

STEPS = [
    ('Nắp pin', 'Tháo hai vít M3 × 40 rồi nhấc nắp theo +Z.'),
    ('Mặt nạ trước', 'Tách cụm mặt nạ dán và hai mắt theo +Y của cảnh. Cổng USB ở lại với ESP32.'),
    ('Vỏ trắng và sàn cam', 'Giữ thân trên giá. Tháo liên kết M3, nâng cụm trên, nhả giắc, tháo trụ và gỡ dây qua tầng. Nhấc sàn cam cùng mạch.'),
    ('Bánh và khớp nối', 'Tháo hai bánh ra ngoài dọc trục X rồi rút hai khớp. Giữ nguyên các chi tiết của từng bánh.'),
    ('Linh kiện bên trong', 'Làm lần lượt trên các cụm đã hạ xuống bàn. Tháo pin, công tắc, dây, ESP32, hai A4988, LM2596, IMU và hai NEMA 17. Giữ đế làm chuẩn.')]
DECISIONS = [
    'Nắp 07 che pin. Không có khối loa hoặc OLED trong bản này. Hai mắt là chi tiết trang trí.',
    'Đề xuất xoay toàn cảnh 180° quanh Z. Phía trước là −Y trong CAD và +Y trong cảnh. Hai dấu X cũng đổi theo, không lật gương.',
    'Viền cam và sàn điện tử là một mesh. Bước 3 nhấc cả cụm đã gỡ dây xuyên tầng. Bước 5 tách các bo trên mặt bàn.',
    'Khay pin và ba cell dùng chung một khối. Tháo thành cụm, không dựng thêm ba viên rời.',
    'Mặt nạ và đệm dán cần nhả liên kết. Khi lắp lại minh họa đệm dán và dây rút thay thế. Giữ khung trên giá để có chỗ thao tác phía dưới.']
METHODS = {'rigid':'Rút nguyên cụm','unscrew':'Tháo ren','adhesive':'Nhả lớp dán','carrier':'Mang theo cụm con',
           'sequential':'Tháo lần lượt','flex':'Gỡ dây mềm','release':'Nhả khóa','consumable':'Thay khi lắp',
           'tray':'Đỡ tán trong hốc','module':'Nhấc nguyên bo','anchor':'Giữ cố định'}


def make_manifest(path):
    rows=inspect(path)
    src=path.parent
    meta=read_json(src/'groups.json')
    require(set(meta)==set(rows),'groups.json differs from GLB')
    groups,owner=subgroups(rows,meta)
    bykey={g['id']:g for g in groups}
    require(len(bykey)==len(groups),'Duplicate unit')
    opened=read_json(src/'opening.json')
    checks=read_json(src/'checks.json')
    lifts=opened['snapshots']
    require(all(not p['collisions'] for p in lifts),'Prior service poses not clear')
    step=src/'Orbit17_Giu_vo.step'
    products=re.findall(r"PRODUCT\(\s*'([^']+)'",step.read_text('ascii'))[1:]
    require(sorted(products)==sorted(rows),'STEP product names do not match GLB')
    bounds=envelope(rows.values())
    require(all(abs(a-b)<.01 for side,field in enumerate(('min_mm','max_mm'))
                for a,b in zip(bounds[field],checks['STEP']['bounds_mm'][side])), 'Bounds differ from STEP report')
    require(rows['faceplate']['bbox']['center_mm'][1]<0 and rows['wheelL']['bbox']['center_mm'][0]<0 and
            rows['cover']['bbox']['center_mm'][2]>125,'Axis or scale mismatch')
    require(set(opened['removed'])==set(bykey['frame_screws']['names']),'Check long bolts')
    upper=set(opened['lifted'])-set(bykey['lid']['names']+bykey['lid_bolts']['names']+bykey['visor']['names'])
    require(upper==set(n for n,k in owner.items() if k in
            {'upper_shell','lid_harness','ties','rails','pack','rim','rocker','fixed_plug'})|{'Plug_free'},
            'Unexpected components during upper shell lift')
    parked_upper=upper-{'Plug_free'}
    mid={n for n,k in owner.items() if k in {'orange','signal','power','splice','service'}
         or k.split('_')[0] in {'esp','driverL','driverR','buck'}}
    carried={'upper_shell':parked_upper,'orange':mid}
    for side in 'LR':
        carried['nema_'+side]=set(bykey['nema_'+side]['names']+bykey['mount_'+side]['names']+
                                   bykey['motor_bolts_'+side]['names'])
    table=[]
    actions=[]
    def action(step,key,members,how,axis=None,note='',distance=None,reverse=None):
        require(set(members)<=rows.keys(),key)
        operation=dict(id=key,step=step,method=how,axis_cad=axis,axis_scene=scene_axis(axis),
                       mesh_names=sorted(members),notes_vi=note)
        if distance is not None:
            operation.update(distance_mm=distance)
        if reverse:
            operation['reassembly_note_vi']=reverse
        actions.append(operation)

    for count,g in enumerate(groups,1):
        g['order']=count
        g['method_vi']=METHODS[g['method']]
        key=g['id']
        members=carried.get(key,set(g['names']))
        if key=='upper_shell':
            action(3,'lift_78',upper,'lift_with_flexible_lead','+Z',
                   'Giắc rời đi lên cùng vỏ. Dây Cable_Service thay đổi hình dạng theo dữ liệu mở vỏ.',78)
            actions[-1]['flex_deform_names']=['Cable_Service']
            action(3,'release_plug',['Plug_free'],'disconnect','+Y','Dịch giắc về sau rồi để lại phía sàn cam.',4)
            actions[-1]['flex_deform_names']=['Cable_Service']
            action(3,'stow_plug',['Plug_free','Cable_Service'],'flex',None,'Đưa đầu dây ra khỏi vùng nhấc vỏ.')
        if key=='base':
            g['stationary']=True
        else:
            action(g['step'],key,members,g['method'],g['axis_cad'],g['notes_vi'],
                   reverse={'ties':'Lắp hai dây rút mới.','visor':'Căn cửa USB và dán lại cụm mặt nạ.',
                            'fixed_plug':'Dùng đệm dán phù hợp.','splice':'Dùng đệm dán phù hợp.'}.get(key))
        if key in carried:
            g['transport_meshes']=sorted(members)
            g['transport_bbox']=envelope([rows[n] for n in members])
        for name in g['names']:
            row=rows[name]
            row.update(category=meta[name]['group'],color_hex=meta[name]['hex'],step=g['step'],
                       unit_id=key,unit_label_vi=g['label_vi'],order=count,axis_cad=g['axis_cad'],
                       axis_scene=g['axis_scene'],method=g['method'])
            if name.startswith('Cable_'):
                row['cable']={k:meta[name][k] for k in ('title','ends','length','od','family')}
            table.append(row)
    for row in table:
        row['action_ids']=[a['id'] for a in actions if row['name'] in a['mesh_names']+a.get('flex_deform_names',[])]
        require(bool(row['action_ids']) or row['name']=='lowerDeck','No motion entry: '+row['name'])
    require(len(table)==len(rows)==len({r['name'] for r in table}),'Incomplete ownership map')
    stages=[dict(step=i,title_vi=title,description_vi=note,mesh_count=sum(r['step']==i for r in table),
                 unit_ids=[g['id'] for g in groups if g['step']==i],
                 action_ids=[a['id'] for a in actions if a['step']==i]) for i,(title,note) in enumerate(STEPS,1)]
    return {
        'schema_version':'1.0','status':'pending_user_approval','phase':1,
        'source':{'file':path.relative_to(HERE.parent).as_posix() if path.is_relative_to(HERE.parent) else path.name,'sha256':sha(path),'format':'GLB 2.0','native_units':'mm',
                  'companion_step':step.name,'step_sha256':sha(step),'matching_product_names':len(products),
                  'geometry_read_from':'indexed GLB POSITION arrays, identity node transforms',
                  'opening_data':{'file':'opening.json','sha256':sha(src/'opening.json'),
                                  'poses':len(lifts),'lift_mm':lifts[-1]['lift'],'plug_shift_mm':lifts[-1]['plug_shift']}},
        'coordinates':{'units':'mm','up_cad':'+Z','front_cad':'-Y','axle_cad':'X',
                       'origin_vi':'Giữa trục bánh. Tâm là trung điểm hộp bao AABB, không phải trọng tâm.',
                       'front_scene':'+Y','up_scene':'+Z','cad_mm_to_scene_mm':[[-1,0,0],[0,-1,0],[0,0,1]],
                       'scene_mm_to_m':0.001,'note_vi':'GLB này lưu trực tiếp số đo CAD mm và Z đứng. Khi nhập glTF cần tránh đổi trục và tỷ lệ lần thứ hai.'},
        'summary':{'mesh_count':len(rows),'units':len(groups),'action_count':len(actions),
                   'vertices':sum(p['vertex_count'] for p in table),'triangles':sum(p['triangle_count'] for p in table),
                   'types':dict(collections.Counter(p['category'] for p in table)),
                   'bbox':bounds,'unmapped':[], 'duplicate_owners':[], 'non_triangle_primitives':0,
                   'closed_meshes':sum(r['closed_edges'] for r in table)},
        'approval_points_vi':DECISIONS,'steps':stages,'units':groups,'parts':table,
        'disassembly_actions':actions,'reassembly_action_ids':[a['id'] for a in reversed(actions)],
        'scope_vi':'Mỗi mesh thuộc một nhóm duy nhất. Các nhóm chở có thể di chuyển trước khi tháo lẻ. Dùng thứ tự ngược và hướng ngược khi lắp. Chưa kiểm tra va chạm toàn bộ chuyển động hoặc dựng phim.'}


def csv_rows(doc):
    for r in doc['parts']:
        b=r['bbox']
        yield [r['step'],r['order'],r['unit_id'],r['unit_label_vi'],r['mesh_index'],r['name'],
               r['axis_cad'] or '—',r['axis_scene'] or '—',METHODS[r['method']],
               *b['size_mm'],*b['center_mm'],*b['min_mm'],*b['max_mm'],r['triangle_count']]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model',nargs='?',type=Path,default=DEFAULT)
    parser.add_argument('--out',type=Path,default=HERE)
    args=parser.parse_args()
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    doc=make_manifest(args.model.resolve())
    save_json(out/'parts_manifest.json',doc)
    with (out/'parts_manifest.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['Bước','Thứ tự','Mã nhóm','Cụm thao tác','ID mesh','Tên mesh','Trục CAD','Trục cảnh','Thao tác',
                    *[f'{key} {dim} (mm)' for key in ('Kích thước','Tâm','Min','Max') for dim in 'XYZ'],'Tam giác'])
        w.writerows(csv_rows(doc))
    template=HERE/'review_template.html'
    if template.is_file():
        content=template.read_text(encoding='utf8').replace('MANIFEST_DATA',json.dumps(doc,ensure_ascii=False).replace('</','<\\/'))
        (out/'duyet_linh_kien.html').write_text(content,encoding='utf8')
    print(json.dumps(doc['summary'],ensure_ascii=False))
    for stage in doc['steps']:
        print(stage['step'],stage['title_vi'], stage['mesh_count'],'mesh')
    for r in doc['parts']:
        print(f"{r['step']}.{r['order']:02d} {r['name']:<27}  XYZ={r['bbox']['size_mm']}  center={r['bbox']['center_mm']}")

if __name__=='__main__':
    main()
