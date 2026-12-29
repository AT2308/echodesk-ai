
const R=window.SpeechRecognition||window.webkitSpeechRecognition,
synth=window.speechSynthesis,field=$('words'),log=$('log'),state=$('state');
let id,active=false,closed=false,busy=false,generation=0,rec=null,timer,utterance,last;
const greeting="Hello! Welcome to EchoDesk. I’m Echo, your virtual IT assistant. How can I help you today?";
function controls(){
 $('start').hidden=active||closed;$('again').hidden=!closed;$('pause').hidden=!active;$('end').hidden=closed||(!active&&$('startText').textContent!=='Resume');
 $('reset').hidden=active||closed||log.children.length<2;$('wave').classList.toggle('on',active);
 $('suggest').hidden=closed||active||busy||log.children.length>1;
 document.querySelector('form').hidden=closed;
 $('interrupt').hidden=!active||!utterance||closed||busy;
 $('pause').disabled=!active;
 $('start').disabled=active||busy||closed||!R||!synth;
 $('reset').disabled=busy;$('end').disabled=busy||closed;
 field.disabled=$('send').disabled=active||busy||closed;
}
function bubble(text,meta,mine=false){
 const a=document.createElement('article'),m=document.createElement('small');
 a.textContent=text;m.textContent=meta;a.append(m);if(mine)a.className='mine';
 log.append(a);log.scrollTop=log.scrollHeight
}
function halt(msg){
 active=false;generation++;clearTimeout(timer);const old=rec;rec=null;
 if(old)try{old.abort()}catch{}
 if(synth)synth.cancel();utterance=null;state.textContent=msg;controls()
}
let away=false
function reset(){
 away=false;
 $('saved').hidden=true;closed=false;id=crypto.randomUUID();last=greeting;field.value='';log.replaceChildren();
 bubble(last,'Echo');$('startText').textContent='Start voice call';
 halt(R&&synth?'Wait for “Listening” before each answer.':'Speech unavailable here. Type your replies or try Chrome.')
}
function voices(){
 const list=$('voice'),selected=list.value;list.length=1;
 for(const v of synth.getVoices().filter(v=>v.lang.toLowerCase().startsWith('en')))list.add(new Option(v.name+' · '+v.lang,v.voiceURI));
 list.value=selected;if(list.selectedIndex<0)list.selectedIndex=0
}
if(synth){voices();synth.addEventListener('voiceschanged',voices)}
function speak(text){
 const g=generation;state.textContent='Echo is speaking…';
 const spoken=text.replace(/INC-(\d+)/g,(_,n)=>'incident number '+n.split('').map(d=>['zero','one','two','three','four','five','six','seven','eight','nine'][d]).join(' '));
 try{
 const u=new SpeechSynthesisUtterance(spoken);utterance=u;controls();
 const v=synth.getVoices().find(x=>x.voiceURI===$('voice').value);
 if(v)u.voice=v;u.lang=v?.lang||'en-IN';u.rate=Number($('rate').value);
 u.onend=()=>{if(g!==generation||u!==utterance)return;utterance=null;clearTimeout(timer);controls();
 if(closed){halt('Call complete.');return}
 timer=setTimeout(()=>{if(active&&g===generation)listen()},250)};
 u.onerror=()=>{if(g===generation&&u===utterance)halt('Speech paused. Try another voice or use text.')};
 timer=setTimeout(()=>{if(g===generation)halt('Audio timed out. Resume or type your reply.')},40000);
 synth.speak(u)
 }catch{halt('Could not play audio. Use text.')}
}
function listen(){
 if(!active||closed||busy||rec)return;
 try{
 const r=new R();rec=r;let answer='';
 r.lang='en-IN';r.interimResults=false;r.continuous=false;
 state.textContent='Starting microphone…';
 r.onstart=()=>{if(rec===r)state.textContent='Listening…'};
 r.onresult=e=>{if(rec!==r)return;
 for(let i=e.resultIndex||0;i<e.results.length;i++)if(e.results[i].isFinal!==false)answer+=e.results[i][0].transcript+' ';
 if(answer.trim())try{r.stop()}catch{}};
 r.onerror=e=>{if(rec===r)halt('Microphone paused ('+e.error+'). Resume or type a reply.')};
 r.onend=()=>{if(rec!==r)return;rec=null;clearTimeout(timer);
 if(!answer.trim()){halt('No speech detected. Resume when ready.');return}
 if(/^(pause|pause call)[.!?]?$/i.test(answer.trim())){halt('Paused.');return}
 submit(answer.trim())};
 timer=setTimeout(()=>{if(rec===r)halt('Microphone timed out. Resume or use text.')},25000);r.start()
 }catch{halt('Could not restart speech recognition. Resume or type a reply.')}
}
async function submit(message){
 if(!message||busy||closed)return;
 if(message.length>350){halt('That answer was too long. Please shorten it.');return}
 busy=true;controls();state.textContent='Thinking…';const g=generation;
 const indicator=setTimeout(()=>{if(busy&&generation===g)state.textContent='Checking the details…'},1000);
 bubble(message,'Caller',true);field.value='';
 try{
 const res=await fetch('/turn',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({session:id,message})});
 if(!res.ok)throw Error();const data=await res.json();
 last=data.reply;closed=data.closed;bubble(last,'Echo · '+data.ms+' ms server time');
 if(last.includes('INC-')){
 const match=last.match(/INC-\d+/);
 if(match){
 $('saved').textContent=(last.includes('linked')?'Linked to ':'Report saved · ')+match[0];$('saved').hidden=false
 }
 }if(active&&g===generation){if(closed)active=false;speak(last);}
 else state.textContent=closed?'Call complete.':'Ready to resume or type.'
 }catch{halt('Response unavailable. Check your connection and retry.');field.value=message}
 finally{clearTimeout(indicator);busy=false;controls();returnToCall();if(!active&&!closed)field.focus()}
}
$('start').onclick=()=>{active=true;$('startText').textContent='Resume';controls();speak(last)};
$('interrupt').onclick=()=>{
 if(!active||closed||busy||!utterance)return;
 generation++;clearTimeout(timer);utterance=null;synth.cancel();controls();listen()
};
$('pause').onclick=()=>halt('Paused. Resume to hear the last question again.');
$('reset').onclick=reset;
$('end').onclick=()=>{halt('Ending call…');closed=true;last='Thank you for contacting EchoDesk. Have a great day. Goodbye!';bubble(last,'Echo');controls();speak(last)};
document.querySelector('form').onsubmit=e=>{e.preventDefault();if(!active)submit(field.value.trim())};
function returnToCall(){
 if(!away||document.hidden||busy)return
 away=false
 if(closed||active)return
 if($('autoResume').checked)$('start').click()
 else state.textContent='Microphone paused. Choose Resume to continue.'
}
document.addEventListener('visibilitychange',()=>{
 if(document.hidden&&active){away=true;halt('Microphone paused while away.')}
 if(!document.hidden)returnToCall()
});
window.addEventListener('pagehide',()=>{away=false;halt('Paused.')});reset()
$('again').onclick=reset
document.querySelectorAll('[data-msg]').forEach(b=>b.onclick=()=>submit(b.dataset.msg))
$('tune').onclick=()=>{$('settings').showModal()}
$('done').onclick=document.querySelector('.cross').onclick=()=>$('settings').close()
$('rate').oninput=()=>$('speed').value=Number($('rate').value).toFixed(2)+'×'
const canvas=$('orb'),ctx=canvas.getContext('2d'),reduce=matchMedia('(prefers-reduced-motion: reduce)')
let anim
function paint(t=0){
 const w=canvas.clientWidth,h=canvas.clientHeight;if(!w||!h)return
 const d=Math.min(devicePixelRatio,2),r=Math.min(w*.34,h*.395,143)
 canvas.width=w*d;canvas.height=h*d;ctx.scale(d,d);ctx.translate(w/2,h/2)
 const moving=active&&!reduce.matches,time=moving?t*.001:0
 const glow=ctx.createRadialGradient(0,0,r*.25,0,0,r*1.38)
 glow.addColorStop(0,'#7152ef8a');glow.addColorStop(.6,'#806dff36');glow.addColorStop(1,'#6458f000')
 ctx.fillStyle=glow;ctx.fillRect(-w/2,-h/2,w,h)
 for(let k=0;k<3;k++){
  const grad=ctx.createLinearGradient(-r,-r,r,r)
  const colors=[['#504ed9','#7352f6','#576eea'],['#845aff','#2245c8','#388ffa'],['#38edeb','#51d5ff','#af98ff']][k]
  colors.forEach((c,i)=>grad.addColorStop(i/2,c))
  for(let j=0;j<44;j++){
   const f=j/44;ctx.beginPath()
   for(let a=0;a<=240;a++){
    let u=a*Math.PI/120,rad=r*(.89-.31*f+.11*Math.sin(3*u+f*4+k*2+time*1.8)+.06*Math.cos(u*2+k+time))
    ctx.lineTo(rad*Math.cos(u),rad*Math.sin(u)+r*.13*Math.sin(u*2+k*1.9+f*4+time))
   }
   ctx.closePath();ctx.strokeStyle=grad;ctx.lineWidth=1.25;ctx.globalAlpha=.53;ctx.stroke()
   if(!j){ctx.globalAlpha=k===0?1:.32;ctx.fillStyle=grad;ctx.fill()}
  }
 }
 ctx.globalAlpha=1;ctx.strokeStyle='#fff';ctx.lineWidth=Math.max(2,r*.045);ctx.lineCap='round'
 for(let j=-3;j<=3;j++){
 const x=j*r*.094,y=r*[.05,.135,.22,.11,.17,.1,.04][j+3]*(moving?1+.35*Math.sin(6*time+j):1)
 ctx.beginPath();ctx.moveTo(x,-y);ctx.lineTo(x,y);ctx.stroke()
 }
 if(moving)anim=requestAnimationFrame(paint)
}
function update(){
 $('phase').textContent=closed?'Session complete':busy?'Thinking…':rec?state.textContent:active?'Echo is speaking':$('startText').textContent==='Resume'?'Call paused':'Talk to Echo'
 cancelAnimationFrame(anim);paint()
}
new MutationObserver(update).observe(state,{childList:true})
new ResizeObserver(update).observe(canvas);update()
