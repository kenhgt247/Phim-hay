const $=id=>document.getElementById(id), scriptBox=$('script')
const values=['script','ratio','quality','voice','music','intro','subs','scene','pose','motion','shot','brand']
const prop=id=>$(id).type==='checkbox'?'checked':'value'
let catalog,actor=0,cast=[],example,timer,lastVideo='',waiting=false
const statusText=s=>$('status').textContent=s
function options(){
 return {...Object.fromEntries(values.map(id=>[id,$(id)[prop(id)]])),actor,cast,kenh:$('brand').value.trim(),hd:$('quality').value==='1080p'}
}
function refresh(){
 try{localStorage.setItem('ph4',JSON.stringify(options()))}catch{$('draft').textContent='Không lưu được bản nháp'}
 $('count').textContent=(scriptBox.value.match(/\S+/g)||[]).length+' từ'
 const n=$('scene').selectedIndex,i=$('pose').selectedIndex
 $('still').className=$('ratio').value==='9:16'?'v':''
 $('still').style.backgroundImage=n?'url(/scene/'+n+')':'url(/b7.png)'
 $('person').style.backgroundImage='url(/nv/'+actor+'.png)'
 $('person').style.backgroundPosition=(i%3*50)+'% '+(Math.floor(i/3)*50)+'%'
 $('tag').textContent=$('scene').value
}
function selectRole(i){
 actor=i
 for(const btn of $('cast').children)btn.setAttribute('aria-pressed',String(+btn.value===i))
 const name=catalog.actor[i]
 $('add').textContent='+ Lời của '+name
 $('voiceLabel').firstChild.nodeValue='Giọng cho '+name
 const vie=$('voice').value==='vieneu'
 $('speaker').replaceChildren()
 const names=vie?catalog.voices:catalog.piper
 names.forEach((n,j)=>$('speaker').add(new Option(n,j)))
 $('speaker').value=cast[i]
 $('walk').hidden=!catalog.walker[i]
 $('walk').textContent=name+' kéo vali'
 const avx=catalog.avx===false?' Máy này thiếu lệnh AVX: VieNeu có thể không chạy, hãy bấm Nghe thử trước khi dựng.':''
 $('hint').textContent=(vie?'Giọng riêng VieNeu. Lần đầu cần Internet để tải mô hình.':'Piper dùng một giọng chỉnh tốc độ và cao độ.'+(catalog.vie?'':' Muốn dùng giọng riêng, chạy CAI_GIONG_RIENG.cmd trên máy tính.'))+avx
 $('audio').pause();$('audio').hidden=true
 refresh()
}
function insert(text){
 const p=scriptBox.selectionStart,q=scriptBox.selectionEnd
 const pre=p&&scriptBox.value[p-1]!='\n'?'\n':''
 const post=q<scriptBox.value.length&&scriptBox.value[q]!='\n'?'\n':''
 scriptBox.setRangeText(pre+text+post,p,q,'end')
 const pos=p+pre.length+text.length
 scriptBox.focus();scriptBox.setSelectionRange(pos,pos);refresh()
}
function replaceScript(text){
 if(scriptBox.value&&!confirm('Thay kịch bản đang soạn?'))return
 scriptBox.value=text;refresh()
}
function post(path,data){
 return fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})
}
async function listen(){
 $('listen').disabled=true
 try{
  statusText('Đang tạo giọng mẫu…')
  const r=await post('/listen',{voice:$('voice').value,who:cast[actor]})
  if(!r.ok)throw Error((await r.json()).error)
  const a=$('audio')
  if(a.src)URL.revokeObjectURL(a.src)
  a.src=URL.createObjectURL(await r.blob());a.hidden=false
  statusText('Giọng mẫu đã sẵn sàng');a.play().catch(()=>{})
 }catch(e){statusText(e.message)}finally{$('listen').disabled=false}
}
async function poll(){
 clearTimeout(timer)
 try{
  const r=await fetch('/state');if(!r.ok)throw Error()
  const s=await r.json()
  $('go').disabled=s.active;$('bar').hidden=!s.active;$('bar').value=s.progress
  statusText(s.message)
  if(s.video&&lastVideo!==s.video){
   lastVideo=s.video
   $('movie').src=$('save').href=s.video;$('result').hidden=false
   if(waiting)$('result').scrollIntoView({behavior:'smooth',block:'center'})
  }
  if(s.active)timer=setTimeout(poll,1200)
  else waiting=false
 }catch{statusText('Mất kết nối. Kiểm tra máy dựng hoặc quét lại QR.');timer=setTimeout(poll,4000)}
}
async function render(accept=false){
 $('go').disabled=true
 try{
  const r=await post('/render',{...options(),accept})
  if(r.status===403)throw Error('Hãy quét lại QR')
  const data=await r.json()
  if(data.warning){
   if(confirm(data.warning.join('\n')+'\nDựng với các thay thế này?'))return render(true)
   $('go').disabled=false;return
  }
  if(data.error)throw Error(data.error)
  $('movie').pause();$('result').hidden=true;lastVideo='';waiting=true;poll()
 }catch(e){statusText(e.message);$('go').disabled=false}
}
async function init(){
 catalog=await (await fetch('/catalog')).json()
 example=await (await fetch('/sample')).text()
 for(const id of ['scene','pose','motion'])catalog[id].forEach(s=>$(id).add(new Option(s,s)))
 const saved=JSON.parse(localStorage.getItem('ph4')||'{}')
 scriptBox.value=example;$('scene').value='Ký túc xá';$('pose').value='điện thoại'
 for(const id of values){
  if(id in saved)$(id)[prop(id)]=saved[id]
  $(id).oninput=refresh
 }
 if(!catalog.vie){$('voice').value='piper';$('voice').options[1].disabled=true}
 cast=catalog.default_cast.map((d,i)=>Array.isArray(saved.cast)&&Number.isInteger(saved.cast[i])&&saved.cast[i]<catalog.voices.length?saved.cast[i]:d)
 const order=[catalog.teller,...catalog.actor.map((_,i)=>i).filter(i=>i!==catalog.teller)]
 for(const i of order){
  const btn=document.createElement('button'),pic=document.createElement('i')
  pic.style.backgroundImage='url(/nv/'+i+'.png)'
  btn.value=i;btn.append(pic,catalog.actor[i]);btn.onclick=()=>selectRole(i);$('cast').append(btn)
 }
 selectRole(Number.isInteger(saved.actor)&&saved.actor<catalog.actor.length?saved.actor:catalog.teller)
 $('speaker').onchange=()=>{cast[actor]=+$('speaker').value;selectRole(actor)}
 $('voice').onchange=()=>selectRole(actor)
 $('sample').onclick=()=>replaceScript(example);$('clear').onclick=()=>replaceScript('')
 $('add').onclick=()=>insert(catalog.actor[actor]+' ('+($('shot').value?$('shot').value+', ':'')+$('pose').value+', '+$('motion').value+'): ')
 $('walk').onclick=()=>insert(catalog.actor[actor]+' [kéo vali]\n')
 $('addScene').onclick=()=>insert('CẢNH: '+$('scene').value+'\n')
 $('go').onclick=()=>render();$('listen').onclick=listen
 $('pair').hidden=!catalog.desktop;$('more').hidden=!catalog.desktop
 if(!$('brand').value)$('brand').value=catalog.brand.replace(/\s+\/\s+/,' / ')
 $('pair').onclick=()=>{
  $('dialog').showModal()
  if(!catalog.phones.length){$('instructions').textContent='Đóng cửa sổ lệnh, kết nối Wi-Fi riêng rồi chạy DIEN_THOAI.cmd để bật ghép máy.';return}
  $('instructions').textContent='Dùng camera quét mã trong 2 phút. Mỗi mã chỉ dùng một lần. Chỉ dùng Wi-Fi tin cậy vì kết nối HTTP không mã hóa.'
  $('network').replaceChildren()
  catalog.phones.forEach(n=>$('network').add(new Option(n,n)))
  $('network').hidden=catalog.phones.length<2
  $('qr').hidden=$('renew').hidden=false
  $('network').onchange=$('renew').onclick=()=>{$('qr').src='/qr/'+$('network').value}
  $('renew').click()
 }
 $('close').onclick=()=>$('dialog').close()
 poll()
}
init().catch(e=>statusText('Hãy tải lại trang. '+e.message))
// Read export directives from a complete pasted script without narrating them.
scriptBox.addEventListener('paste',e=>{
 const raw=e.clipboardData?.getData('text/plain')
 if(!raw||!catalog)return
 const keep=[]
 for(const line of raw.split(/\r?\n/)){
  const m=line.match(/^\s*(KHUNG|CHẤT LƯỢNG|NHẠC|PHỤ ĐỀ)\s*:\s*(.+?)\s*$/i)
  if(!m){keep.push(line);continue}
  const id={'KHUNG':'ratio','CHẤT LƯỢNG':'quality','NHẠC':'music','PHỤ ĐỀ':'subs'}[m[1].toUpperCase()]
  const val=m[2].toLowerCase()
  if(id==='subs')$('subs').checked=val!=='tắt'
  else if(Array.from($(id).options).some(o=>o.value===val))$(id).value=val
  else keep.push(line)
 }
 e.preventDefault()
 scriptBox.setRangeText(keep.join('\n'),scriptBox.selectionStart,scriptBox.selectionEnd,'end')
 refresh()
})
