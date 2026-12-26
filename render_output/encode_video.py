"""Deterministic, lossless reuse of camera poses in reverse. FFmpeg draws UTF-8 titles
after reversing. All cut points are computed in frames and embedded as MP4 chapters.
"""
from pathlib import Path
import os,shutil,subprocess,json,math
from choreography import A,INDEX,label
def cues(plan,fps):
    at=0
    for reverse in (False,True):
        for s in (reversed(plan) if reverse else plan):
            k=s['key']
            dis,assembly,note=label(k)
            if isinstance(note,tuple):note=note[int(reverse)]
            title=assembly if reverse else dis
            accent='56DCCD' if reverse else 'FF9452'
            phase='LẮP' if reverse else 'THÁO'
            if k in INDEX:
                a=INDEX[k]
                step=6-a['step'] if reverse else a['step']
                num=list(INDEX).index(k)+1
                if reverse:num=len(A)+1-num
                counter=f'{num:02d}  /  {len(A)}'
                heading=f'{phase}   ·   BƯỚC {step}'
                axis=a.get('axis_scene')
                if axis and reverse:axis=('-' if axis[0]=='+' else '+')+axis[-1]
                if axis:axis='TRỤC  '+axis
                elif k=='ties':axis='DÂY RÚT'
                else:axis='DÂY MỀM'
                if k=='stow_plug':axis='DÂY NGUỒN'
            else:
                step=None
                heading='ORBIT   /   17'
                counter='Ø 80 mm'
                axis='ROBOT'
                if k=='hero':
                    note='KIỂM TRA LẮP RÁP TRƯỚC KHI CẤP ĐIỆN' if reverse else 'TẮT NGUỒN VÀ NGẮT PIN TRƯỚC KHI THAO TÁC'
                else:note='ĐẶT KHUNG TRÊN GIÁ ĐỠ' if reverse else 'ĐÃ TÁCH CÁC CỤM LINH KIỆN'
            ids=list(range(s['first'],s['last']+1))
            if reverse:ids.reverse()
            hold=.88 if k in ('hero','end') else (.70 if k in ('release_plug','stow_plug','ties','lift_78','lid_harness','cross_deck') else .51)
            ids=[ids[0]]*round(fps*hold*.59)+ids+[ids[-1]]*round(fps*hold*.76)
            yield dict(key=k,reverse=reverse,phase=phase,step=step,title=title,note=note,
                       accent=accent,heading=heading,counter=counter,axis=axis,
                       start=at,end=at+len(ids),ids=ids)
            at+=len(ids)

def make_graph(takes,font,w,h):
    def px(n):return round(n*w/1920)
    ffpath=font.as_posix().replace(':',r'\:')
    base=['scale=in_range=full:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709','format=yuv420p']
    # Narrow, opaque title band in the reserved safe zone. It leaves moving parts clear.
    base.append(f'drawbox=x=0:y=0:w=iw:h={px(121)}:color=0x102332:t=fill')
    for x in (295,1596):
        base.append(f'drawbox=x={px(x)}:y={px(23)}:w=2:h={px(75)}:color=0x3E5362:t=fill')
    for cue in takes:
        enable=f"enable='between(n,{cue['start']},{cue['end']-1})'"
        def write(text,x,y,sz,col='F6FAFF'):
            if any(c in text for c in "':%;,\\\n"):raise ValueError(text)
            base.append(f"drawtext=fontfile='{ffpath}':text='{text}':expansion=none:fontcolor=0x{col}:fontsize={px(sz)}:x={px(x)}:y={px(y)}-text_h/2:{enable}")
        c=cue['accent']
        write(cue['heading'],30,62,27,c)
        write(cue['title'],338,42,46)
        write(cue['note'],340,92,23,'BDD2DC')
        write(cue['counter'],1640,42,36)
        write(cue['axis'],1642,91,24,c)
        base.append(f"drawbox=x=0:y={px(117)}:w={max(2,round(w*cue['end']/takes[-1]['end']))}:h={px(4)}:color=0x{c}:t=fill:{enable}")
    return ',\n'.join(base)

def export(out,cache,plan,w,h,fps,mode,font,selection=None):
    if not font.is_file():raise FileNotFoundError(font)
    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):raise RuntimeError('ffmpeg and ffprobe are required on PATH')
    def img(i):return cache/f'{i:04d}.jpg'
    takes=list(cues(plan,fps))
    if selection:
        takes=[v for v in takes if v['key'] in selection]
        t=0
        for take in takes:
            take['start']=t
            t+=len(take['ids'])
            take['end']=t
    for i in {i for v in takes for i in v['ids']}:
        if not img(i).exists() or img(i).stat().st_size<1000:raise RuntimeError(f'Missing frame {i} in {cache}')
        with img(i).open('rb') as f:
            f.seek(-2,2)
            if f.read()!=b'\xff\xd9':raise ValueError(f'Truncated JPEG {i}')
    name='Orbit17_'+mode
    total=takes[-1]['end']
    meta=out/(name+'.ffmeta')
    graph=out/(name+'.filters')
    temp=out/(name+'.part.mp4')
    result=out/(name+'.mp4')
    data=[';FFMETADATA1','title=Orbit 17 • Hướng dẫn tháo lắp robot tự cân bằng']
    table=[]
    for t in takes:
        title=t['phase']+' · '+t['title']+'   /   '+t['note']
        data.extend(['[CHAPTER]',f'TIMEBASE=1/{fps}',f"START={t['start']}",f"END={t['end']}",'title='+title])
        table.append({**{k:v for k,v in t.items() if k not in ('ids','accent')},'seconds':t['start']/fps})
    (out/(name+'_chapters.json')).write_text(json.dumps(table,indent=1,ensure_ascii=False),encoding='utf8')
    meta.write_text('\n'.join(data)+'\n',encoding='utf8')
    graph.write_text(make_graph(takes,font,w,h),encoding='utf8')
    cmd=['ffmpeg','-v','error','-nostdin','-y','-f','image2pipe','-framerate',str(fps),'-c:v','mjpeg','-i','pipe:0',
        '-f','ffmetadata','-i',str(meta),'-map','0:v','-map_metadata','1','-map_chapters','1',
        '-/filter:v',str(graph),'-c:v','libx264','-pix_fmt','yuv420p','-preset','fast','-crf','16' if w==1920 else '18',
        '-threads','6','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-movflags','+faststart',str(temp)]
    print('Encoding',total,'frames',result,flush=True)
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        last=None
        for t in takes:
            for i in t['ids']:
                if i!=last:
                    buf=img(i).read_bytes()
                    last=i
                proc.stdin.write(buf)
        proc.stdin.close()
        if proc.wait():raise RuntimeError('FFmpeg failed')
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_chapters','-show_streams','-select_streams','v:0','-of','json',str(temp)]))
    v=probe['streams'][0]
    assert (v['width'],v['height'],v['codec_name'],v['pix_fmt'],v['avg_frame_rate'],int(v['nb_frames']))==(w,h,'h264','yuv420p',f'{fps}/1',total),v
    assert len(probe['chapters'])==len(takes)
    os.replace(temp,result)
    print(result,round(total/fps,3),'s,',len(takes),'chapters',flush=True)
