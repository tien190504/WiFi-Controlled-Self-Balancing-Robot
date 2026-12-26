"""Verify frame timing, Vietnamese chapters, film integrity and source identity."""
import json,sys,hashlib,subprocess
from choreography import *
from encode_video import cues
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def probe(file,fields):
    return json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',*fields,'-of','json',str(file)]))
def check(mode):
    fps,w,h=(30,1920,1080) if mode=='final' else (24,1280,720)
    film=ROOT/('Orbit17_'+mode+'.mp4')
    t=list(cues(list(timeline(fps)),fps))
    total=t[-1]['end']
    assert len(t)==136
    assert [c['key'] for c in t[1:67]]==list(INDEX)
    assert [c['key'] for c in t[69:-1]]==M['reassembly_action_ids']
    info=probe(film,['-show_chapters','-show_streams'])
    v=info['streams'][0]
    assert v['codec_name']=='h264' and v['pix_fmt']=='yuv420p'
    assert (v['width'],v['height'])==(w,h)
    assert v['avg_frame_rate']==f'{fps}/1' and int(v['nb_frames'])==total
    assert len(info['chapters'])==136
    for a,b in zip(info['chapters'],t):
        assert b['title'] in a['tags']['title'],(a,b['title'])
        assert abs(float(a['start_time'])-b['start']/fps)<.002
        assert abs(float(a['end_time'])-b['end']/fps)<.002
    pkts=probe(film,['-show_entries','packet=pts_time'])['packets']
    pts=sorted(float(k['pts_time']) for k in pkts)
    assert len(pts)==total
    err=max(abs(t-i/fps) for i,t in enumerate(pts))
    assert err<.00001,err
    subprocess.run(['ffmpeg','-v','error','-xerror','-threads','4','-i',str(film),'-map','0:v:0','-f','null','-'],check=True)
    print('Validated',film.name,total,'frames',len(t),'chapters',flush=True)
    rigid=read(ROOT/f'collision_{fps}.json')
    flexible=read(ROOT/f'flex_{fps}.json')
    assert rigid['collisions']==flexible['collisions']==0
    assert rigid['step_sha256']==flexible['step_sha256']==M['source']['step_sha256']
    return dict(file=film.name,size_bytes=film.stat().st_size,sha256=sha(film),width=w,height=h,fps=fps,codec=v['codec_name'],
        pix_fmt=v['pix_fmt'],frames=total,duration_s=total/fps,chapter_count=len(t),reverse_at_s=t[68]['start']/fps,
        max_pts_error_s=err,decode_ok=True,rigid_common_tests=rigid['common_tests'],service_common_tests=flexible['common_tests'],
        max_service_length_error_mm=flexible['max_length_error_mm'],interferences_detected=0)
if __name__=='__main__':
    verify(DEFAULT)
    assert sha(DEFAULT.parent/'Orbit17_Giu_vo.step')==M['source']['step_sha256']
    info={k:check(k) for k in ('final','preview')}
    info['scope']='Discrete CAD poses. Does not simulate tool access, threads, cutting ties, adhesive release or wire mechanics.'
    info['input_sha256']=M['source']['sha256']
    (ROOT/'verification.json').write_text(json.dumps(info,indent=2),encoding='utf8')
