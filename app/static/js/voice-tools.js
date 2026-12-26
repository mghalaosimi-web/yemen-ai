(()=>{'use strict';
const $=id=>document.getElementById(id);
const message=$('message');
const recordButton=$('voiceRecordButton');
if(!message||!recordButton)return;
const SpeechRecognition=window.SpeechRecognition||window.webkitSpeechRecognition;
let recognition=null,recorder=null,stream=null,chunks=[],recording=false,finalTranscript='',audioUrl=null,stopResolvers=[];
const setStatus=(value,error=false)=>{const el=$('voiceStatus');if(!el)return;el.textContent=value;el.dataset.state=error?'error':'info';el.hidden=!value};
const appendTranscript=value=>{const clean=String(value||'').trim();if(!clean)return;const current=message.value.trim();message.value=(current?current+'\n':'')+clean;message.dispatchEvent(new Event('input',{bubbles:true}));};
const language=()=>{const selected=$('responseLanguage')?.value;return selected==='en'?'en-US':selected==='ar'?'ar-YE':document.documentElement.lang==='en'?'en-US':'ar-YE'};
const stopTracks=()=>{if(stream){stream.getTracks().forEach(track=>track.stop());stream=null}};
const setRecordingUI=active=>{recording=active;recordButton.classList.toggle('is-recording',active);recordButton.setAttribute('aria-pressed',String(active));recordButton.setAttribute('aria-label',active?'إيقاف التسجيل الصوتي':'بدء التسجيل الصوتي');recordButton.title=active?'إيقاف التسجيل':'تسجيل صوتي';recordButton.innerHTML=active?'<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>':'<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3M8 22h8"/></svg>'};
const showAudio=blob=>{if(audioUrl)URL.revokeObjectURL(audioUrl);audioUrl=URL.createObjectURL(blob);const player=$('voiceAudioPreview');if(player){player.src=audioUrl;player.load()}if($('voiceAudioPanel'))$('voiceAudioPanel').hidden=false};
const startRecognition=()=>{
 if(!SpeechRecognition){setStatus('التفريغ المباشر غير مدعوم في هذا المتصفح. جرّب Chrome أو اكتب رسالتك.',true);return}
 try{
  recognition=new SpeechRecognition();recognition.lang=language();recognition.continuous=true;recognition.interimResults=true;
  recognition.onresult=event=>{let interim='';for(let i=event.resultIndex;i<event.results.length;i++){const part=event.results[i][0]?.transcript||'';if(event.results[i].isFinal)finalTranscript+=part+' ';else interim+=part}const preview=$('voiceTranscriptPreview');if(preview)preview.textContent=(finalTranscript+interim).trim()};
  recognition.onerror=event=>{if(event.error!=='aborted'&&event.error!=='no-speech')setStatus('تعذر التفريغ الصوتي: '+event.error,true)};
  recognition.onend=()=>{if(recording&&recognition){try{recognition.start()}catch{}}};
  recognition.start();
 }catch(error){setStatus('تعذر بدء تحويل الكلام إلى نص في هذا المتصفح.',true)}
};
const stopRecognition=()=>new Promise(resolve=>{
 const current=recognition;if(!current){resolve();return}
 recognition=null;let settled=false;const done=()=>{if(settled)return;settled=true;resolve()};
 current.onend=done;
 try{current.stop()}catch{done()}
 window.setTimeout(done,1400);
});
const resolveStopWaiters=()=>{const pending=stopResolvers.splice(0);pending.forEach(resolve=>resolve(finalTranscript.trim()))};
const finalizeRecording=async()=>{
 await stopRecognition();
 const mime=recorder?.mimeType||'audio/webm';const blob=new Blob(chunks,{type:mime});
 if(blob.size)showAudio(blob);
 stopTracks();setRecordingUI(false);
 const transcript=finalTranscript.trim();
 if(transcript){appendTranscript(transcript);setStatus('اكتمل التفريغ. اضغط إرسال لإرسال النص.')}
 else setStatus(SpeechRecognition?'لم يُلتقط كلام واضح. حاول الاقتراب من الميكروفون والتحدث بوضوح.':'التسجيل محفوظ، لكن التفريغ غير مدعوم في هذا المتصفح.',true);
 resolveStopWaiters();
};
const startRecording=async()=>{
 try{
  if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder)throw Error('تسجيل الصوت غير مدعوم في هذا المتصفح.');
  if(!window.isSecureContext)throw Error('يلزم فتح الموقع عبر HTTPS للسماح باستخدام الميكروفون.');
  stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true}});
  chunks=[];finalTranscript='';if($('voiceTranscriptPreview'))$('voiceTranscriptPreview').textContent='';
  recorder=new MediaRecorder(stream);recorder.ondataavailable=event=>{if(event.data?.size)chunks.push(event.data)};
  recorder.onstop=()=>{void finalizeRecording()};
  recorder.start(250);setRecordingUI(true);startRecognition();
  setStatus(SpeechRecognition?'جارٍ التسجيل وتحويل كلامك إلى نص. اضغط إرسال عند الانتهاء.':'جارٍ تسجيل الصوت. التفريغ غير مدعوم في هذا المتصفح.',!SpeechRecognition);
 }catch(error){stopTracks();setRecordingUI(false);setStatus(error.message||'تعذر الوصول إلى الميكروفون. تحقق من إذن المتصفح.',true)}
};
const stopRecording=()=>{
 if(recorder&&recorder.state!=='inactive'){setRecordingUI(false);try{recorder.stop()}catch{stopTracks();void stopRecognition()}}
 else{setRecordingUI(false);stopTracks();void stopRecognition()}
};
const stopAndGetTranscript=()=>{
 if(recording&&recorder&&recorder.state!=='inactive')return new Promise(resolve=>{stopResolvers.push(resolve);setRecordingUI(false);try{recorder.stop()}catch{stopTracks();void stopRecognition().then(()=>resolve(finalTranscript.trim()))}});
 return Promise.resolve(finalTranscript.trim());
};
const clearAfterSend=()=>{
 if(audioUrl){URL.revokeObjectURL(audioUrl);audioUrl=null}
 const player=$('voiceAudioPreview');if(player){player.pause();player.removeAttribute('src');player.load()}
 if($('voiceAudioPanel'))$('voiceAudioPanel').hidden=true;
 if($('voiceTranscriptPreview'))$('voiceTranscriptPreview').textContent='';
 if($('voiceFileInput'))$('voiceFileInput').value='';
 if($('voiceAudioName'))$('voiceAudioName').textContent='تسجيل صوتي';
 chunks=[];finalTranscript='';setStatus('');
};
const hasPendingAudio=()=>Boolean(finalTranscript.trim()||$('voiceAudioPanel')&&!$('voiceAudioPanel').hidden);
window.YemenAIVoice={isRecording:()=>recording,stopAndGetTranscript,clearAfterSend,hasPendingAudio};
recordButton.addEventListener('click',()=>recording?stopRecording():startRecording());
$('voiceFileInput')?.addEventListener('change',event=>{const file=event.target.files?.[0];if(!file)return;if(!file.type.startsWith('audio/')){setStatus('اختر ملفاً صوتياً صالحاً.',true);event.target.value='';return}showAudio(file);if($('voiceAudioName'))$('voiceAudioName').textContent=file.name;setStatus('تم اختيار الملف للمعاينة المحلية. لا يُرسل الملف الصوتي تلقائياً.');});
$('voiceClearAudio')?.addEventListener('click',()=>{clearAfterSend()});
$('voiceInsertTranscript')?.addEventListener('click',()=>{const transcript=$('voiceTranscriptPreview')?.textContent.trim();if(transcript){appendTranscript(transcript);setStatus('أُضيف النص المفرغ إلى مربع الرسالة.')}});
recordButton.addEventListener('keydown',event=>{if(event.key==='Escape'&&recording)stopRecording()});
const stopSpeaking=()=>{if('speechSynthesis'in window)window.speechSynthesis.cancel();document.querySelectorAll('.voice-speak-button').forEach(button=>{button.textContent='استمع للرد';button.setAttribute('aria-pressed','false')})};
const speakArticle=(article,button)=>{if(!('speechSynthesis'in window)||!window.SpeechSynthesisUtterance){setStatus('القراءة الصوتية غير مدعومة في هذا المتصفح.',true);return}stopSpeaking();const textContent=(article.querySelector('.message-content')?.textContent||'').trim();if(!textContent)return;const utterance=new SpeechSynthesisUtterance(textContent);utterance.lang=/[\u0600-\u06ff]/.test(textContent)?'ar-SA':'en-US';utterance.rate=1;utterance.onend=()=>{if(button){button.textContent='استمع للرد';button.setAttribute('aria-pressed','false')}};utterance.onerror=()=>{if(button){button.textContent='استمع للرد';button.setAttribute('aria-pressed','false')}};if(button){button.textContent='إيقاف القراءة';button.setAttribute('aria-pressed','true')}window.speechSynthesis.speak(utterance)};
const attachSpeakButtons=root=>{root.querySelectorAll('.message.assistant:not(.voice-ready)').forEach(article=>{if(article.id==='pending'||!article.querySelector('.message-content'))return;article.classList.add('voice-ready');const button=document.createElement('button');button.type='button';button.className='voice-speak-button';button.textContent='استمع للرد';button.addEventListener('click',()=>{if(button.getAttribute('aria-pressed')==='true'){stopSpeaking();return}speakArticle(article,button)});article.append(button);if($('voiceAutoSpeak')?.checked)speakArticle(article,button)})};
const messageRoot=$('messages');if(messageRoot){new MutationObserver(()=>attachSpeakButtons(messageRoot)).observe(messageRoot,{childList:true,subtree:true});attachSpeakButtons(messageRoot)}
document.addEventListener('visibilitychange',()=>{if(document.hidden&&recording)stopRecording()});
window.addEventListener('beforeunload',()=>{stopSpeaking();stopTracks();if(audioUrl)URL.revokeObjectURL(audioUrl)});
})();