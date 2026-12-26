"""Choreography in source CAD millimetres. One timeline drives both directions."""
from pathlib import Path
import itertools, json, math, hashlib
ROOT=Path(__file__).resolve().parent
def read(p): return json.loads(p.read_text(encoding="utf-8"))
M=read(ROOT/"parts_manifest.json")
DEFAULT=ROOT.parent/"Chassis"/"Orbit17"/"Ban_giu_vo"/"lap.glb"
PARTS={x['name']:x for x in M['parts']}
A=M["disassembly_actions"]
INDEX={x['id']:x for x in A}
def group(key): return set(INDEX[key]["mesh_names"])
boards={'esp':'ESP32 · 30 chân','driverL':'A4988 trái','driverR':'A4988 phải','buck':'LM2596','imu':'MPU6050'}
def ease(x):
    x=max(0,min(1,x))
    return x*x*(3-2*x)
def axis(k): return INDEX[k]['axis_cad']
def side(k): return 'trái' if k.endswith('_L') else 'phải'
def bounds(names):
    bb=[PARTS[n]["bbox"] for n in names]
    return [[func(b[field][i] for b in bb) for i in range(3)] for field,func in [('min_mm',min),('max_mm',max)]]
def label(k):
    titles={
    'hero':('Robot tự cân bằng','Lắp ráp hoàn tất','ORBIT 17   /   HAI BÁNH  Ø80'),
    'end':('Khung đế đã tách rời','Bắt đầu từ khung đế','ORBIT 17   /   KHUNG CHÍNH'),
    'lid_bolts':('Tháo 2 vít nắp','Siết 2 vít nắp','M3 × 40   /   GIỮ TÁN TRONG THANH'),
    'lid':('Nhấc nắp khay pin','Đặt nắp khay pin','NẮP CÓ KHE THOÁNG'),
    'visor':('Gỡ mặt nạ trước','Gắn mặt nạ trước','HAI MẮT TRANG TRÍ'),
    'frame_nuts':('Tháo 4 tán dưới đế','Siết 4 tán dưới đế','GIỮ ĐẦU VÍT Ở MẶT TRÊN'),
    'frame_washers':('Lấy 4 vòng đệm','Đặt 4 vòng đệm','MẶT DƯỚI KHUNG'),
    'frame_screws':('Rút 4 vít xuyên thân','Luồn 4 vít xuyên thân','M3 × 100   /   GIỮ CÁC TẦNG THẲNG HÀNG'),
    'lift_78':('Nâng vỏ trắng 78 mm','Hạ vỏ trắng 78 mm','ĐỠ VỎ   /   KHÔNG KÉO CĂNG DÂY'),
    'release_plug':('Tách giắc nguồn 4 mm','Nối giắc nguồn 4 mm','GÓC SAU   /   CẦM THÂN GIẮC'),
    'stow_plug':('Hạ đầu dây nguồn','Đưa dây lên giắc trên','ĐI DÂY THEO NẾP UỐN'),
    'upper_shell':('Tách cụm vỏ trắng','Đưa cụm vỏ vào vị trí','VỎ TRÊN VÀ SÀN PIN'),
    'upper_posts':('Rút 4 trụ dài','Đặt 4 trụ dài','TRỤ 56 mm'),
    'cross_deck':('Rút dây qua khe sàn','Luồn dây qua khe sàn','I²C   /   HAI ĐỘNG CƠ'),
    'orange':('Nhấc sàn điện tử','Hạ sàn điện tử','VIỀN CAM ĐÚC LIỀN VỚI SÀN'),
    'lid_harness':('Ngắt dây khay pin','Nối dây khay pin','NGUỒN   /   CÔNG TẮC   /   GIẮC TRÊN'),
    'ties':('Cắt 2 dây rút','Luồn 2 dây rút mới','ĐỠ THANH VÀ TÁN'),
    'rails':('Hạ 2 thanh giữ tán','Đặt 2 thanh giữ tán','MẶT DƯỚI KHAY PIN'),
    'pack':('Nhấc khay 3 pin 18650','Đặt khay 3 pin 18650','CỤM PIN'),
    'rim':('Gỡ khung chặn pin','Gắn khung chặn pin','SÀN PIN'),
    'rocker':('Nhả lẫy và rút công tắc','Gài công tắc bập bênh','LẪY Ở MẶT DƯỚI'),
    'fixed_plug':('Gỡ nửa giắc trên','Cố định nửa giắc trên','GIẮC VÀ ĐỆM DÁN'),
    'service':('Tách dây nguồn chờ','Đặt dây nguồn chờ','GIẮC DƯỚI   /   SÀN ĐIỆN TỬ'),
    'signal':('Rút 4 dây tín hiệu','Nối 4 dây tín hiệu','STEP VÀ DIR   /   ESP32 ↔ A4988'),
    'power':('Tách các bó dây nguồn','Nối các bó dây nguồn','A4988   /   LM2596   /   ESP32'),
    'splice':('Gỡ điểm gom dây','Gắn điểm gom dây','ĐIỂM CHIA NGUỒN VÀ ĐỆM DÁN'),
    'short_posts':('Rút 4 trụ ngắn','Đặt 4 trụ ngắn','TRỤ 27 mm'),
    }
    if k in titles: return titles[k]
    b=k.split('_')[0]
    if b in boards:
        name=boards[b]
        count=len(group(k))
        screw='M3 × 14' if b=='imu' else 'M3 × 16'
        if k==b:return 'Nhấc '+name,'Đặt '+name,'BO MẠCH VÀ LINH KIỆN GẮN KÈM'
        verbs={'nut':('Tháo','Siết','tán','MẶT DƯỚI'),'washer':('Lấy','Đặt','vòng đệm','MẶT DƯỚI'),
               'screw':('Rút','Lắp','vít',screw),'spacers':('Nhấc','Đặt','cữ kê','MẶT TRÊN')}
        u,v,w,q=verbs[k.split('_')[1]]
        return f'{u} {count} {w}',f'{v} {count} {w}',name.upper()+'   /   '+q
    d=side(k)
    name,job,back,detail={
      'wheel':('bánh','Tháo','Lắp','BÁNH Ø80'),
      'hub':('khớp lục giác','Rút','Gắn','NHẢ KHÓA TRƯỚC KHI RÚT'),
      'foot_nuts':('4 tán chân gá','Tháo','Siết','MẶT DƯỚI'),
      'foot_washers':('4 vòng đệm chân gá','Lấy','Đặt','MẶT DƯỚI'),
      'foot_bolts':('4 vít chân gá','Rút','Lắp','M3 × 12'),
      'nema':('NEMA 17','Hạ cụm','Nâng cụm','ĐỠ GÁ VÀ ĐỘNG CƠ'),
      'motor_bolts':('4 vít bích','Rút','Lắp','NEMA 17   /   M3 × 8'),
      'mount':('gá động cơ','Tách','Lồng','TRƯỢT DỌC THEO TRỤC')
    }[k[:-2]]
    if b=='hub':detail=('NHẢ KHÓA TRƯỚC KHI RÚT','KHÓA KHỚP SAU KHI LẮP')
    return job+' '+name+' '+d,back+' '+name+' '+d,detail

# Separate workbench shots use intact subassemblies in their own local frames.
def shots():
    live=set(PARTS)
    yield 'hero',live.copy()
    base=None
    for act in A:
        k=act["id"]
        if k=="lid_harness":
            base=live.copy()
            live=group("upper_shell")
        if k=="service":live=group("orange")
        if k=="short_posts":live=base.copy()
        if k.startswith('motor_bolts_'):
            base=live.copy()
            live=group("nema_"+k[-1])
        assert group(k)<=live,(k,group(k)-live)
        yield k,live.copy()
        if k not in ('lift_78','release_plug','stow_plug'):
            live-=group(k)
        if k.startswith("mount_"):live=base.copy()
    assert live=={'lowerDeck'}
    yield "end",live

def travel(k,live):
    if k=='lift_78':return 78.
    if k=='release_plug':return 4.
    if not axis(k):return 0.
    ax='XYZ'.index(axis(k)[1])
    sign=1 if axis(k)[0]=='+' else -1
    active=group(k)
    # Clear the far end of every part which overlaps the transverse projection.
    # Motion starts 78 mm above nominal after the plug has been released.
    start=78 if k=='upper_shell' else 0
    d=0
    for n in sorted(active):
        a,b=bounds([n])
        for other in live-active:
            c,e=bounds([other])
            if all(min(b[i],e[i])-max(a[i],c[i])>0.0001 for i in range(3) if i!=ax):
                d=max(d,(e[ax]-a[ax]-start if sign>0 else b[ax]-c[ax]))
    gap=12 if k.split('_')[0] in boards else 18
    if k.startswith('foot_'):gap=13
    target={'lid':49,'visor':52,'wheel_L':57,'wheel_R':57,'upper_shell':65,
            'orange':68,'upper_posts':64,'short_posts':39,'pack':39,'rim':29,
            'nema_L':61,'nema_R':61,'mount_L':56,'mount_R':56,'rails':65}.get(k,0)
    if k in ('imu_nut','imu_washer'):
        # Stop after clearing the screw, above the motor connectors.
        bottom=bounds(active)[0][2]
        obstacle=max(bounds([n])[1][2] for n in ('connectorL','connectorR'))
        return round(min(14.,bottom-obstacle-5),2)
    return round(max(target,d+gap),2)

def duration(k):
    if k in ('hero','lift_78','cross_deck','power','stow_plug','lid_harness'):return 1.8
    if k in ('signal','release_plug','orange','upper_shell','frame_screws','service','ties','rails'):return 1.45
    if k.endswith(('_nut','_washer','_spacers')) or k.startswith(('foot_nuts','foot_washers')):return .88
    if k=='end':return .85
    return 1.14

def timeline(fps,proof=False):
    start=1
    for k,live in shots():
        n=3 if proof else round(duration(k)*fps)
        d=travel(k,live) if k in INDEX else 0
        yield dict(key=k,first=start,last=start+n-1,distance=d,visible=sorted(live),labels=label(k))
        start+=n
def verify(src):
    if hashlib.sha256(src.read_bytes()).hexdigest()!=M['source']['sha256']:
        raise ValueError('GLB differs from the approved parts_manifest.json. Inspect again before animating.')
    assert list(reversed(list(INDEX)))==M['reassembly_action_ids']
    assert not read(src.parent/'checks.json')['collisions']
    assert not any(s['collisions'] for s in read(src.parent/'opening.json')['snapshots'])
if __name__=='__main__':
    verify(DEFAULT)
    for shot in timeline(30):print(shot['key'],shot['distance'],shot['last'])
