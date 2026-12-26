"""Optional incremental encoder. Finish blocks while the GPU renders later chapters."""
import sys,json,subprocess,hashlib,time,os,argparse
from pathlib import Path
from encode_video import cues,make_graph
from choreography import timeline,ROOT
def incremental(mode,folder,font):
    fps,w,h=(30,1920,1080) if mode=='final' else (24,1280,720)
    source=folder/('frames_'+mode)
    plan=list(timeline(fps))
    all_cues=list(cues(plan,fps))
    total=all_cues[-1]['end']
    out=folder/('Orbit17_'+mode+'.mp4')
    batches=source/'blocks'
    batches.mkdir(parents=True,exist_ok=True)
    def frame(i):return source/f'{i:04d}.jpg'
    def good(i):
        p=frame(i)
        if not p.is_file() or p.stat().st_size<500:return False
        try:
            with p.open('rb') as f:
                f.seek(-2,2)
                return f.read()==b'\xff\xd9'
        except OSError:return False
    manifest=[]
    for offset in range(0,len(plan),6):
        keys={x['key'] for x in plan[offset:offset+6]}
        segments=[[c for c in all_cues if c['key'] in keys and c['reverse']==rev] for rev in (False,True)]
        flat=sorted({i for t in segments[0] for i in t['ids']})
        start=time.time()
        while not good(flat[-1]) or not all(good(i) for i in flat):
            if time.time()-start>1200:raise TimeoutError((mode,flat[-1]))
            time.sleep(2)
        for group in segments:
            first=group[0]['start']
            length=group[-1]['end']-first
            name=f'{first:05d}'
            graph=batches/(name+'.filters')
            video=batches/(name+'.mp4')
            sig=batches/(name+'.txt')
            temp=batches/(name+'.part.mp4')
            content=make_graph(group,font,w,h)
            import re
            content=re.sub(r"between\(n,(\d+),(\d+)\)",lambda x:f"between(n,{int(x[1])-first},{int(x[2])-first})",content)
            # Draw progress against the running time of the complete video.
            for t in group:
                old=max(2,round(w*t['end']/group[-1]['end']))
                new=max(2,round(w*t['end']/total))
                content=content.replace(f':w={old}:h={round(4*w/1920)}:',f':w={new}:h={round(4*w/1920)}:',1)
            manifest.append((first,video,length))
            dig=hashlib.sha256(content.encode())
            for i in flat:dig.update(frame(i).read_bytes())
            if video.is_file() and sig.is_file() and sig.read_text()==dig.hexdigest():continue
            graph.write_text(content,encoding='utf8')
            cmd=['ffmpeg','-v','error','-nostdin','-y','-f','image2pipe','-framerate',str(fps),'-c:v','mjpeg','-i','pipe:0',
              '-/filter:v',str(graph),'-c:v','libx264','-pix_fmt','yuv420p','-preset','veryfast','-crf','16' if w==1920 else '18',
              '-threads','5','-filter_threads','3','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709',
              '-video_track_timescale',str(fps*1000),str(temp)]
            with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
                last=None
                for t in group:
                    for i in t['ids']:
                        if i!=last:buf=frame(i).read_bytes()
                        proc.stdin.write(buf)
                        last=i
                proc.stdin.close()
                if proc.wait():raise RuntimeError('FFmpeg block encoding failed')
            os.replace(temp,video)
            sig.write_text(dig.hexdigest())
            print('Ready',video.name,length,'frames',group[0]['key'],group[-1]['key'],flush=True)
    listing=batches/'join.ffconcat'
    listing.write_text('ffconcat version 1.0\n'+''.join(f"file '{p.name}'\nduration {n/fps:.9f}\n" for _,p,n in sorted(manifest)),encoding='ascii')
    text=[';FFMETADATA1','title=Orbit 17 • Hướng dẫn tháo lắp robot tự cân bằng']
    chapters=[]
    for t in all_cues:
        title=t['phase']+' · '+t['title']+'   /   '+t['note']
        text.extend(['[CHAPTER]',f'TIMEBASE=1/{fps}',f"START={t['start']}",f"END={t['end']}",'title='+title])
        chapters.append({**{k:v for k,v in t.items() if k not in ('ids','accent')},'seconds':t['start']/fps})
    meta=batches/'video.ffmeta'
    meta.write_text('\n'.join(text)+'\n',encoding='utf8')
    (folder/(out.stem+'_chapters.json')).write_text(json.dumps(chapters,indent=1,ensure_ascii=False),encoding='utf8')
    tmp=out.with_suffix('.part.mp4')
    subprocess.run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',str(listing),'-f','ffmetadata','-i',str(meta),
        '-map','0:v','-map_metadata','1','-map_chapters','1','-c','copy','-video_track_timescale',str(fps),'-movflags','+faststart',str(tmp)],check=True)
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_chapters','-show_streams','-select_streams','v:0','-of','json',str(tmp)]))
    v=probe['streams'][0]
    assert (v['width'],v['height'],v['codec_name'],v['pix_fmt'],v['avg_frame_rate'],int(v['nb_frames']))==(w,h,'h264','yuv420p',f'{fps}/1',total),v
    assert len(probe['chapters'])==len(chapters)
    os.replace(tmp,out)
    print('Done',out,round(total/fps,3),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=('preview','final'))
    parser.add_argument('--output',type=Path,default=ROOT)
    parser.add_argument('--font',type=Path,default=Path('C:/Windows/Fonts/segoeuib.ttf'))
    opt=parser.parse_args()
    incremental(opt.mode,opt.output,opt.font.resolve())
