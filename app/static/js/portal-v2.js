(()=>{'use strict';
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const api=async(u,o={})=>{const r=await fetch(u,{credentials:'same-origin',...o});let d={};try{d=await r.json()}catch{}if(!r.ok)throw Error(d.detail||d.message||'تعذر تنفيذ الطلب');return d};
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const toast=m=>{let h=$('#toastHost');if(!h){h=document.createElement('div');h.id='toastHost';h.className='toast-host';document.body.append(h)}const t=document.createElement('div');t.className='toast';t.textContent=m;h.append(t);setTimeout(()=>t.remove(),3500)};
let activeConversationId=null;let refreshPublicConversationList=async()=>{};
const text=(id,v)=>{const e=$('#'+id);if(e)e.textContent=v};
const render=(id,a,fn)=>{const e=$('#'+id);if(e)e.innerHTML=Array.isArray(a)&&a.length?a.map(fn).join(''):'<div class="empty">لا توجد بيانات متاحة حالياً من الخادم.</div>'};
document.documentElement.dataset.theme=localStorage.getItem('yai_theme')||'dark';
const applyLang=lang=>{const en=lang==='en';document.documentElement.lang=en?'en':'ar';document.documentElement.dir=en?'ltr':'rtl';localStorage.setItem('yai_lang',en?'en':'ar');const b=$('#langToggle');if(b){b.setAttribute('aria-pressed',String(en));b.textContent=en?'AR / EN':'EN / AR'}const setT=(sel,ar,enT)=>{const el=$(sel);if(el)el.textContent=en?enT:ar};setT('#newConversation','＋ محادثة جديدة','＋ New chat');setT('#chatWelcome h1','بماذا يمكنني مساعدتك؟','How can I help you?');setT('#chatWelcome p','اسأل، تعلّم، حلّل، واكتب. ابدأ محادثتك الآن.','Ask, learn, analyze, and write. Start your conversation.');setT('#openSettings','⚙ إعدادات المحادثة','⚙ Chat settings');const msg=$('#message');if(msg)msg.placeholder=en?'Ask Yemen AI...':'اسأل Yemen AI...';};
applyLang(localStorage.getItem('yai_lang')||(document.documentElement.lang==='en'?'en':'ar'));
$('#themeToggle')?.addEventListener('click',()=>{const t=document.documentElement.dataset.theme==='dark'?'light':'dark';document.documentElement.dataset.theme=t;localStorage.setItem('yai_theme',t)});
$('#langToggle')?.addEventListener('click',()=>{const next=document.documentElement.lang==='en'?'ar':'en';applyLang(next);toast(next==='en'?'Switched to English (LTR)':'تم التحويل إلى العربية (RTL)')});
$('#menuToggle')?.addEventListener('click',()=>{const opened=document.body.classList.toggle('menu-open');$('#menuToggle')?.setAttribute('aria-expanded',String(opened))});
$('#logoutBtn')?.addEventListener('click',async()=>{try{await api('/api/auth/logout',{method:'POST'})}catch{}localStorage.removeItem('yemen_ai_session');location.href='/'});
const me=async()=>{try{const u=await api('/api/auth/me');$$('[data-profile]').forEach(e=>e.textContent=u.username);$$('[data-role]').forEach(e=>e.textContent=u.role);return u}catch(e){return null}};
$('#loginForm')?.addEventListener('submit',async e=>{e.preventDefault();const b=$('#loginForm button[type=submit]');b.disabled=true;text('loginStatus','جارٍ التحقق...');try{const d=await api('/api/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:$('#username').value.trim(),password:$('#password').value})});if(d.access_token)localStorage.setItem('yemen_ai_token',d.access_token);const role=d.user?.role;const roleHome={admin:'/administration',developer:'/operations',trainer:'/knowledge',user:'/assistant'};const requested=new URLSearchParams(location.search).get('next');const allowedNext=requested&&requested.startsWith('/')&&!requested.startsWith('//')?requested:null;location.replace(allowedNext||roleHome[role]||'/student')}catch(x){text('loginStatus',x.message)}finally{b.disabled=false}});
$('#passwordToggle')?.addEventListener('click',()=>{const p=$('#password');p.type=p.type==='password'?'text':'password'});
function formatRichMessage(raw){const blocks=[];let s=String(raw||'').replace(/```([a-zA-Z0-9_-]*)\n?([\s\S]*?)```/g,(_,lang,code)=>{const idx=blocks.length;const label=esc(lang||'code');blocks.push('<div class="msg-code-wrap"><div class="msg-code-bar"><span>'+label+'</span><button type="button" class="msg-copy-btn" data-copy-code>نسخ</button></div><pre class="msg-code"><code>'+esc(code.trim())+'</code></pre></div>');return '@@CODEBLOCK_'+idx+'@@'});s=esc(s);s=s.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,'<a class="msg-link" href="$2" target="_blank" rel="noopener noreferrer">$1</a>');s=s.replace(/(^|[\s(])(https?:\/\/[^\s<)]+)/g,'$1<a class="msg-link" href="$2" target="_blank" rel="noopener noreferrer">$2</a>');s=s.replace(/`([^`]+)`/g,'<code class="msg-inline-code">$1</code>');s=s.replace(/\*\*([^*]+)\*\*/g,'<strong>$1</strong>');const lines=s.split('\n').map(line=>{if(/^###\s+/.test(line))return '<h4 class="msg-heading">'+line.replace(/^###\s+/,'')+'</h4>';if(/^##\s+/.test(line))return '<h3 class="msg-heading">'+line.replace(/^##\s+/,'')+'</h3>';if(/^#\s+/.test(line))return '<h3 class="msg-heading">'+line.replace(/^#\s+/,'')+'</h3>';if(/^[-*]\s+/.test(line))return '<div class="msg-list-item">• '+line.replace(/^[-*]\s+/,'')+'</div>';return line});let out=lines.join('<br>');blocks.forEach((b,i)=>{out=out.replace('@@CODEBLOCK_'+i+'@@',b)});return out}
window.__yaiSources=window.__yaiSources||[];function openSourceDrawer(idx){const s=window.__yaiSources[idx];const dr=$('#sourceDrawer');if(!s||!dr)return;text('sourceDrawerTitle',s.title||s.source||'تفاصيل المصدر');const metaEl=$('#sourceDrawerMeta');if(metaEl){const badges=[s.source_type||s.source||'مصدر',s.verification_status||'unverified',s.content_inspected?'محتوى مفحوص':'مقتطف أولي',s.page?'ص '+s.page:null].filter(Boolean);metaEl.innerHTML=badges.map(b=>'<span class="source-badge">'+esc(b)+'</span>').join('')}text('sourceDrawerExcerpt',s.excerpt||s.snippet||'لا يتوفر نص مقتطف لهذا المصدر.');const lnk=$('#sourceDrawerLink');if(lnk){if(s.url&&/^https?:\/\//i.test(s.url)){lnk.href=s.url;lnk.hidden=false}else{lnk.hidden=true}}const fb=$('#sourceFeedbackBtn');if(fb){fb.hidden=!s.evidence_id;fb.dataset.evidenceId=s.evidence_id||''}dr.hidden=false}$('#sourceDrawerClose')?.addEventListener('click',()=>{const dr=$('#sourceDrawer');if(dr)dr.hidden=true});$('#sourceFeedbackBtn')?.addEventListener('click',async e=>{const eid=e.target.dataset.evidenceId;if(!eid)return;const reason=window.prompt('اكتب ملاحظتك حول هذا الدليل أو الاستشهاد:');if(!reason||reason.trim().length<2)return;try{await api('/api/sources/feedback',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({evidence_id:eid,reason:reason.trim()})});toast('تم إرسال ملاحظة الدليل بنجاح')}catch(err){toast(err.message)}});document.addEventListener('click',async e=>{const cbtn=e.target.closest('[data-copy-code]');if(cbtn){const code=cbtn.closest('.msg-code-wrap')?.querySelector('code')?.textContent||'';try{await navigator.clipboard.writeText(code);cbtn.textContent='تم النسخ ✓';setTimeout(()=>{cbtn.textContent='نسخ'},1500)}catch{}return}const rbtn=e.target.closest('[data-copy-reply]');if(rbtn){const txt=rbtn.closest('.message.assistant')?.querySelector('.message-content')?.textContent||'';try{await navigator.clipboard.writeText(txt);rbtn.textContent='تم النسخ ✓';setTimeout(()=>{rbtn.textContent='نسخ الرد'},1500)}catch{}return}const btn=e.target.closest('[data-source-idx]');if(btn)openSourceDrawer(Number(btn.dataset.sourceIdx))});
$('#chatForm')?.addEventListener('submit',async e=>{e.preventDefault();const q=$('#message').value.trim();if(!q)return;const m=$('#messages');const language=$('#responseLanguage')?.value||'auto',detail=$('#responseDetail')?.value||'balanced',style=$('#responseStyle')?.value||'clear',retrievalMode=$('#retrievalMode')?.value||'automatic';const labels={ar:'أجب باللغة العربية.',en:'Answer in English.',auto:'استخدم لغة السؤال.'};const details={brief:'اجعل الإجابة مختصرة.',balanced:'وازن بين الوضوح والتفصيل.',detailed:'قدّم إجابة مفصلة ومنظمة.'};const styles={clear:'استخدم أسلوباً واضحاً ومباشراً.',academic:'استخدم أسلوباً أكاديمياً.',technical:'استخدم أسلوباً تقنياً دقيقاً.'};const prompt='[تفضيلات المستخدم: '+labels[language]+' '+details[detail]+' '+styles[style]+']\n\n'+q;activeConversationId=activeConversationId||localStorage.getItem('yemen_ai_session')||('chat-'+Date.now());localStorage.setItem('yemen_ai_session',activeConversationId);$('#chatWelcome').hidden=true;m.hidden=false;m.insertAdjacentHTML('beforeend','<article class="message user"><div class="message-content">'+esc(q)+'</div></article><article class="message assistant" id="pending"><div class="message-content">جارٍ إعداد الرد...</div></article>');$('#message').value='';$('#message').style.height='auto';$('#sendMessage').disabled=true;try{const d=await api('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:prompt,session_id:activeConversationId,document_id:null,retrieval_mode:retrievalMode})});$('#pending')?.remove();const sources=d.sources?.length?'<div class="message-sources">'+d.sources.map(s=>{const idx=window.__yaiSources.push(s)-1;const extLink=(s.url&&/^https?:\/\//i.test(s.url))?' <a class="msg-link" href="'+esc(s.url)+'" target="_blank" rel="noopener noreferrer" title="فتح الرابط الخارجي">↗</a>':'';return '<button type="button" class="source-chip-btn" data-source-idx="'+idx+'">'+esc(s.title||s.source||'مصدر')+(s.page?' · ص '+esc(s.page):'')+'</button>'+extLink}).join('')+'</div>':'';m.insertAdjacentHTML('beforeend','<article class="message assistant"><div class="message-content">'+formatRichMessage(d.reply||d.detail||'لم يصل رد نصي.')+'</div>'+sources+'<div class="msg-actions"><button type="button" class="msg-copy-btn" data-copy-reply>نسخ الرد</button></div></article>');const day=new Date().toISOString().slice(0,10),key='yai_usage_'+(document.body.dataset.authenticated==='true'?'account':'guest');let usage={day,count:0};try{usage=JSON.parse(localStorage.getItem(key)||'{}')}catch{}if(usage.day!==day)usage={day,count:0};usage.count=(usage.count||0)+1;localStorage.setItem(key,JSON.stringify(usage));updatePublicQuota(usage.count,document.body.dataset.authenticated==='true'?30:8);if(d.usage?.daily_limit)text('chatStatus','الحد المجاني اليومي: '+d.usage.daily_limit+' رسالة');if(refreshPublicConversationList)await refreshPublicConversationList();}catch(x){const p=$('#pending .message-content');if(p)p.textContent=x.message;else m.insertAdjacentHTML('beforeend','<article class="message assistant error"><div class="message-content">'+esc(x.message)+'</div></article>')}finally{$('#sendMessage').disabled=false;$('#message').focus();$('#chatScrollArea')?.scrollTo({top:$('#chatScrollArea').scrollHeight,behavior:'smooth'})}});
$('#message')?.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();$('#chatForm')?.requestSubmit()}});
$('#message')?.addEventListener('input',e=>{e.target.style.height='auto';e.target.style.height=Math.min(e.target.scrollHeight,180)+'px'});
$('#fileUpload')?.addEventListener('change',async e=>{if(document.body.dataset.authenticated!=='true'){e.target.value='';openAuthModal('register');toast('أنشئ حساباً مجانياً أولاً لإرفاق المستندات');return}const f=e.target.files[0];if(!f)return;const fd=new FormData();fd.append('file',f);try{const d=await api('/api/chat/documents',{method:'POST',body:fd});const active=$('#activeDoc');if(active){active.hidden=false;text('activeDoc',d.filename+' · '+(d.pages||'—')+' صفحة')}toast('تم رفع المستند وقراءته')}catch(x){toast(x.message)}});
async function student(){await me();try{const d=await api('/api/chat/documents');const docs=d.documents||[];render('studentDocs',docs,x=>'<div class="list-row"><span>'+esc(x.filename||x.name||'مستند')+'</span><span class="status">متاح للتحليل</span></div>');}catch(e){render('studentDocs',[]);toast(e.message)}try{const d=await api('/api/conversations/default');text('studentConversation',d.messages?.length||0)}catch{text('studentConversation','—')}try{const c=await api('/api/study/courses');const el=$('#studentCourses');if(el)render('studentCourses',c.courses||[],x=>'<div class="list-row"><div><b>'+esc(x.title)+'</b><div class="muted">'+esc(x.subject)+'</div></div><span class="status">مادة منشورة</span></div>')}catch{render('studentCourses',[])}}
async function loadDatasets(){try{const d=await api('/api/datasets');render('datasets',d,x=>'<div class="list-row"><div><b>'+esc(x.name)+'</b><div class="muted">'+esc(x.description||x.filename||'')+'</div></div><div><button class="btn-secondary" data-ingest="'+x.id+'">فهرسة</button> <button class="btn-secondary" data-train="'+x.id+'">تدريب</button></div></div>')}catch(e){render('datasets',[]);toast(e.message)}}
async function knowledge(){await me();await loadDatasets();try{const d=await api('/api/training/status');text('trainingStatus',JSON.stringify(d))}catch(x){text('trainingStatus','غير متاح: '+x.message)}
$('#newDatasetForm')?.addEventListener('submit',async e=>{e.preventDefault();const n=$('#datasetName').value.trim(),d=$('#datasetDescription').value.trim();try{await api('/api/datasets?name='+encodeURIComponent(n)+'&description='+encodeURIComponent(d),{method:'POST'});toast('تم إنشاء مجموعة البيانات');e.target.reset();loadDatasets()}catch(x){toast(x.message)}});
$('#datasetUploadForm')?.addEventListener('submit',async e=>{e.preventDefault();const fd=new FormData(e.target);try{await api('/api/datasets/upload',{method:'POST',body:fd});toast('تم رفع الملف');e.target.reset();loadDatasets()}catch(x){toast(x.message)}});
}
async function administration(){await me();
const loadUsers=async()=>{const d=await api('/api/users');render('users',d,x=>'<tr><td>'+esc(x.username)+'</td><td>'+esc(x.role)+'</td><td><select data-role-select="'+x.id+'"><option value="user" '+(x.role==='user'?'selected':'')+'>مستخدم</option><option value="trainer" '+(x.role==='trainer'?'selected':'')+'>مدرب</option><option value="developer" '+(x.role==='developer'?'selected':'')+'>مطور</option><option value="admin" '+(x.role==='admin'?'selected':'')+'>مدير</option></select> <button class="btn-secondary" data-save-role="'+x.id+'">حفظ</button> <button class="btn-secondary" data-delete-user="'+x.id+'">حذف</button></td></tr>');text('userCount',d.length);text('adminUsersCount',d.length)};
const loadAdminData=async()=>{try{const d=await api('/api/dashboard');const s=d.stats||{};text('adminDatasetCount',s.datasets??'—');text('adminActivityCount',(d.recent||[]).length);text('adminHealth','متصل');}catch(e){text('adminHealth','تعذر التحميل');}
try{const d=await api('/api/datasets');render('adminDatasets',d,x=>'<div class="list-row"><div><b>'+esc(x.name)+'</b><div class="muted">'+esc(x.filename||x.description||'بدون ملف')+'</div></div><div><button class="btn-secondary" data-ingest="'+x.id+'">فهرسة</button> <button class="btn-secondary" data-train="'+x.id+'">تدريب RAG</button></div></div>');}catch(e){render('adminDatasets',[])}
try{const d=await api('/api/knowledge');render('adminKnowledge',d,x=>'<div class="list-row"><div><b>'+esc(x.title)+'</b><div class="muted">'+esc(x.source||'')+'</div></div><button class="btn-secondary" data-delete-knowledge="'+x.id+'">حذف</button></div>')}catch(e){render('adminKnowledge',[])}
try{const d=await api('/api/activities');render('adminActivities',d,x=>'<div class="list-row"><div><b>'+esc(x.action)+'</b><div class="muted">'+esc(x.portal)+' · '+esc(x.details||'')+'</div></div><small>'+esc(x.created_at||'')+'</small></div>')}catch(e){render('adminActivities',[])}
try{const d=await api('/api/system/events');render('adminEvents',d,x=>'<div class="list-row"><div><b>'+esc(x.event)+'</b><div class="muted">'+esc(x.level)+' · '+esc(x.details||'')+'</div></div><small>'+esc(x.created_at||'')+'</small></div>')}catch(e){render('adminEvents',[])}
try{const d=await api('/api/settings');const items=d.items||[];const el=$('#adminSettings');if(el)el.innerHTML=items.length?items.map(x=>'<div class="list-row"><label>'+esc(x.key)+'<input data-setting-key="'+esc(x.key)+'" value="'+esc(typeof x.value==='string'?x.value:JSON.stringify(x.value))+'"></label><button class="btn-secondary" data-save-setting="'+esc(x.key)+'">حفظ</button></div>').join(''):'<p class="muted">لا توجد إعدادات مخصصة محفوظة حتى الآن. يمكن إنشاء إعداد جديد من النموذج.</p>';}catch(e){text('settingsError',e.message)}
try{const d=await api('/api/models/config');const c=d.config||{};const p=$('#adminProvider'),m=$('#adminModel'),u=$('#adminBaseUrl');if(p)p.value=c.provider||'echo';if(m)m.value=c.model||'';if(u)u.value=c.base_url||'';text('adminModelRuntime',d.runtime?.status||d.runtime?.provider||'تم جلب حالة المحرك');}catch(e){text('adminModelRuntime','غير متاح: '+e.message)}
try{const d=await api('/api/training/status');text('adminTrainingStatus',JSON.stringify(d,null,2));}catch(e){text('adminTrainingStatus','غير متاح: '+e.message)}
try{const d=await api('/api/study/courses');render('adminCourses',d.courses||[],x=>'<div class="list-row"><div><b>'+esc(x.title)+'</b><div class="muted">'+esc(x.subject)+' · '+esc(x.uploader||'')+'</div></div><span class="status">منشور</span></div>')}catch(e){render('adminCourses',[])}
};
await loadUsers();await loadAdminData();
$('#newUserForm')?.addEventListener('submit',async e=>{e.preventDefault();try{await api('/api/users',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:$('#newUsername').value.trim(),password:$('#newPassword').value,role:$('#newRole').value})});toast('تم إنشاء الحساب ويمكنه الدخول الآن');e.target.reset();loadUsers()}catch(x){toast(x.message)}});
$('#users')?.addEventListener('click',async e=>{const save=e.target.closest('[data-save-role]'),del=e.target.closest('[data-delete-user]');if(save){const id=save.dataset.saveRole,role=$('[data-role-select="'+id+'"]').value;try{await api('/api/users/'+id+'/role',{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({role})});toast('تم تحديث الدور');loadUsers()}catch(x){toast(x.message)}}if(del){if(!confirm('حذف هذا الحساب نهائياً؟'))return;try{await api('/api/users/'+del.dataset.deleteUser,{method:'DELETE'});toast('تم حذف الحساب');loadUsers()}catch(x){toast(x.message)}}});
$('#newSettingForm')?.addEventListener('submit',async e=>{e.preventDefault();try{const key=$('#newSettingKey').value.trim(),raw=$('#newSettingValue').value;let value;try{value=JSON.parse(raw)}catch{value=raw}await api('/api/settings/'+encodeURIComponent(key),{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({value})});toast('تم حفظ الإعداد');e.target.reset();loadAdminData()}catch(x){toast(x.message)}});
$('#adminSettings')?.addEventListener('click',async e=>{const b=e.target.closest('[data-save-setting]');if(!b)return;const key=b.dataset.saveSetting,input=$('[data-setting-key="'+key+'"]');let value=input.value;try{value=JSON.parse(value)}catch{}try{await api('/api/settings/'+encodeURIComponent(key),{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({value})});toast('تم تحديث الإعداد')}catch(x){toast(x.message)}});
$('#newKnowledgeForm')?.addEventListener('submit',async e=>{e.preventDefault();try{await api('/api/knowledge',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:$('#knowledgeTitle').value,content:$('#knowledgeContent').value,source:$('#knowledgeSource').value||'admin_manual'})});toast('تمت إضافة المعرفة وفهرستها');e.target.reset();loadAdminData()}catch(x){toast(x.message)}});
$('#newCourseForm')?.addEventListener('submit',async e=>{e.preventDefault();try{await api('/api/study/courses',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({subject:$('#courseSubject').value.trim(),title:$('#courseTitle').value.trim(),content:$('#courseContent').value.trim()})});toast('تم نشر المادة وإضافتها إلى قاعدة المعرفة');e.target.reset();loadAdminData()}catch(x){toast(x.message)}});
$('#adminKnowledge')?.addEventListener('click',async e=>{const b=e.target.closest('[data-delete-knowledge]');if(!b||!confirm('حذف عنصر المعرفة وإزالة مقاطعه من الفهرس؟'))return;try{await api('/api/knowledge/'+b.dataset.deleteKnowledge,{method:'DELETE'});toast('تم الحذف');loadAdminData()}catch(x){toast(x.message)}});
$('#adminModelForm')?.addEventListener('submit',async e=>{e.preventDefault();try{const d=await api('/api/models/config',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({provider:$('#adminProvider').value,model:$('#adminModel').value.trim(),base_url:$('#adminBaseUrl').value.trim()})});text('adminModelRuntime',d.runtime?.status||d.message||'تم تطبيق الإعداد');toast('تم تطبيق إعداد مزود الذكاء الاصطناعي')}catch(x){toast(x.message)}});
$('#refreshAdmin')?.addEventListener('click',()=>{loadUsers();loadAdminData()});
}async function operations(){await me();try{const h=await api('/api/health');text('apiHealth',h.status||'غير معروف');text('version',h.version||'—')}catch{text('apiHealth','غير متاح')}try{const rt=await api('/api/admin/runtime');const envLabel=rt.cpu_percent!=null||rt.memory_mb!=null?((rt.cpu_percent!=null?rt.cpu_percent+'% CPU':'')+(rt.memory_mb!=null?' · '+rt.memory_mb+' MB':'')):((rt.environment||'—')+' · Py '+(rt.python_version||'—'));text('runtimeEnv',envLabel);text('runtimeBuild',(rt.build_id||'—')+(rt.process_id?' · PID '+rt.process_id:''));if(rt.version)text('version',rt.version)}catch{text('runtimeEnv','غير متاح');text('runtimeBuild','—')}try{const d=await api('/api/models/config');const c=d.config||{};text('modelConfig',JSON.stringify({provider:c.provider||'—',model:c.model||'—',base_url:c.base_url||'—'},null,2))}catch{text('modelConfig','غير متاح')}try{const g=await api('/api/graph/overview');text('graphStats',JSON.stringify(g))}catch{text('graphStats','غير متاح')}try{const a=await api('/api/system/events');render('systemEvents',a,x=>'<div class="list-row">'+esc(x.event||x.action||JSON.stringify(x))+'</div>')}catch{render('systemEvents',[])}
const loadDevKeys=async()=>{try{const d=await api('/api/v1/developer/keys');const items=Array.isArray(d)?d:(d.keys||d.items||[]);render('devKeysList',items,k=>{const kid=k.id??k.key_id??k.name;const status=k.active===false?'معطل':'نشط';return '<div class="list-row"><div><b>'+esc(k.name||'مفتاح API')+'</b><div class="muted">'+esc(k.prefix||k.key_prefix||('ID #'+kid))+' · '+esc(k.created_at||'')+'</div></div><div style="display:flex;align-items:center;gap:8px"><span class="status">'+esc(status)+'</span><button class="btn-secondary" type="button" data-delete-dev-key="'+esc(kid)+'">حذف</button></div></div>'})}catch{render('devKeysList',[])}};
await loadDevKeys();
$('#devKeyForm')?.addEventListener('submit',async e=>{e.preventDefault();const name=$('#devKeyName')?.value.trim();if(!name)return;const btn=e.target.querySelector('button[type=submit]');if(btn)btn.disabled=true;try{const d=await api('/api/v1/developer/keys',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name})});const rawKey=d.key||d.api_key||d.token||d.secret;const box=$('#devKeyCreated');if(box&&rawKey){box.hidden=false;box.innerHTML='<div><strong>تم إنشاء المفتاح (احفظه الآن):</strong><div class="dev-key-code">'+esc(rawKey)+'</div></div><button class="btn-secondary" type="button" id="copyDevKeyBtn">نسخ</button>';$('#copyDevKeyBtn')?.addEventListener('click',()=>{navigator.clipboard?.writeText(rawKey);toast('تم نسخ المفتاح')})}toast(d.message||'تم إنشاء مفتاح API');e.target.reset();await loadDevKeys()}catch(x){toast(x.message)}finally{if(btn)btn.disabled=false}});
$('#devKeysList')?.addEventListener('click',async e=>{const del=e.target.closest('[data-delete-dev-key]');if(!del)return;if(!confirm('حذف مفتاح API هذا نهائياً؟'))return;try{await api('/api/v1/developer/keys/'+encodeURIComponent(del.dataset.deleteDevKey),{method:'DELETE'});toast('تم حذف المفتاح');await loadDevKeys()}catch(x){toast(x.message)}});
$('#rebuildIndex')?.addEventListener('click',async()=>{if(!confirm('تأكيد إعادة بناء فهرس المعرفة؟ قد تستغرق العملية بعض الوقت.'))return;const b=$('#rebuildIndex');b.disabled=true;try{const d=await api('/api/intelligence/rebuild-index',{method:'POST'});toast(d.message||'تم إرسال طلب إعادة البناء')}catch(x){toast(x.message)}finally{b.disabled=false}})}
document.addEventListener('click',async e=>{const ingest=e.target.closest('[data-ingest]'),train=e.target.closest('[data-train]');if(ingest){ingest.disabled=true;try{await api('/api/datasets/'+ingest.dataset.ingest+'/ingest',{method:'POST'});toast('بدأت عملية الفهرسة')}catch(x){toast(x.message)}finally{ingest.disabled=false}}if(train){train.disabled=true;try{const d=await api('/api/training/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({dataset_id:Number(train.dataset.train)})});toast(d.message||'بدأ التدريب')}catch(x){toast(x.message)}finally{train.disabled=false}}});
function openAuthModal(mode='register'){const modal=$('#authModal');if(!modal)return;modal.hidden=false;setAuthMode(mode)}
function closeAuthModal(){const modal=$('#authModal');if(modal)modal.hidden=true}
function setAuthMode(mode){$$('[data-auth-mode]').forEach(b=>b.classList.toggle('active',b.dataset.authMode===mode));const reg=$('#registerForm'),log=$('#loginForm');if(reg)reg.hidden=mode!=='register';if(log)log.hidden=mode!=='login';text('authTitle',mode==='register'?'إنشاء حساب مجاني':'تسجيل الدخول')}
function updatePublicQuota(count,limit){text('usageCount',count+' / '+limit);text('usageText',document.body.dataset.authenticated==='true'?'رسائل مجانية للحساب يومياً':'رسائل مجانية للزائر يومياً');const fill=$('#quotaFill');if(fill)fill.style.width=Math.min(100,(count/limit)*100)+'%'}
async function initAssistant(){
const user=await me();
document.body.dataset.authenticated=user?'true':'false';
const open=$('#openAuth'),logout=$('#logoutBtn');
if(open)open.hidden=!!user;
if(logout)logout.hidden=!user;
if(user)text('accountLabel',user.username);else text('accountLabel','زائر');
const day=new Date().toISOString().slice(0,10),key='yai_usage_'+(user?'account':'guest');
let usage={day,count:0};try{usage=JSON.parse(localStorage.getItem(key)||'{}')}catch{}
if(usage.day!==day)usage={day,count:0};
updatePublicQuota(usage.count||0,user?30:8);
const savedSettings={language:'auto',detail:'balanced',style:'clear'};
for(const [name,fallback] of Object.entries(savedSettings)){const value=localStorage.getItem('yai_chat_'+name)||fallback;const el=$('#response'+name[0].toUpperCase()+name.slice(1));if(el)el.value=value}
['language','detail','style'].forEach(name=>{const el=$('#response'+name[0].toUpperCase()+name.slice(1));el?.addEventListener('change',()=>localStorage.setItem('yai_chat_'+name,el.value))});
$('#openAuth')?.addEventListener('click',()=>openAuthModal('login'));
$$('[data-close-auth]').forEach(b=>b.addEventListener('click',closeAuthModal));
$$('[data-auth-mode]').forEach(b=>b.addEventListener('click',()=>setAuthMode(b.dataset.authMode)));
$('#registerForm')?.addEventListener('submit',async e=>{e.preventDefault();const b=e.target.querySelector('button[type=submit]');b.disabled=true;text('registerStatus','جارٍ إنشاء الحساب...');try{const d=await api('/api/auth/register',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:$('#registerUsername').value.trim(),password:$('#registerPassword').value})});if(d.access_token)localStorage.setItem('yemen_ai_token',d.access_token);closeAuthModal();toast('تم إنشاء حسابك المجاني وحفظ محادثاتك');location.reload()}catch(x){text('registerStatus',x.message)}finally{b.disabled=false}});
const closeSidebar=()=>{document.body.classList.remove('menu-open');$('#menuToggle')?.setAttribute('aria-expanded','false')};
$('#sidebarClose')?.addEventListener('click',closeSidebar);
$('#sidebarBackdrop')?.addEventListener('click',closeSidebar);
document.addEventListener('keydown',e=>{if(e.key==='Escape'){closeSidebar();$('#settingsPanel').hidden=true;closeAuthModal()}});
$('#openSettings')?.addEventListener('click',()=>{$('#settingsPanel').hidden=!$('#settingsPanel').hidden;closeSidebar()});
$('#settingsClose')?.addEventListener('click',()=>$('#settingsPanel').hidden=true);
const newId=()=> 'chat-'+Date.now()+'-'+Math.random().toString(36).slice(2,8);
const messages=$('#messages'),welcome=$('#chatWelcome');
const cleanPrompt=value=>String(value||'').replace(/^\[تفضيلات المستخدم:[\s\S]*?\]\n\n/,'');
const drawMessage=(role,content)=>{const kind=role==='user'?'user':'assistant';messages.insertAdjacentHTML('beforeend','<article class="message '+kind+'"><div class="message-content">'+esc(cleanPrompt(content))+'</div></article>')};
const showEmpty=()=>{messages.innerHTML='';messages.hidden=true;welcome.hidden=false};
const showConversation=items=>{messages.innerHTML='';for(const item of items||[])drawMessage(item.role,item.content);messages.hidden=!(items&&items.length);welcome.hidden=!!(items&&items.length);$('#chatScrollArea')?.scrollTo({top:$('#chatScrollArea').scrollHeight})};
let historyItems=[];
const renderHistory=()=>{const list=$('#conversationList');if(!list)return;const term=($('#conversationSearch')?.value||'').trim().toLowerCase();const visible=historyItems.filter(item=>(item.title||'').toLowerCase().includes(term));list.innerHTML=visible.length?visible.map(item=>'<div class="conversation-row '+(item.id===activeConversationId?'active':'')+'"><button type="button" class="conversation-open" data-open-session="'+esc(item.id)+'"><span>'+esc(item.title||'محادثة جديدة')+'</span><small>'+item.message_count+'</small></button><button type="button" class="conversation-delete" data-delete-session="'+esc(item.id)+'" aria-label="حذف المحادثة">×</button></div>').join(''):'<p class="conversation-empty">'+(term?'لا توجد نتائج مطابقة.':'ستظهر محادثاتك السابقة هنا.')+'</p>'};
refreshPublicConversationList=async()=>{try{const d=await api('/api/conversations');historyItems=d.conversations||[];renderHistory()}catch{historyItems=[];renderHistory()}};
const loadConversation=async id=>{activeConversationId=id;localStorage.setItem('yemen_ai_session',id);closeSidebar();try{const items=await api('/api/conversations/'+encodeURIComponent(id));showConversation(items);renderHistory()}catch(e){toast(e.message)}};
$('#conversationList')?.addEventListener('click',async e=>{const remove=e.target.closest('[data-delete-session]');if(remove){e.stopPropagation();const id=remove.dataset.deleteSession;if(!confirm('حذف هذه المحادثة نهائياً؟'))return;try{await api('/api/conversations/'+encodeURIComponent(id),{method:'DELETE'});historyItems=historyItems.filter(x=>x.id!==id);if(activeConversationId===id){activeConversationId=newId();localStorage.setItem('yemen_ai_session',activeConversationId);showEmpty()}renderHistory();toast('تم حذف المحادثة')}catch(x){toast(x.message)}return}const openItem=e.target.closest('[data-open-session]');if(openItem)await loadConversation(openItem.dataset.openSession)});
$('#conversationSearch')?.addEventListener('input',renderHistory);
$('#newConversation')?.addEventListener('click',()=>{activeConversationId=newId();localStorage.setItem('yemen_ai_session',activeConversationId);showEmpty();closeSidebar();$('#message').focus();renderHistory()});
$$('[data-prompt]').forEach(b=>b.addEventListener('click',()=>{$('#message').value=b.dataset.prompt;$('#message').focus()}));
$('#chatStatus').textContent=user?'الحساب المجاني: 30 رسالة يومياً':'الزائر: 8 رسائل يومياً';
await refreshPublicConversationList();
const current=localStorage.getItem('yemen_ai_session');
if(current&&historyItems.some(x=>x.id===current)){activeConversationId=current;await loadConversation(current)}else{activeConversationId=newId();localStorage.setItem('yemen_ai_session',activeConversationId);showEmpty();renderHistory()}
}
const p=document.body.dataset.page;
function initNotifications(){
  const bell=$('#notifBell'),drawer=$('#notifDrawer'),badge=$('#notifBadge'),list=$('#notifList'),closeBtn=$('#notifDrawerClose'),readAllBtn=$('#notifReadAllBtn');
  if(!bell||!drawer)return;
  let items=[],pollTimer=null,es=null;
  const renderNotifs=()=>{
    const unread=items.filter(n=>!n.read&&!n.is_read).length;
    if(badge){badge.textContent=unread>99?'99+':String(unread);badge.hidden=unread===0}
    if(!list)return;
    list.innerHTML=items.length?items.map(n=>{
      const nid=n.id??n.notification_id;
      const isRead=Boolean(n.read||n.is_read);
      return '<div class="notif-item '+(isRead?'':'unread')+'">'
        +'<div class="notif-item-head"><strong>'+esc(n.title||n.type||'إشعار')+'</strong>'+(isRead?'':'<button class="btn-secondary notif-mark-btn" type="button" data-notif-read="'+esc(nid)+'">تحديد كمقروء</button>')+'</div>'
        +'<div class="notif-item-body">'+esc(n.message||n.body||n.detail||'')+'</div>'
        +'<div class="notif-item-foot"><span>'+esc(n.created_at||'')+'</span><span>'+(isRead?'مقروء':'جديد')+'</span></div>'
        +'</div>';
    }).join(''):'<div class="empty">لا توجد إشعارات حالياً.</div>';
  };
  const loadNotifs=async()=>{
    try{
      const d=await api('/api/v1/notifications');
      items=Array.isArray(d)?d:(d.notifications||d.items||[]);
      renderNotifs();
    }catch{renderNotifs()}
  };
  const startPolling=()=>{if(!pollTimer)pollTimer=setInterval(loadNotifs,30000)};
  const connectStream=()=>{
    if(!window.EventSource){startPolling();return}
    try{
      es=new EventSource('/api/v1/notifications/stream');
      const onData=ev=>{try{const n=JSON.parse(ev.data);if(n&&typeof n==='object'){if(Array.isArray(n.notifications||n.items))items=n.notifications||n.items;else items=[n,...items.filter(x=>(x.id??x.notification_id)!==(n.id??n.notification_id))];renderNotifs()}else loadNotifs()}catch{loadNotifs()}};
      es.onmessage=onData;
      es.addEventListener('notification',onData);
      es.onerror=()=>{es?.close();es=null;startPolling()};
    }catch{startPolling()}
  };
  bell.addEventListener('click',()=>{
    const opening=drawer.hidden;
    drawer.hidden=!opening;
    bell.setAttribute('aria-expanded',String(opening));
    if(opening)loadNotifs();
  });
  closeBtn?.addEventListener('click',()=>{drawer.hidden=true;bell.setAttribute('aria-expanded','false')});
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!drawer.hidden){drawer.hidden=true;bell.setAttribute('aria-expanded','false')}});
  readAllBtn?.addEventListener('click',async()=>{
    try{await api('/api/v1/notifications/read-all',{method:'POST'});items=items.map(n=>({...n,read:true,is_read:true}));renderNotifs();toast('تم تحديد جميع الإشعارات كمقروءة')}catch(x){toast(x.message)}
  });
  list?.addEventListener('click',async e=>{
    const btn=e.target.closest('[data-notif-read]');
    if(!btn)return;
    const id=btn.dataset.notifRead;
    try{await api('/api/v1/notifications/'+encodeURIComponent(id)+'/read',{method:'PATCH'});items=items.map(n=>(String(n.id??n.notification_id)===String(id)?{...n,read:true,is_read:true}:n));renderNotifs()}catch(x){toast(x.message)}
  });
  loadNotifs();
  connectStream();
}
function initExportChat(){
  const btn=$('#exportChatBtn'),fmtEl=$('#exportFormat'),qrModal=$('#exportQrModal'),qrImg=$('#exportQrImg'),qrDl=$('#exportQrDownload'),qrClose=$('#exportQrClose'),qrBackdrop=$('#exportQrBackdrop');
  if(!btn)return;
  let activeQrUrl=null;
  const closeQr=()=>{if(qrModal)qrModal.hidden=true;if(activeQrUrl){URL.revokeObjectURL(activeQrUrl);activeQrUrl=null}};
  qrClose?.addEventListener('click',closeQr);
  qrBackdrop?.addEventListener('click',closeQr);
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&qrModal&&!qrModal.hidden)closeQr()});
  btn.addEventListener('click',async()=>{
    const fmt=fmtEl?.value||'docx';
    const msgEls=$$('#messages .message');
    const content=msgEls.map(el=>{const who=el.classList.contains('user')?'المستخدم':'Yemen AI';return who+': '+(el.querySelector('.message-content')?.innerText||el.innerText||'').trim()}).filter(Boolean).join('\n\n');
    if(!content){toast('لا توجد رسائل لتصديرها');return}
    const orig=btn.textContent;btn.disabled=true;btn.textContent='...';
    try{
      const r=await fetch('/api/export/content',{method:'POST',headers:{'Content-Type':'application/json'},credentials:'same-origin',body:JSON.stringify({format:fmt,title:'Yemen AI — سجل المحادثة',content})});
      if(!r.ok){let d={};try{d=await r.json()}catch{}throw Error(d.detail||d.message||'فشل التصدير')}
      const blob=await r.blob();
      const url=URL.createObjectURL(blob);
      if(fmt==='qr'&&qrModal&&qrImg){
        if(activeQrUrl)URL.revokeObjectURL(activeQrUrl);
        activeQrUrl=url;
        qrImg.src=url;
        if(qrDl)qrDl.href=url;
        qrModal.hidden=false;
        toast('تم إنشاء رمز QR');
      }else{
        const a=document.createElement('a');
        a.href=url;a.download='yemen-ai-export.'+(fmt==='qr'?'png':fmt);
        document.body.appendChild(a);a.click();a.remove();
        URL.revokeObjectURL(url);
        toast('تم تصدير المحادثة ('+fmt.toUpperCase()+')');
      }
    }catch(x){toast(x.message)}finally{btn.disabled=false;btn.textContent=orig}
  });
}
initNotifications();
initExportChat();
if(p==='student')student();if(p==='knowledge')knowledge();if(p==='administration')administration();if(p==='operations')operations();if(p==='assistant')initAssistant();
})();