"""Package the two videos, chapter browser and reproducible input files without frame caches."""
import zipfile,sys,subprocess
from choreography import *
def main():
    verified=read(ROOT/'verification.json')
    for mode in ('final','preview'):
        film=ROOT/('Orbit17_'+mode+'.mp4')
        assert hashlib.sha256(film.read_bytes()).hexdigest()==verified[mode]['sha256']
    # These frame indices use the 30 fps scene timings in the approved version.
    frames=[42,706,571,1076,2035,3708]
    expr='+'.join('eq(n\\,'+str(d)+')' for d in sorted(frames))
    subprocess.run(['ffmpeg','-v','error','-y','-threads','4','-i',str(ROOT/'Orbit17_final.mp4'),
        '-vf',f'select={expr},scale=720:406:flags=lanczos,tile=2x3:padding=6:margin=6:color=0x0F1E29',
        '-frames:v','1','-q:v','2',str(ROOT/'Orbit17_tong_quan.jpg')],check=True)
    files=['Orbit17_final.mp4','Orbit17_preview.mp4','Xem_thao_lap.html','Orbit17_tong_quan.jpg',
           'Orbit17_final_chapters.json','Orbit17_preview_chapters.json','verification.json','HUONG_DAN.md',
           'parts_manifest.csv','parts_manifest.json','shots_final.json','shots_preview.json','collision_24.json',
           'collision_30.json','flex_24.json','flex_30.json','choreography.py','lead.py','render_disassembly.py',
           'encode_video.py','encode_blocks.py','check_motion.py','check_lead.py','make_player.py',
           'verify_video.py','package_video.py']
    out=ROOT/'Orbit17_tron_bo.zip'
    with zipfile.ZipFile(out.with_suffix('.part.zip'),'w',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        z.writestr('MO_DAU.txt','Giải nén toàn bộ rồi mở render_output/Xem_thao_lap.html để xem và tìm linh kiện. Xem render_output/HUONG_DAN.md để chạy lại. Gói này dành cho video minh họa tháo lắp.')
        for name in files:
            rel='render_output/'+name
            if name=='parts_manifest.json':
                data=read(ROOT/name)
                data['source']['file']=DEFAULT.relative_to(ROOT.parent).as_posix()
                z.writestr(rel,json.dumps(data,ensure_ascii=False,indent=2))
            else:z.write(ROOT/name,rel,compress_type=zipfile.ZIP_STORED if name.endswith(('.mp4','.jpg')) else zipfile.ZIP_DEFLATED)
        for name in (DEFAULT.name,'Orbit17_Giu_vo.step','opening.json','checks.json'):
            f=DEFAULT.parent/name
            z.write(f,f.relative_to(ROOT.parent).as_posix())
    with zipfile.ZipFile(out.with_suffix('.part.zip')) as z:
        assert z.testzip() is None
        assert len(z.namelist())==len(files)+5
    out.with_suffix('.part.zip').replace(out)
    print('Verified',out,out.stat().st_size,'bytes')
if __name__=='__main__':main()
