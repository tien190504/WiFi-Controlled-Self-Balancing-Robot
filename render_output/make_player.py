"""Build the offline bilingual-axis Vietnamese chapter navigator from the same timeline."""
from choreography import *
from encode_video import cues
data={}
for mode,fps in (('final',30),('preview',24)):
    schedule=list(timeline(fps))
    data[mode]=[{**{k:v for k,v in t.items() if k not in ('ids','accent')},'from':t['start']/fps,'until':t['end']/fps} for t in cues(schedule,fps)]
page="""<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Orbit 17 · Hướng dẫn tháo lắp</title>
<style>
*{box-sizing:border-box}body{background:#081623;color:#f1f6fa;font:16px/1.45 "Segoe UI",Arial,sans-serif;margin:0;--a:#ff9c63;color-scheme:dark}
main{max-width:1780px;margin:auto;padding:22px 3vw}header,.bar,nav,.actions,.spread{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
header,.spread{justify-content:space-between}header{margin-bottom:20px}h1{font-size:clamp(20px,2.2vw,34px);margin:0;letter-spacing:-.5px}h1 b{color:var(--a);padding-right:18px}
section{display:grid;grid-template-columns:minmax(0,1fr) minmax(308px,25%);gap:24px}article{min-width:0}
video{width:100%;display:block;background:#142b3b;aspect-ratio:16/9;border-radius:10px}button,select,input{font:inherit;color:inherit;border:1px solid #305064;background:#122839;padding:9px 14px;border-radius:8px;cursor:pointer}
button:hover,select:hover,button:focus-visible{border-color:var(--a)}button[aria-pressed=true]{background:var(--a);color:#102332;font-weight:700}
.bar{margin:16px 0}.note,small,time{color:#adc2d0}.note{margin:4px 0 10px}time{font:14px Consolas,monospace;font-variant-numeric:tabular-nums}
h2{font-size:23px;margin:0}aside{background:#0f2232;border:1px solid #1e3546;padding:14px;border-radius:12px}
nav button{flex:1}input{width:100%;margin:12px 0;cursor:text}#list{height:clamp(370px,64vh,900px);overflow:auto;scrollbar-width:thin}
#list button{width:100%;text-align:left;border:1px solid transparent;background:none;border-radius:6px;display:flex;gap:13px;align-items:baseline;padding:11px}
#list button:hover{background:#1a3345}#list button.active{background:#213c50;border-color:var(--a)}
#list button.active time{color:var(--a)}#list small{font-size:11px;display:block;margin-top:3px}
strong{color:var(--a)}aside label{font-weight:600}.thin{font-size:14px;color:#a3b9c7}footer{border-top:1px solid #243c4e;margin-top:22px;padding-top:15px}
@media(max-width:960px){section{display:block}main{padding:14px}aside{margin-top:15px}body{font-size:14px}button,select{padding:8px 10px}#list{height:380px}h1 b{display:block}h2{font-size:20px}}
</style></head><body>
<main>
<header><h1><b>ORBIT 17</b>Hướng dẫn tháo lắp</h1><select id="quality" aria-label="Chất lượng"><option value="final">1080p · 30 FPS</option><option value="preview">720p · 24 FPS</option></select></header>
<section><article>
<video controls preload="metadata" playsinline id="film" src="Orbit17_final.mp4"></video>
<div class="bar"><button id="prev">← Trước</button><button id="next">Sau →</button><button id="repeat" aria-pressed="false">Lặp cảnh</button>
<select id="speed" aria-label="Tốc độ"><option value=".25">0,25×</option><option value=".5">0,5×</option><option value=".75">0,75×</option><option value="1" selected>1×</option><option value="1.5">1,5×</option></select>
<button id="swap">Xem cách lắp</button></div>
<div class="spread"><strong id="step"></strong><time id="range"></time></div>
<h2 id="title"></h2><p class="note" id="detail"></p>
<p class="thin">Chọn một cảnh trong mục lục. Dùng “Lặp cảnh” để xem kỹ thao tác. Nút chuyển tháo/lắp mở đúng linh kiện ở chiều ngược lại.</p>
</article>
<aside><nav><button id="take" aria-pressed="true">Tháo</button><button id="put" aria-pressed="false">Lắp</button></nav>
<input id="search" aria-label="Tìm linh kiện" placeholder="Tìm bo mạch, vòng đệm, giắc…">
<div id="list"></div></aside></section>
<footer class="thin">Mặt trước theo +Y, hướng lên theo +Z. Vỏ mờ cho phép nhìn vào bên trong. Chuyển động của dây, dây rút và ren vít mang tính minh họa. Hãy ngắt nguồn và đỡ các cụm trước khi thao tác.</footer>
</main><script>
const tables=__DATA__;
const el=id=>document.getElementById(id),v=el('film'),box=el('list'),q=el('search');
let entries=tables.final, idx=0, phase=false, repeat=false;
function timeFmt(s){s=Math.floor(s+0.0001);return String(Math.floor(s/60)).padStart(2,'0')+':'+String(s%60).padStart(2,'0')}
function plain(t){return t.toLowerCase().normalize('NFD').replace(/[\\u0300-\\u036f]/g,'').replaceAll('đ','d')}
function render(){
  el('put').setAttribute('aria-pressed',String(phase));el('take').setAttribute('aria-pressed',String(!phase));
  box.replaceChildren();
  const match=plain(q.value.trim());
  entries.forEach((s,i)=>{
    if(s.reverse!=phase||!plain(s.title+' '+s.note+' '+s.heading).includes(match))return;
    const b=document.createElement('button'); b.id='ch'+i;b.className=idx===i?'active':'';
    const t=document.createElement('time');t.textContent=timeFmt(s.from);
    const name=document.createElement('span');name.textContent=s.title;
    const sub=document.createElement('small');sub.textContent=s.note;name.append(sub);
    b.append(t,name);b.onclick=()=>jump(i);box.append(b)
  });
  if(!box.children.length)box.textContent='Không tìm thấy linh kiện.';
}
function show(i){
  const old=el('ch'+idx);if(old)old.classList.remove('active');
  idx=i;const s=entries[i];
  if(phase!==s.reverse){phase=s.reverse;render()}
  document.body.style.setProperty('--a',s.reverse?'#56dccd':'#ff9c63');
  el('title').textContent=s.title;el('detail').textContent=s.note;el('step').textContent=s.heading+'   /   '+s.counter+'   ·   '+s.axis;
  el('range').textContent=timeFmt(s.from)+' – '+timeFmt(s.until);
  el('swap').textContent=s.reverse?'Xem cách tháo':'Xem cách lắp';
  const btn=el('ch'+i);if(btn){
    btn.classList.add('active');
    const b=btn.getBoundingClientRect(),bounds=box.getBoundingClientRect();
    if(b.top<bounds.top||b.bottom>bounds.bottom)box.scrollTop+=b.top-bounds.top-64;
  }
}
function jump(i,play=true){i=Math.min(entries.length-1,Math.max(i,0));show(i);v.currentTime=entries[i].from+.001;if(play)v.play().catch(()=>{});}
function tick(){
  if(!v.seeking){
    if(repeat && !v.paused && v.currentTime>=entries[idx].until-.008)v.currentTime=entries[idx].from+.001;
    else if(!repeat||v.paused){
      let i=entries.findIndex(s=>v.currentTime<s.until);
      if(i<0)i=entries.length-1;
      if(i!==idx)show(i)
    }
  }
  requestAnimationFrame(tick);
}
el('take').onclick=()=>{phase=false;render()};el('put').onclick=()=>{phase=true;render()};
el('next').onclick=()=>jump(idx+1);el('prev').onclick=()=>jump(idx-1);
el('swap').onclick=()=>{q.value='';render();jump(entries.length-1-idx)};
el('repeat').onclick=()=>{repeat=!repeat;el('repeat').setAttribute('aria-pressed',String(repeat));if(repeat)jump(idx)};
el('speed').onchange=()=>{v.playbackRate=+el('speed').value};q.oninput=render;
el('quality').onchange=()=>{
 const paused=v.paused;entries=tables[el('quality').value];const i=idx;
 v.onloadedmetadata=()=>{v.playbackRate=+el('speed').value;render();jump(i,!paused)};
 v.src='Orbit17_'+el('quality').value+'.mp4';
};
render();show(0);tick();
</script></body></html>"""
(ROOT/'Xem_thao_lap.html').write_text(page.replace('__DATA__',json.dumps(data,ensure_ascii=False)),encoding='utf8')
