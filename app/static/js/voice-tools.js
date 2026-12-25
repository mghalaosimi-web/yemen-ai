(()=>{'use strict';
const $=id=>document.getElementById(id);
const message=$('message');
if(!message||!$('voiceRecordButton'))return;
const SpeechRecognition=window.SpeechRecognition||window.webkitSpeechRecognition;
let recognition=null,recorder=null,stream=null,chunks=[],recording=false,finalTranscript='',audioUrl=null;
const setStatus=(value,error=false)=>{const el=$('voiceStatus');if(!el)return;el.textContent=value;el.dataset.state=error?'error':'info';el.hidden=!value};
const appendTranscript=value=>{const clean=String(value||'').trim();if(!clean)return;const current=message.value.trim();message.value=(current?current+'\n':'')+clean;message.dispatchEvent(new Event('input',{bubbles:true}));message.focus()};
const language=()=>{const selected=$('responseLanguage')?.value;return selected==='en'?'en-US':selected==='ar'?'ar-YE':document.documentElement.lang==='en'?'en-US':'ar-YE'};
const stopTracks=()=>{if(stream){stream.getTracks().forEach(track=>track.stop());stream=null}};
const setRecordingUI=active=>{recording=active;const button=$('voiceRecordButton');if(!button)return;button.classList.toggle('is-recording',active);button.setAttribute('aria-pressed',String(active));button.textContent=active?'إيقاف التسجيل':'تسجيل صوتي';button.title=active?'إيقاف التسجيل':'بدء التسجيل'};
const showAudio=blob=>{if(audioUrl)URL.revokeObjectURL(audioUrl);audioUrl=URL.createObjectURL(blob);const player=$('voiceAudioPreview');player.src=audioUrl;$('voiceAudioPanel').hidden=false};
const startRecognition=()=>{
 if(!SpeechRecognition){setStatus('التفريغ المباشر غير مدعوم في هذا المتصفح. يمكنك تسجيل الصوت أو استخدام متصفح يدعم Web Speech API.',true);return}
 try{
  recognition=new SpeechRecognition();recognition.lang=language();recognition.continuous=true;recognition.interimResults=true;
  recognition.onresult=event=>{let interim='';for(let i=event.resultIndex;i<event.results.length;i++){const part=event.results[i][0]?.transcript||'';if(event.results[i].isFinal){finalTranscript+=part+' ';}else interim+=part;}const preview=$('voiceTranscriptPreview');if(preview)preview.textContent=(finalTranscript+interim).trim();};
  recognition.onerror=event=>{if(event.error!=='aborted'&&event.error!=='no-speech')setStatus('تعذر التفريغ الصوتي: '+event.error,true)};
  recognition.onend=()=>{if(recording&&recognition){try{recognition.start()}catch{}}};
  recognition.start();
 }catch(error){setStatus('تعذر بدء تحويل الكلام إلى نص في هذا المتصفح.',true)}
};
const stopRecognition=()=>{if(recognition){recognition.onend=null;try{recognition.stop()}catch{}recognition=null}};
const startRecording=async()=>{
 try{
  if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder)throw Error('تسجيل الصوت غير مدعوم في هذا المتصفح.');
  stream=await navigator.mediaDevices.getUserMedia({audio:true});chunks=[];finalTranscript='';
  recorder=new MediaRecorder(stream);recorder.ondataavailable=event=>{if(event.data?.size)chunks.push(event.data)};
  recorder.onstop=()=>{const blob=new Blob(chunks,{type:recorder?.mimeType||'audio/webm'});if(blob.size)showAudio(blob);stopTracks();setRecordingUI(false);stopRecognition();const transcript=finalTranscript.trim();if(transcript){appendTranscript(transcript);setStatus('اكتمل التفريغ وأُضيف النص إلى مربع الرسالة. راجعه قبل الإرسال.')}else setStatus('تم حفظ التسجيل للمعاينة. لم ينتج تفريغ نصي.');};
  recorder.start(250);setRecordingUI(true);startRecognition();setStatus(SpeechRecognition?'جارٍ التسجيل وتحويل الكلام إلى نص...':'جارٍ تسجيل الصوت. التفريغ غير مدعوم في هذا المتصفح.');
 }catch(error){stopTracks();setRecordingUI(false);setStatus(error.message||'تعذر الوصول إلى الميكروفون. تحقق من إذن المتصفح.',true)}
};
const stopRecording=()=>{if(recorder&&recorder.state!=='inactive')recorder.stop();else{stopTracks();setRecordingUI(false);stopRecognition()}};
$('voiceRecordButton').addEventListener('click',()=>recording?stopRecording():startRecording());
$('voiceFileInput').addEventListener('change',event=>{const file=event.target.files?.[0];if(!file)return;if(!file.type.startsWith('audio/')){setStatus('اختر ملفاً صوتياً صالحاً.',true);event.target.value='';return}showAudio(file);$('voiceAudioName').textContent=file.name;setStatus('تم اختيار الملف للمعاينة المحلية.');});
$('voiceClearAudio').addEventListener('click',()=>{if(audioUrl)URL.revokeObjectURL(audioUrl);audioUrl=null;$('voiceAudioPreview').removeAttribute('src');$('voiceAudioPreview').load();$('voiceAudioPanel').hidden=true;$('voiceFileInput').value='';setStatus('')});
$('voiceInsertTranscript').addEventListener('click',()=>{const transcript=$('voiceTranscriptPreview').textContent.trim();if(transcript){appendTranscript(transcript);setStatus('أُضيف النص المفرغ إلى مربع الرسالة. راجعه قبل الإرسال.')}});
$('voiceRecordButton').addEventListener('keydown',event=>{if(event.key==='Escape'&&recording)stopRecording()});
const stopSpeaking=()=>{if('speechSynthesis'in window)window.speechSynthesis.cancel();document.querySelectorAll('.voice-speak-button').forEach(button=>{button.textContent='استمع للرد';button.setAttribute('aria-pressed','false')})};
const speakArticle=(article,button)=>{if(!('speechSynthesis'in window)||!window.SpeechSynthesisUtterance){setStatus('القراءة الصوتية غير مدعومة في هذا المتصفح.',true);return}stopSpeaking();const textContent=(article.querySelector('.message-content')?.textContent||'').trim();if(!textContent)return;const utterance=new SpeechSynthesisUtterance(textContent);utterance.lang=/[\u0600-\u06ff]/.test(textContent)?'ar-SA':'en-US';utterance.rate=1;utterance.onend=()=>{if(button){button.textContent='استمع للرد';button.setAttribute('aria-pressed','false')}};utterance.onerror=()=>{if(button){button.textContent='استمع للرد';button.setAttribute('aria-pressed','false')}};if(button){button.textContent='إيقاف القراءة';button.setAttribute('aria-pressed','true')}window.speechSynthesis.speak(utterance)};
const attachSpeakButtons=root=>{root.querySelectorAll('.message.assistant:not(.voice-ready)').forEach(article=>{if(article.id==='pending'||!article.querySelector('.message-content'))return;article.classList.add('voice-ready');const button=document.createElement('button');button.type='button';button.className='voice-speak-button';button.textContent='استمع للرد';button.addEventListener('click',()=>{if(button.getAttribute('aria-pressed')==='true'){stopSpeaking();return}speakArticle(article,button)});article.append(button);if($('voiceAutoSpeak')?.checked)speakArticle(article,button)})};
const messageRoot=$('messages');if(messageRoot){new MutationObserver(()=>attachSpeakButtons(messageRoot)).observe(messageRoot,{childList:true,subtree:true});attachSpeakButtons(messageRoot)}
document.addEventListener('visibilitychange',()=>{if(document.hidden&&recording)stopRecording()});
window.addEventListener('beforeunload',()=>{stopSpeaking();stopTracks();if(audioUrl)URL.revokeObjectURL(audioUrl)});
})();