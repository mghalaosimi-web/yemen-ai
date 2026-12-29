(()=>{'use strict';
const $=id=>document.getElementById(id);
const message=$('message'),recordButton=$('voiceRecordButton');
if(!message||!recordButton)return;
const SpeechRecognition=window.SpeechRecognition||window.webkitSpeechRecognition;
let recognition=null,recorder=null,stream=null,chunks=[],recording=false,starting=false,startPromise=null,localTranscriberPromise=null;
let finalTranscript='',audioUrl=null,finalizationPromise=null,finalizeResolve=null,recognitionError='';
let stopRequested=false,transcriptInserted=false,finalSegments=new Set(),recognitionRestarts=0,finalizationComplete=false;
const STOP_TIMEOUT_MS=1800,PERMISSION_TIMEOUT_MS=15000;
const setStatus=(value,error=false)=>{const el=$('voiceStatus');if(!el)return;el.textContent=value;el.dataset.state=error?'error':'info';el.hidden=!value};
const normalize=value=>String(value||'').toLocaleLowerCase().replace(/[\s\p{P}\p{S}]+/gu,' ').trim();
const appendTranscript=value=>{const clean=String(value||'').trim();if(!clean||transcriptInserted)return;const current=message.value.trim();if(!normalize(current).endsWith(normalize(clean))){message.value=(current?current+'\n':'')+clean;message.dispatchEvent(new Event('input',{bubbles:true}))}transcriptInserted=true};
const language=()=>{const selected=$('responseLanguage')?.value;return selected==='en'?'en-US':selected==='ar'?'ar-SA':document.documentElement.lang==='en'?'en-US':'ar-SA'};
const stopTracks=()=>{if(stream){stream.getTracks().forEach(track=>{try{track.stop()}catch{}});stream=null}};
const setRecordingUI=active=>{recording=active;recordButton.classList.toggle('is-recording',active);recordButton.setAttribute('aria-pressed',String(active));recordButton.setAttribute('aria-label',active?'إيقاف التسجيل الصوتي':'بدء التسجيل الصوتي');recordButton.title=active?'إيقاف التسجيل':'تسجيل صوتي'};
const showAudio=blob=>{if(audioUrl)URL.revokeObjectURL(audioUrl);audioUrl=URL.createObjectURL(blob);const player=$('voiceAudioPreview');if(player){player.src=audioUrl;player.load()}if($('voiceAudioPanel'))$('voiceAudioPanel').hidden=false};
const stopSpeaking=()=>{if('speechSynthesis'in window)window.speechSynthesis.cancel();document.querySelectorAll('.voice-speak-button').forEach(button=>{button.textContent='استمع للرد';button.setAttribute('aria-pressed','false')})};
const mapRecognitionError=code=>({ 'not-allowed':'لم يُسمح باستخدام الميكروفون أو التعرف الصوتي. تحقق من أذونات الموقع.','service-not-allowed':'خدمة التعرف الصوتي غير مسموح بها في هذا المتصفح.','no-speech':'لم يُلتقط كلام. تحدث بالقرب من الميكروفون ثم حاول مجدداً.','network':'انقطع الاتصال بخدمة التعرف الصوتي. التسجيل المحلي ما زال محفوظاً.','aborted':'تم إيقاف التعرف الصوتي.','audio-capture':'تعذر الوصول إلى مصدر الصوت. تحقق من الميكروفون.','language-not-supported':'محرك المتصفح لا يدعم لغة التعرف المحددة.','bad-grammar':'تعذر معالجة إعدادات التعرف الصوتي.'}[code]||('تعذر التفريغ الصوتي: '+code));
const requestMicrophone=async()=>{
 let accepted=false,timer;
 const pending=navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true}});
 try{
  const acquired=await Promise.race([
   pending,
   new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('انتهت مهلة طلب إذن الميكروفون بعد 15 ثانية.')),PERMISSION_TIMEOUT_MS)})
  ]);
  // Mark the stream accepted before any cleanup callback can observe it.
  accepted=true;
  return acquired;
 }finally{
  clearTimeout(timer);
  // If permission timed out or the request failed, stop a late-arriving stream.
  // Never attach this cleanup before Promise.race settles: that can stop a valid stream.
  if(!accepted)pending.then(lateStream=>lateStream.getTracks().forEach(track=>track.stop())).catch(()=>{});
 }
};
const transcribeLocally=async blob=>{
 if(!blob?.size)throw Error('ملف الصوت فارغ ولا يمكن تفريغه.');
 if(!localTranscriberPromise){
  localTranscriberPromise=import('/static/js/local-transcriber.js').then(module=>module.transcribeAudioBlob);
  localTranscriberPromise=localTranscriberPromise.catch(error=>{localTranscriberPromise=null;throw error});
 }
 const transcribe=await localTranscriberPromise;
 return String(await transcribe(blob,language())||'').trim();
};
const startRecognition=()=>{
 if(!SpeechRecognition){recognitionError='التعرف الصوتي المباشر غير متاح؛ سيُستخدم التفريغ المحلي بعد إيقاف التسجيل.';return}
 try{
  const current=new SpeechRecognition();recognition=current;current.lang=language();current.continuous=true;current.interimResults=true;current.maxAlternatives=1;
  const mergeVoiceSegments = (existing, incoming) => {
   const base = String(existing || '').trim();
   const next = String(incoming || '').trim();
   if (!next) return base;
   if (!base) return next;
   const bw = normalize(base).split(' ').filter(Boolean);
   const nw = normalize(next).split(' ').filter(Boolean);
   if (!nw.length) return base;
   if (nw.length >= bw.length && bw.every((w, idx) => w === nw[idx])) return next;
   if (nw.length <= bw.length) {
    for (let s = 0; s <= bw.length - nw.length; s++) {
     if (nw.every((w, idx) => bw[s + idx] === w)) return base;
    }
   }
   let overlap = Math.min(bw.length, nw.length);
   while (overlap > 0 && !bw.slice(-overlap).every((w, idx) => w === nw[idx])) overlap--;
   const tail = next.split(/\s+/).slice(overlap).join(' ');
   return tail ? base + ' ' + tail : base;
  };
  current.onresult=event=>{
   let merged='';
   let interim='';
   for(let i=0;i<event.results.length;i++){
    const part=event.results[i][0]?.transcript||'';
    if(event.results[i].isFinal){merged=mergeVoiceSegments(merged,part)}
    else interim=mergeVoiceSegments(interim,part);
   }
   finalTranscript=merged;
   const preview=$('voiceTranscriptPreview');if(preview)preview.textContent=mergeVoiceSegments(finalTranscript,interim);
  };
  current.onerror=event=>{const code=event.error||'unknown';if(code==='aborted'&&stopRequested)return;recognitionError=mapRecognitionError(code);setStatus(recognitionError,code!=='no-speech');if(['not-allowed','service-not-allowed','audio-capture','language-not-supported'].includes(code))stopRequested=true};
  current.onend=()=>{
   if(recognition===current)recognition=null;
   if(recording&&!stopRequested&&recognitionRestarts<3){recognitionRestarts++;startRecognition()}
  };
  current.start();
 }catch(error){recognition=null;recognitionError='تعذر بدء تحويل الكلام إلى نص: '+(error.message||'خطأ غير معروف');setStatus(recognitionError,true)}
};
const stopRecognition=async()=>{
 const current=recognition;if(!current)return;
 stopRequested=true;
 await new Promise(resolve=>{
  let settled=false,timer;
  const done=()=>{if(settled)return;settled=true;clearTimeout(timer);if(recognition===current)recognition=null;resolve()};
  timer=setTimeout(done,STOP_TIMEOUT_MS);
  current.addEventListener?.('end',done,{once:true});
  try{current.stop()}catch{done()}
 });
};
const ensureFinalization=()=>{if(!finalizationPromise){finalizationComplete=false;finalizationPromise=new Promise(resolve=>{finalizeResolve=resolve})}return finalizationPromise};
const finalizeRecording=async()=>{
 try{
  await stopRecognition();
  // MediaRecorder emits its final dataavailable before stop. onstop is the only
  // place that finalizes the Blob, so the last encoded chunk is included.
  const mime=recorder?.mimeType||chunks[0]?.type||'audio/webm';const blob=new Blob(chunks,{type:mime});
  if(blob.size)showAudio(blob);
  stopTracks();setRecordingUI(false);
  if(!finalTranscript.trim()&&blob.size){
   try{
    setStatus('لم ينتج المتصفح نصاً؛ جارٍ تحميل نموذج التفريغ المحلي وتشغيله على جهازك...');
    const localText=await transcribeLocally(blob);
    if(localText)finalTranscript=localText;
    else recognitionError='لم يتمكن نموذج التفريغ المحلي من استخراج كلام واضح من التسجيل.';
   }catch(error){
    recognitionError='تعذر التفريغ المحلي: '+(error.message||'تحقق من اتصال الإنترنت لتنزيل النموذج لأول مرة ثم أعد المحاولة.');
   }
  }
  const transcript=finalTranscript.trim();
  if(transcript){appendTranscript(transcript);setStatus('اكتمل التفريغ الصوتي وأُضيف النص إلى الرسالة. يمكنك مراجعته ثم إرساله.')}
  else setStatus(recognitionError||'حُفظ التسجيل محلياً، لكن لم يتم التعرف على كلام واضح. يمكنك إعادة المحاولة أو اختيار ملف صوتي لتفريغه.',true);
 }catch(error){stopTracks();setRecordingUI(false);setStatus(error.message||'تعذر إنهاء التسجيل.',true)}
 finally{finalizationComplete=true;if(finalizeResolve){finalizeResolve(finalTranscript.trim());finalizeResolve=null}}
};
const stopRecording=async()=>{
 if(starting&&startPromise)await startPromise;
 if(finalizationPromise&&!finalizationComplete)await finalizationPromise;
 if(!recording&&(!recorder||recorder.state==='inactive'))return finalTranscript.trim();
 setRecordingUI(false);stopRequested=true;
 if(recorder&&recorder.state!=='inactive'){
  const done=ensureFinalization();
  try{recorder.stop()}catch{await finalizeRecording()}
  await done;
 }else if(!finalizationPromise){stopTracks();await stopRecognition()}
 return finalTranscript.trim();
};
const beginRecording=async()=>{
 if(starting||recording)return;
 starting=true;stopRequested=false;stopSpeaking();setStatus('جارٍ طلب إذن الميكروفون...');
 try{
  if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder)throw Error('تسجيل الصوت غير مدعوم في هذا المتصفح.');
  if(!window.isSecureContext)throw Error('يلزم فتح الموقع عبر HTTPS للسماح باستخدام الميكروفون.');
  stream=await requestMicrophone();
  chunks=[];finalTranscript='';recognitionError='';finalizationPromise=null;finalizeResolve=null;finalizationComplete=false;transcriptInserted=false;finalSegments=new Set();recognitionRestarts=0;
  if($('voiceTranscriptPreview'))$('voiceTranscriptPreview').textContent='';
  const audioTracks=stream.getAudioTracks();
  if(!stream.active||!audioTracks.length||audioTracks.every(track=>track.readyState!=='live'||track.enabled===false)){
   throw Error('الميكروفون غير جاهز للتسجيل. تحقق من إذن الميكروفون ومن عدم استخدامه بواسطة تطبيق آخر.');
  }
  const mimeCandidates=['audio/webm;codecs=opus','audio/webm','audio/ogg;codecs=opus','audio/mp4'];
  const supportedMime=typeof MediaRecorder.isTypeSupported==='function'
   ?mimeCandidates.find(type=>MediaRecorder.isTypeSupported(type))
   :null;
  // If the browser cannot report supported MIME types, let it choose its default.
  recorder=new MediaRecorder(stream,supportedMime?{mimeType:supportedMime}:undefined);
  recorder.ondataavailable=event=>{if(event.data?.size)chunks.push(event.data)};
  recorder.onerror=event=>{
   const detail=event.error?.message||event.error?.name||'خطأ غير معروف';
   recognitionError='حدث خطأ في مسجل الصوت: '+detail;
   setStatus(recognitionError,true);
  };
  recorder.onstop=()=>{void finalizeRecording()};
  try{
   if(recorder.state!=='inactive')throw new DOMException('Recorder is not inactive','InvalidStateError');
   recorder.start(250);
  }catch(startError){
   const name=startError?.name||'';
   const explanation=name==='NotSupportedError'
    ?'صيغة التسجيل الصوتي غير مدعومة في هذا المتصفح.'
    :name==='InvalidStateError'
     ?'مسجل الصوت قيد التشغيل بالفعل. أوقف التسجيل الحالي ثم حاول مجدداً.'
     :name==='SecurityError'
      ?'المتصفح منع بدء التسجيل لأسباب أمنية. افتح الموقع عبر HTTPS واسمح بالميكروفون.'
      :'لم يتمكن المتصفح من تشغيل مسجل الصوت. أغلق أي تسجيل آخر، وتحقق من إذن الميكروفون ثم حاول مجدداً.';
   recorder=null;
   throw Error(explanation);
  }
  setRecordingUI(true);startRecognition();
  setStatus(SpeechRecognition?'جارٍ التسجيل والتفريغ المباشر. اضغط إرسال عند الانتهاء.':'جارٍ التسجيل. سيُجرى التفريغ محلياً على جهازك بعد إيقاف التسجيل.',false);
 }catch(error){
  try{if(recorder&&recorder.state==='recording')recorder.stop()}catch{}
  recorder=null;chunks=[];stopTracks();setRecordingUI(false);
  setStatus(error.message||'تعذر الوصول إلى الميكروفون. تحقق من إذن المتصفح.',true);
 }
 finally{starting=false}
};
const startRecording=()=>{if(startPromise)return startPromise;startPromise=beginRecording().finally(()=>{startPromise=null});return startPromise};
const stopAndGetTranscript=async()=>{
 if(starting&&startPromise)await startPromise;
 if(recorder&&recorder.state!=='inactive'){
  const done=ensureFinalization();setRecordingUI(false);stopRequested=true;
  try{recorder.stop()}catch{await finalizeRecording()}
  await done;
 }else if(finalizationPromise)await finalizationPromise;
 return finalTranscript.trim();
};
const clearAfterSend=()=>{
 if(audioUrl){URL.revokeObjectURL(audioUrl);audioUrl=null}
 const player=$('voiceAudioPreview');if(player){player.pause();player.removeAttribute('src');player.load()}
 if($('voiceAudioPanel'))$('voiceAudioPanel').hidden=true;
 if($('voiceTranscriptPreview'))$('voiceTranscriptPreview').textContent='';
 if($('voiceFileInput'))$('voiceFileInput').value='';
 if($('voiceAudioName'))$('voiceAudioName').textContent='تسجيل صوتي';
 chunks=[];finalTranscript='';recognitionError='';finalSegments.clear();finalizationPromise=null;transcriptInserted=false;setStatus('');
};
const hasPendingAudio=()=>Boolean(finalTranscript.trim()||$('voiceAudioPanel')&&!$('voiceAudioPanel').hidden);
window.YemenAIVoice={isRecording:()=>recording||starting||Boolean(finalizationPromise&&!finalizationComplete),isFinalizing:()=>Boolean(finalizationPromise&&!finalizationComplete),stopAndGetTranscript,clearAfterSend,hasPendingAudio,stopSpeaking};
recordButton.addEventListener('click',async()=>{
 if(starting){setStatus('جارٍ إلغاء بدء التسجيل...');try{await stopRecording()}catch(error){setStatus(error.message||'تعذر إلغاء بدء التسجيل.',true)}return}
 if(!recording){await startRecording();return}
 setStatus('جارٍ إنهاء التسجيل والتفريغ...');
 try{const transcript=await stopAndGetTranscript();if((message.value||'').trim()||transcript)$('chatForm')?.requestSubmit();else setStatus(recognitionError||'لم يتم التعرف على كلام واضح. حاول مرة أخرى.',true)}
 catch(error){setStatus(error.message||'تعذر إنهاء التسجيل الصوتي.',true)}
});
$('voiceFileInput')?.addEventListener('change',event=>{const file=event.target.files?.[0];if(!file)return;if(!file.type.startsWith('audio/')){setStatus('اختر ملفاً صوتياً صالحاً.',true);event.target.value='';return}showAudio(file);finalTranscript='';if($('voiceAudioName'))$('voiceAudioName').textContent=file.name;if($('voiceTranscriptPreview'))$('voiceTranscriptPreview').textContent='';setStatus('تم اختيار الملف. اضغط «تفريغ محلياً» لتحويله إلى نص على جهازك.')});
$('voiceTranscribeButton')?.addEventListener('click',async()=>{
 const file=$('voiceFileInput')?.files?.[0],player=$('voiceAudioPreview');
 const button=$('voiceTranscribeButton');
 if(!file){setStatus('اختر ملفاً صوتياً أولاً، أو سجّل صوتاً جديداً.',true);return}
 if(button)button.disabled=true;
 setStatus('جارٍ تحميل نموذج Whisper المحلي أو استخدام النسخة المحفوظة...');
 try{
  const text=await transcribeLocally(file);
  if(!text)throw Error('لم يتم العثور على كلام واضح في الملف.');
  finalTranscript=text;
  if($('voiceTranscriptPreview'))$('voiceTranscriptPreview').textContent=text;
  setStatus('اكتمل التفريغ محلياً. راجع النص ثم أضفه إلى الرسالة.');
 }catch(error){setStatus('تعذر تفريغ الملف: '+(error.message||'تحقق من الاتصال وتنزيل النموذج.'),true)}
 finally{if(button)button.disabled=false}
});
$('voiceClearAudio')?.addEventListener('click',async()=>{if(recording||starting)await stopRecording();clearAfterSend()});
$('voiceInsertTranscript')?.addEventListener('click',()=>{const transcript=$('voiceTranscriptPreview')?.textContent.trim();if(transcript){transcriptInserted=false;appendTranscript(transcript);setStatus('أُضيف النص المفرغ إلى مربع الرسالة.')}});
recordButton.addEventListener('keydown',event=>{if(event.key==='Escape'&&recording)stopRecording()});
const speakArticle=(article,button)=>{
 if(!('speechSynthesis'in window)||!window.SpeechSynthesisUtterance){setStatus('القراءة الصوتية غير مدعومة في هذا المتصفح.',true);return}
 if(recording||starting){setStatus('أوقف التسجيل قبل تشغيل القراءة الصوتية.',true);return}
 stopSpeaking();const textContent=(article.querySelector('.message-content')?.textContent||'').trim();if(!textContent)return;
 const utterance=new SpeechSynthesisUtterance(textContent);utterance.lang=/[\u0600-\u06ff]/.test(textContent)?'ar-SA':'en-US';utterance.rate=1;
 const voices=window.speechSynthesis.getVoices?.()||[];
 const languagePrefix=utterance.lang.split('-')[0].toLowerCase();
 const matchingVoice=voices.find(voice=>(voice.lang||'').toLowerCase().startsWith(languagePrefix));
 if(matchingVoice)utterance.voice=matchingVoice;
 else if(languagePrefix==='ar'){
  const fallbackVoice=voices.find(voice=>voice.default)||voices[0];
  if(fallbackVoice)utterance.voice=fallbackVoice;
  setStatus('لا يوجد صوت عربي مثبت في الجهاز؛ سيحاول المتصفح استخدام الصوت الافتراضي.',false);
 }
 utterance.onend=()=>{if(button){button.textContent='استمع للرد';button.setAttribute('aria-pressed','false')}};
 utterance.onerror=()=>{if(button){button.textContent='استمع للرد';button.setAttribute('aria-pressed','false')}setStatus('تعذرت القراءة الصوتية؛ تحقق من الأصوات المثبتة في الجهاز.',true)};
 if(button){button.textContent='إيقاف القراءة';button.setAttribute('aria-pressed','true')}window.speechSynthesis.speak(utterance)
};
const attachSpeakButtons=root=>{root.querySelectorAll('.message.assistant:not(.voice-ready)').forEach(article=>{if(article.id==='pending'||!article.querySelector('.message-content'))return;article.classList.add('voice-ready');const button=document.createElement('button');button.type='button';button.className='voice-speak-button';button.textContent='استمع للرد';button.addEventListener('click',()=>{if(button.getAttribute('aria-pressed')==='true'){stopSpeaking();return}speakArticle(article,button)});article.append(button);if($('voiceAutoSpeak')?.checked&&!recording)speakArticle(article,button)})};
const messageRoot=$('messages');if(messageRoot){new MutationObserver(()=>attachSpeakButtons(messageRoot)).observe(messageRoot,{childList:true,subtree:true});attachSpeakButtons(messageRoot)}
document.addEventListener('visibilitychange',()=>{if(document.hidden&&(recording||starting))void stopRecording()});
window.addEventListener('beforeunload',()=>{stopRequested=true;try{recognition?.abort()}catch{}stopSpeaking();if(recorder&&recorder.state!=='inactive'){try{recorder.stop()}catch{}}stopTracks();if(audioUrl)URL.revokeObjectURL(audioUrl)});
})();