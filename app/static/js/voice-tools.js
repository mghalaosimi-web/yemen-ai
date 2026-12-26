(()=>{'use strict';
const $=id=>document.getElementById(id);
const message=$('message'),recordButton=$('voiceRecordButton');
if(!message||!recordButton)return;
const SpeechRecognition=window.SpeechRecognition||window.webkitSpeechRecognition;
let recognition=null,recorder=null,stream=null,chunks=[],recording=false,starting=false,finalTranscript='',audioUrl=null,finalizationPromise=null,finalizeResolve=null,recognitionError='';
const setStatus=(value,error=false)=>{const el=$('voiceStatus');if(!el)return;el.textContent=value;el.dataset.state=error?'error':'info';el.hidden=!value};
const appendTranscript=value=>{const clean=String(value||'').trim();if(!clean)return;const current=message.value.trim();if(!current.endsWith(clean)){message.value=(current?current+'\n':'')+clean;message.dispatchEvent(new Event('input',{bubbles:true}))}};
const language=()=>{const selected=$('responseLanguage')?.value;return selected==='en'?'en-US':selected==='ar'?'ar-YE':document.documentElement.lang==='en'?'en-US':'ar-YE'};
const stopTracks=()=>{if(stream){stream.getTracks().forEach(track=>track.stop());stream=null}};
const setRecordingUI=active=>{recording=active;recordButton.classList.toggle('is-recording',active);recordButton.setAttribute('aria-pressed',String(active));recordButton.setAttribute('aria-label',active?'إيقاف التسجيل الصوتي':'بدء التسجيل الصوتي');recordButton.title=active?'إيقاف التسجيل':'تسجيل صوتي'};
const showAudio=blob=>{if(audioUrl)URL.revokeObjectURL(audioUrl);audioUrl=URL.createObjectURL(blob);const player=$('voiceAudioPreview');if(player){player.src=audioUrl;player.load()}if($('voiceAudioPanel'))$('voiceAudioPanel').hidden=false};
const stopSpeaking=()=>{if('speechSynthesis'in window)window.speechSynthesis.cancel();document.querySelectorAll('.voice-speak-button').forEach(button=>{button.textContent='استمع للرد';button.setAttribute('aria-pressed','false')})};
const startRecognition=()=>{
 if(!SpeechRecognition){recognitionError='التفريغ المباشر غير مدعوم في هذا المتصفح.';return}
 try{
  recognition=new SpeechRecognition();recognition.lang=language();recognition.continuous=true;recognition.interimResults=true;
  recognition.onresult=event=>{let interim='';for(let i=event.resultIndex;i<event.results.length;i++){const part=event.results[i][0]?.transcript||'';if(event.results[i].isFinal)finalTranscript+=part+' ';else interim+=part}const preview=$('voiceTranscriptPreview');if(preview)preview.textContent=(finalTranscript+interim).trim()};
  recognition.onerror=event=>{if(event.error!=='aborted'&&event.error!=='no-speech'){recognitionError='تعذر التفريغ الصوتي: '+event.error;setStatus(recognitionError,true)}};
  recognition.onend=()=>{if(recording&&recognition){try{recognition.start()}catch{}}};
  recognition.start();
 }catch(error){recognition=null;recognitionError='تعذر بدء تحويل الكلام إلى نص في هذا المتصفح.';setStatus(recognitionError,true)}
};
const stopRecognition=()=>new Promise(resolve=>{
 const current=recognition;if(!current){resolve();return}
 let settled=false;const done=()=>{if(settled)return;settled=true;if(recognition===current)recognition=null;resolve()};
 current.onend=done;current.onerror=event=>{if(event.error==='aborted')done()};
 try{current.stop()}catch{done()}
});
const finalizeRecording=async()=>{
 try{
  await stopRecognition();
  const mime=recorder?.mimeType||'audio/webm';const blob=new Blob(chunks,{type:mime});
  if(blob.size)showAudio(blob);
  stopTracks();setRecordingUI(false);
  const transcript=finalTranscript.trim();
  if(transcript){appendTranscript(transcript);setStatus('اكتمل التفريغ. يمكنك مراجعة النص ثم إرساله.')}
  else setStatus(recognitionError|| (SpeechRecognition?'لم يُلتقط كلام واضح. حاول التحدث بوضوح ثم أعد التسجيل.':'تم حفظ التسجيل محلياً، لكن التفريغ غير مدعوم في هذا المتصفح.'),true);
 }catch(error){stopTracks();setRecordingUI(false);setStatus(error.message||'تعذر إنهاء التسجيل.',true)}
 finally{if(finalizeResolve){finalizeResolve(finalTranscript.trim());finalizeResolve=null}}
};
const ensureFinalization=()=>{
 if(!finalizationPromise)finalizationPromise=new Promise(resolve=>{finalizeResolve=resolve});
 return finalizationPromise;
};
const stopRecording=()=>{
 if(starting)return;
 setRecordingUI(false);
 if(recorder&&recorder.state!=='inactive'){ensureFinalization();try{recorder.stop()}catch(error){stopTracks();void finalizeRecording()}}
 else if(!finalizationPromise){stopTracks();void stopRecognition()}
};
const startRecording=async()=>{
 if(starting||recording)return;
 starting=true;stopSpeaking();const autoSpeak=$('voiceAutoSpeak');if(autoSpeak)autoSpeak.checked=true;setStatus('جارٍ طلب إذن الميكروفون...');
 try{
  if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder)throw Error('تسجيل الصوت غير مدعوم في هذا المتصفح.');
  if(!window.isSecureContext)throw Error('يلزم فتح الموقع عبر HTTPS للسماح باستخدام الميكروفون.');
  stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true}});
  chunks=[];finalTranscript='';recognitionError='';finalizationPromise=null;finalizeResolve=null;
  if($('voiceTranscriptPreview'))$('voiceTranscriptPreview').textContent='';
  recorder=new MediaRecorder(stream);
  recorder.ondataavailable=event=>{if(event.data?.size)chunks.push(event.data)};
  recorder.onerror=event=>{recognitionError=event.error?.message||'حدث خطأ أثناء تسجيل الصوت.';setStatus(recognitionError,true)};
  recorder.onstop=()=>{void finalizeRecording()};
  recorder.start(250);setRecordingUI(true);startRecognition();
  setStatus(SpeechRecognition?'جارٍ التسجيل والتفريغ الصوتي. اضغط إرسال عند الانتهاء.':'جارٍ التسجيل. التفريغ النصي غير مدعوم في هذا المتصفح.',!SpeechRecognition);
 }catch(error){stopTracks();setRecordingUI(false);setStatus(error.message||'تعذر الوصول إلى الميكروفون. تحقق من إذن المتصفح.',true)}
 finally{starting=false}
};
const stopAndGetTranscript=async()=>{
 if(starting)throw Error('انتظر اكتمال تهيئة الميكروفون أولاً.');
 if(recorder&&recorder.state!=='inactive'){
  const done=ensureFinalization();setRecordingUI(false);
  try{recorder.stop()}catch(error){stopTracks();await finalizeRecording()}
  await done;
 }else if(finalizationPromise){await finalizationPromise}
 return finalTranscript.trim();
};
const clearAfterSend=()=>{
 if(audioUrl){URL.revokeObjectURL(audioUrl);audioUrl=null}
 const player=$('voiceAudioPreview');if(player){player.pause();player.removeAttribute('src');player.load()}
 if($('voiceAudioPanel'))$('voiceAudioPanel').hidden=true;
 if($('voiceTranscriptPreview'))$('voiceTranscriptPreview').textContent='';
 if($('voiceFileInput'))$('voiceFileInput').value='';
 if($('voiceAudioName'))$('voiceAudioName').textContent='تسجيل صوتي';
 chunks=[];finalTranscript='';recognitionError='';finalizationPromise=null;setStatus('');
};
const hasPendingAudio=()=>Boolean(finalTranscript.trim()||$('voiceAudioPanel')&&!$('voiceAudioPanel').hidden);
window.YemenAIVoice={isRecording:()=>recording||starting||Boolean(finalizationPromise),isFinalizing:()=>Boolean(finalizationPromise),stopAndGetTranscript,clearAfterSend,hasPendingAudio,stopSpeaking};
recordButton.addEventListener('click',async()=>{if(!recording){await startRecording();return}setStatus('جارٍ إنهاء التسجيل وتفريغ الكلام ثم إرسال الرسالة...');try{const transcript=await stopAndGetTranscript();if((message.value||'').trim()||transcript){$('chatForm')?.requestSubmit()}else{setStatus(recognitionError||'لم يتم التعرف على كلام واضح. حاول مرة أخرى.',true)}}catch(error){setStatus(error.message||'تعذر إنهاء التسجيل الصوتي.',true)}});
$('voiceFileInput')?.addEventListener('change',event=>{const file=event.target.files?.[0];if(!file)return;if(!file.type.startsWith('audio/')){setStatus('اختر ملفاً صوتياً صالحاً.',true);event.target.value='';return}showAudio(file);if($('voiceAudioName'))$('voiceAudioName').textContent=file.name;setStatus('تم اختيار الملف للمعاينة المحلية فقط؛ لا يُرفع إلى الخادم تلقائياً.')});
$('voiceClearAudio')?.addEventListener('click',()=>{if(recording)stopRecording();clearAfterSend()});
$('voiceInsertTranscript')?.addEventListener('click',()=>{const transcript=$('voiceTranscriptPreview')?.textContent.trim();if(transcript){appendTranscript(transcript);setStatus('أُضيف النص المفرغ إلى مربع الرسالة.')}});
recordButton.addEventListener('keydown',event=>{if(event.key==='Escape'&&recording)stopRecording()});
const speakArticle=(article,button)=>{if(!('speechSynthesis'in window)||!window.SpeechSynthesisUtterance){setStatus('القراءة الصوتية غير مدعومة في هذا المتصفح.',true);return}stopSpeaking();if(recording){setStatus('أوقف التسجيل قبل تشغيل القراءة الصوتية.',true);return}const textContent=(article.querySelector('.message-content')?.textContent||'').trim();if(!textContent)return;const utterance=new SpeechSynthesisUtterance(textContent);utterance.lang=/[\u0600-\u06ff]/.test(textContent)?'ar-SA':'en-US';utterance.rate=1;utterance.onend=()=>{if(button){button.textContent='استمع للرد';button.setAttribute('aria-pressed','false')}};utterance.onerror=()=>{if(button){button.textContent='استمع للرد';button.setAttribute('aria-pressed','false')}};if(button){button.textContent='إيقاف القراءة';button.setAttribute('aria-pressed','true')}window.speechSynthesis.speak(utterance)};
const attachSpeakButtons=root=>{root.querySelectorAll('.message.assistant:not(.voice-ready)').forEach(article=>{if(article.id==='pending'||!article.querySelector('.message-content'))return;article.classList.add('voice-ready');const button=document.createElement('button');button.type='button';button.className='voice-speak-button';button.textContent='استمع للرد';button.addEventListener('click',()=>{if(button.getAttribute('aria-pressed')==='true'){stopSpeaking();return}speakArticle(article,button)});article.append(button);if($('voiceAutoSpeak')?.checked&&!recording)speakArticle(article,button)})};
const messageRoot=$('messages');if(messageRoot){new MutationObserver(()=>attachSpeakButtons(messageRoot)).observe(messageRoot,{childList:true,subtree:true});attachSpeakButtons(messageRoot)}
document.addEventListener('visibilitychange',()=>{if(document.hidden&&recording)stopRecording()});
window.addEventListener('beforeunload',()=>{stopSpeaking();stopTracks();if(audioUrl)URL.revokeObjectURL(audioUrl)});
})();