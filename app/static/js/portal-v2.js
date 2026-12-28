(() => {
  'use strict';

  // ---------------------------------------------------------------------------
  // Core DOM, Escaping, URL & API Helpers
  // ---------------------------------------------------------------------------
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const safeHref = (u) => {
    const raw = String(u ?? '').trim();
    if (/^https?:\/\//i.test(raw)) return raw;
    if (raw.startsWith('/') && !raw.startsWith('//')) return raw;
    return null;
  };
  const api = async (url, opts = {}) => {
    const res = await fetch(url, { credentials: 'same-origin', ...opts });
    let data = {};
    try { data = await res.json(); } catch {}
    if (!res.ok) throw new Error(data.detail || data.message || 'تعذر تنفيذ الطلب');
    return data;
  };
  const getLang = () => (document.documentElement.lang === 'en' ? 'en' : 'ar');
  const isEn = () => getLang() === 'en';
  const t = (ar, en) => (isEn() ? en : ar);
  const text = (id, val) => { const el = $('#' + id); if (el) el.textContent = val; };
  const render = (id, items, fn, emptyMsg) => {
    const el = $('#' + id);
    if (!el) return;
    const list = Array.isArray(items) ? items : [];
    const isTable = el.tagName === 'TBODY';
    if (list.length) { el.innerHTML = list.map(fn).join(''); return; }
    const msg = emptyMsg || t('لا توجد بيانات متاحة حالياً من الخادم.', 'No data available from the server right now.');
    el.innerHTML = isTable ? `<tr><td colspan="10" class="empty">${esc(msg)}</td></tr>` : `<div class="empty">${esc(msg)}</div>`;
  };
  const formatDate = (iso, opts = {}) => {
    if (!iso) return '—';
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return String(iso);
    try { return new Intl.DateTimeFormat(isEn() ? 'en-US' : 'ar-YE', { year: 'numeric', month: 'short', day: 'numeric', ...opts }).format(d); } catch { return String(iso); }
  };
  const copyText = async (val, okMsg) => {
    const str = String(val ?? '');
    if (!str) return false;
    try {
      await navigator.clipboard.writeText(str);
      toast(okMsg || t('تم النسخ إلى الحافظة', 'Copied to clipboard'), 'success');
      return true;
    } catch {
      toast(t('تعذر النسخ التلقائي', 'Unable to copy automatically'), 'warn');
      return false;
    }
  };

  // ---------------------------------------------------------------------------
  // Toast Notifications (info | success | warn | error)
  // ---------------------------------------------------------------------------
  const toast = (msg, kind = 'info') => {
    const level = ['info', 'success', 'warn', 'error'].includes(kind) ? kind : 'info';
    let host = $('#toastHost');
    if (!host) {
      host = document.createElement('div');
      host.id = 'toastHost';
      host.className = 'toast-host';
      host.setAttribute('aria-live', 'polite');
      document.body.append(host);
    }
    const el = document.createElement('div');
    el.className = `toast toast-${level}`;
    el.setAttribute('role', level === 'error' ? 'alert' : 'status');
    el.textContent = String(msg ?? '');
    host.append(el);
    window.setTimeout(() => { el.classList.add('toast-leaving'); window.setTimeout(() => el.remove(), 220); }, level === 'error' ? 4800 : 3500);
  };

  // ---------------------------------------------------------------------------
  // Accessible Confirm Dialog (<dialog id="confirmDialog"> + window.confirm fallback)
  // ---------------------------------------------------------------------------
  let confirmResolver = null;
  const finishConfirm = (result) => {
    const dlg = $('#confirmDialog');
    if (dlg && dlg.open) { try { dlg.close(result ? 'confirm' : 'cancel'); } catch { dlg.open = false; } }
    if (confirmResolver) { const fn = confirmResolver; confirmResolver = null; fn(Boolean(result)); }
  };
  const bindConfirmDialogOnce = () => {
    const dlg = $('#confirmDialog');
    if (!dlg || dlg.dataset.yaiBound) return;
    dlg.dataset.yaiBound = '1';
    dlg.addEventListener('cancel', (e) => { e.preventDefault(); finishConfirm(false); });
    dlg.addEventListener('close', () => {
      if (confirmResolver) { const fn = confirmResolver; confirmResolver = null; fn(dlg.returnValue === 'confirm'); }
    });
    dlg.addEventListener('click', (e) => {
      if (e.target === dlg) finishConfirm(false);
      if (e.target.closest('#confirmOkBtn, [data-confirm-ok]')) { e.preventDefault(); finishConfirm(true); }
      if (e.target.closest('#confirmCancelBtn, [data-confirm-cancel]')) { e.preventDefault(); finishConfirm(false); }
    });
  };
  const confirmAction = (title, message, confirmLabel) => {
    const dlg = $('#confirmDialog');
    if (!dlg || typeof dlg.showModal !== 'function') return Promise.resolve(window.confirm(`${title}\n\n${message}`));
    bindConfirmDialogOnce();
    const titleEl = $('#confirmTitle', dlg) || $('[data-confirm-title]', dlg) || $('h2, h3', dlg);
    const msgEl = $('#confirmMessage', dlg) || $('[data-confirm-message]', dlg) || $('p', dlg);
    const okBtn = $('#confirmOkBtn', dlg) || $('[data-confirm-ok]', dlg);
    const cancelBtn = $('#confirmCancelBtn', dlg) || $('[data-confirm-cancel]', dlg);
    if (titleEl) titleEl.textContent = title || t('تأكيد الإجراء', 'Confirm action');
    if (msgEl) msgEl.textContent = message || '';
    if (okBtn) okBtn.textContent = confirmLabel || t('تأكيد', 'Confirm');
    if (cancelBtn) cancelBtn.textContent = t('إلغاء', 'Cancel');
    if (confirmResolver) finishConfirm(false);
    return new Promise((resolve) => {
      confirmResolver = resolve;
      dlg.returnValue = 'cancel';
      dlg.showModal();
      (cancelBtn || okBtn)?.focus();
    });
  };

  // ---------------------------------------------------------------------------
  // Light-First Theme & Bilingual AR/EN + RTL/LTR
  // ---------------------------------------------------------------------------
  const applyTheme = (theme) => {
    const next = theme === 'dark' ? 'dark' : 'light';
    document.documentElement.dataset.theme = next;
    localStorage.setItem('yai_theme', next);
    const btn = $('#themeToggle');
    if (btn) {
      btn.setAttribute('aria-pressed', String(next === 'dark'));
      btn.setAttribute('aria-label', next === 'dark' ? t('التبديل إلى الوضع الفاتح', 'Switch to light theme') : t('التبديل إلى الوضع الداكن', 'Switch to dark theme'));
    }
  };
  applyTheme(localStorage.getItem('yai_theme') || 'light');

  const I18N_MAP = {
    'nav.home': ['الرئيسية', 'Home'], 'nav.assistant': ['المساعد الذكي', 'AI Assistant'],
    'nav.student': ['بوابة الطالب', 'Student Portal'], 'nav.knowledge': ['التدريب والمعرفة', 'Knowledge & Training'],
    'nav.admin': ['مركز الإدارة', 'Administration'], 'nav.operations': ['المطورون والعمليات', 'Operations & Dev'],
    'nav.logout': ['تسجيل الخروج', 'Sign out'], 'nav.login': ['تسجيل الدخول', 'Sign in'],
    'nav.settings': ['الإعدادات', 'Settings'], 'nav.search': ['بحث...', 'Search...'],
    'action.save': ['حفظ', 'Save'], 'action.cancel': ['إلغاء', 'Cancel'], 'action.delete': ['حذف', 'Delete'],
    'action.refresh': ['تحديث', 'Refresh'], 'action.export': ['تصدير', 'Export'], 'action.copy': ['نسخ', 'Copy'],
  };
  function updateTodayDate() {
    const el = $('#todayDate');
    if (!el) return;
    const now = new Date();
    if (el.tagName === 'TIME') el.dateTime = now.toISOString().slice(0, 10);
    try { el.textContent = new Intl.DateTimeFormat(isEn() ? 'en-US' : 'ar-YE', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' }).format(now); }
    catch { el.textContent = now.toLocaleDateString(); }
  }
  const STATIC_AR_EN = {
    'Yemen AI | الدخول المؤسسي': 'Yemen AI | Institutional Sign-In',
    'Yemen AI | بوابة الطالب': 'Yemen AI | Student Portal',
    'Yemen AI | المساعد الذكي': 'Yemen AI | AI Assistant',
    'Yemen AI | بوابة العمليات والتدريب': 'Yemen AI | Operations & Training',
    'Yemen AI | بوابة الإدارة 05': 'Yemen AI | Administration Portal 05',
    'Yemen AI | بوابة المطورين والعمليات': 'Yemen AI | Developer & Operations Portal',
    'الرئيسية': 'Home', 'المساعد': 'Assistant', 'المساعد الذكي': 'AI Assistant',
    'بوابة الطالب': 'Student Portal', 'التدريب والمعرفة': 'Knowledge & Training',
    'بوابة العمليات والتدريب': 'Operations & Training', 'بوابة الإدارة 05': 'Administration Portal',
    'بوابة المطورين والعمليات': 'Developer & Operations', 'المطورون والعمليات': 'Developer & Ops',
    'الإدارة': 'Administration', 'الإدارة والتحكم المؤسسي': 'Institutional Administration',
    'تسجيل الدخول': 'Sign in', 'تسجيل الخروج': 'Sign out', 'دخول': 'Sign in', 'خروج': 'Sign out',
    'إنشاء حساب': 'Create account', 'إنشاء حساب مجاني': 'Create free account', 'حساب مجاني': 'Free account',
    'زائر': 'Guest', 'يمن AI': 'Yemen AI', 'طالب Yemen AI': 'Yemen AI Student',
    'العربية / EN': 'EN / AR', 'تغيير اللغة والاتجاه': 'Switch language and direction',
    'تغيير المظهر': 'Switch theme', 'تبديل المظهر': 'Switch theme',
    'الإشعارات': 'Notifications', 'إغلاق الإشعارات': 'Close notifications', 'تحديد الكل كمقروء': 'Mark all as read',
    'فتح القائمة': 'Open menu', 'إغلاق القائمة': 'Close menu', 'إغلاق القائمة الجانبية': 'Close sidebar',
    'إغلاق': 'Close', 'إلغاء': 'Cancel', 'تأكيد': 'Confirm', 'تأكيد الإجراء': 'Confirm action',
    'حذف': 'Delete', 'تصدير': 'Export', 'إزالة': 'Remove', 'إضافة': 'Add', 'تسجيل': 'Record',
    'بحث سريع': 'Quick search', 'بحث سريع...': 'Quick search...', 'بحث سريع في المنصة': 'Quick platform search',
    'إغلاق البحث': 'Close search', 'نتائج البحث': 'Search results',
    'التنقل الرئيسي': 'Main navigation', 'التنقل السفلي': 'Bottom navigation', 'التنقل السريع': 'Quick navigation',
    'التنقل السريع للجوال': 'Mobile quick navigation', 'جلسة المستخدم': 'User session',
    'أهلاً بك،': 'Welcome,', 'تابع من حيث توقفت': 'Continue where you left off',
    'المحادثات': 'Conversations', 'المحادثات:': 'Conversations:', 'المحادثات السابقة': 'Previous conversations',
    'سجل المحادثات': 'Conversation history', 'قائمة المحادثات': 'Conversations list',
    'فتح قائمة المحادثات': 'Open conversations list', '＋ محادثة جديدة': '＋ New chat',
    'المستندات': 'Documents', 'مستنداتي': 'My documents', 'مكتبتي': 'My library',
    'مكتبة المستندات': 'Document library', 'مكتبة المستندات والتحليلات': 'Document Library & Analytics',
    'المستندات والأبحاث': 'Documents & Research', '＋ إرفاق مستند جديد': '＋ Attach new document',
    'إرفاق مستند': 'Attach document', 'إرفاق ملف': 'Attach file', 'حذف المستند المحدد': 'Delete selected document',
    'عارض المستند': 'Document viewer', 'عرض المستند': 'View document', 'إغلاق عارض المستند': 'Close document viewer',
    'تغيير عرض لوحة المستند': 'Resize document panel', 'مسار المستند': 'Document path',
    'لا يوجد مستند محدد بعد': 'No document selected yet',
    'ارفع مستند PDF أو DOCX لعرضه هنا مع تظليل الاقتباسات تلقائياً': 'Upload a PDF or DOCX to view it here with automatic citation highlighting',
    'الدورات': 'Courses', 'الدورات الحالية': 'Current courses', 'المقررات': 'Courses',
    'المقررات والدورات': 'Courses & Programs', 'المقررات والدورات الدراسية': 'Courses & Study Programs',
    'أدوات الطالب': 'Student tools', 'أدوات التحليل': 'Analysis tools', 'أدوات التحليل وOCR': 'Analysis & OCR Tools',
    'أدوات التحليل وPython': 'Analysis & Python Tools', 'أدوات تحليل المستندات والمعرفة': 'Document & Knowledge Analysis Tools',
    'الإضافات': 'Add-ons', 'الإضافات والوصول السريع': 'Add-ons & Quick Access', 'فتح الإضافات': 'Open add-ons',
    'اقتراحات سريعة': 'Quick suggestions', 'بدء إجراء سريع': 'Start quick action',
    'اسأل عن مستند أو ارفع ملفاً للبدء': 'Ask about a document or upload a file to begin',
    'اسأل عن مستند أو ارفع ملفاً للبدء...': 'Ask about a document or upload a file to begin...',
    'اطرح سؤالاً، حلل مستنداً، أو تابع دراستك': 'Ask a question, analyze a document, or continue studying',
    'قارن بين مستندين': 'Compare two documents', 'لخّص فصلاً': 'Summarize a chapter', 'مراجعة اختبار': 'Quiz review',
    'ابحث في المكتبة...': 'Search library...', 'ابحث في مكتبة المستندات': 'Search document library',
    'ابحث عن مستند، محادثة، أو درس...': 'Search for a document, chat, or lesson...',
    'ابحث عن مستند، محادثة، أو دورة...': 'Search for a document, chat, or course...',
    'بحث في المستندات': 'Search documents', 'تصفية المكتبة': 'Filter library', 'إرسال واستخراج': 'Send & extract',
    'الترحيب': 'Welcome', 'الكل': 'All', 'العنوان': 'Title', 'النوع': 'Type', 'الحالة': 'Status',
    'آخر تحديث': 'Last updated', 'إجراء': 'Action', 'إجراءات': 'Actions',
    'المساعد الذكي والمحادثات': 'AI Assistant & Conversations',
    'بماذا يمكنني مساعدتك؟': 'How can I help you?',
    'اسأل، تعلّم، حلّل، واكتب. ابدأ محادثتك الآن.': 'Ask, learn, analyze, and write. Start your conversation.',
    'اكتب رسالتك أو تحدث إلى Yemen AI...': 'Type your message or speak to Yemen AI...',
    'إرسال الرسالة': 'Send message', 'رسالتك': 'Your message',
    'إجراءات المحادثة': 'Conversation actions', 'إعدادات المحادثة': 'Chat settings', 'إغلاق الإعدادات': 'Close settings',
    'تصدير المحادثة': 'Export conversation', 'صيغة التصدير': 'Export format', 'رمز QR للمحادثة': 'Chat QR Code',
    'ابحث في المحادثات': 'Search conversations', 'ابحث في المحادثات أو المستندات أو الأوامر...': 'Search chats, documents, or commands...',
    'جارٍ تحميل المحادثات...': 'Loading conversations...', 'تحقق من المعلومات المهمة دائماً.': 'Always verify important information.',
    'نطاق البحث والمصادر': 'Search & Source Scope', 'تلقائي حسب السؤال': 'Auto by question',
    'المستند المحدد فقط': 'Selected document only', 'المصادر المحلية فقط': 'Local sources only',
    'بحث شامل (مع المصادر الخارجية)': 'Comprehensive search (with external sources)',
    'أسلوب الإجابة': 'Response style', 'متوازن': 'Balanced', 'أكاديمي': 'Academic', 'تقني': 'Technical', 'واضح ومباشر': 'Clear & direct',
    'مستوى التفصيل': 'Detail level', 'مختصر': 'Concise', 'مفصل': 'Detailed',
    'لغة الإجابة': 'Response language', 'تلقائي (محلي أولاً)': 'Auto (local first)', 'العربية': 'Arabic',
    'قراءة الردود تلقائياً': 'Auto-read responses', 'الاستخدام المجاني': 'Free usage', 'الخطة المجانية': 'Free plan',
    'رسائل مجانية للزائر يومياً': 'Free guest messages daily', 'انضم إلى Yemen AI': 'Join Yemen AI',
    'أنشئ حساباً مجانياً لحفظ محادثاتك وفتح ميزات المستندات.': 'Create a free account to save chats and unlock document features.',
    'اسم المستخدم': 'Username', 'اسم مستخدم باللغة الإنجليزية': 'English username',
    'كلمة المرور': 'Password', 'كلمة المرور (8 أحرف على الأقل)': 'Password (at least 8 characters)',
    'إضافة مرفق أو أداة': 'Add attachment or tool', 'بدء التسجيل الصوتي': 'Start voice recording', 'التسجيل الصوتي': 'Voice recording',
    'تسجيل صوتي': 'Voice recording', 'اختيار ملف صوتي للتفريغ': 'Choose audio file to transcribe', 'تفريغ محلياً': 'Transcribe locally',
    'معاينة الملف الصوتي': 'Audio file preview', 'إضافة النص إلى الرسالة': 'Add text to message',
    'يعمل نموذج Whisper على جهازك؛ لا يُرفع التسجيل إلى خادم Yemen AI. يُنزّل النموذج أول مرة ويُحفظ في ذاكرة المتصفح.': 'Whisper runs locally on your device; audio is never uploaded to Yemen AI servers.',
    'استخراج النص OCR': 'Extract text (OCR)', 'التعرف على النصوص في الصور': 'Recognize text in images',
    'تحميل الصورة': 'Upload image', 'تحليل الملف': 'Analyze file', 'تحليل البيانات والرسوم': 'Data & chart analysis',
    'نوع الرسم': 'Chart type', 'أعمدة': 'Bar', 'خطي': 'Line', 'دائري': 'Pie', 'مبعثر': 'Scatter', 'توزيع تكراري': 'Histogram', 'صندوقي': 'Box plot',
    'المحور X': 'X Axis', 'المحور Y': 'Y Axis', 'إنشاء الرسم التفاعلي': 'Generate interactive chart',
    'مكتبات بيئة Yemen AI': 'Yemen AI environment packages', 'المكتبات المثبتة والمتاحة': 'Installed & available packages',
    'جارٍ فحص المكتبات...': 'Checking packages...', 'جارٍ تحميل كتالوج المكتبات...': 'Loading package catalog...',
    'سجل الأدوات والقدرات': 'Tools & capabilities log', 'جارٍ تحميل سجل الأدوات...': 'Loading tools log...',
    'تفاصيل المصدر': 'Source details', 'تفاصيل المصدر والدليل': 'Source & Evidence Details',
    'إغلاق لوحة المصدر': 'Close source panel', 'فتح المصدر الأصلي': 'Open original source',
    'اشرح مفهوماً': 'Explain a concept', 'خطة تعلم': 'Study plan', 'مراجعة كود': 'Code review', 'محادثة عامة': 'General chat',
    'ملء الشاشة': 'Fullscreen', 'تكبير النص': 'Zoom in', 'تصغير النص': 'Zoom out', 'الإبلاغ عن ملاحظة في الدليل': 'Report guide feedback',
    'نظرة عامة': 'Overview', 'مجموعات البيانات': 'Datasets', 'البيانات': 'Data', 'الإدخال': 'Ingestion',
    'المعرفة': 'Knowledge', 'التدريب': 'Training', 'المزامنة': 'Auto-Sync', 'خطوط الأنابيب': 'Pipelines',
    'أقسام التدريب': 'Training sections', 'أقسام التدريب والمعرفة': 'Training & Knowledge sections',
    'إدارة التدريب ومجموعات البيانات': 'Training & Dataset Management',
    'متابعة خطوط الأنابيب، عمليات الإدخال، التدريب التلقائي، وسجلات المعرفة عبر واجهات API الفعلية.': 'Monitor pipelines, ingestion jobs, auto-sync, and knowledge records via live APIs.',
    'العمليات والتدريب / مجموعات البيانات': 'Operations & Training / Datasets',
    'فتح مساحة المساعد': 'Open Assistant workspace', '＋ إنشاء مجموعة جديدة': '＋ Create new dataset',
    '↻ تحديث': '↻ Refresh', 'تحديث البيانات': 'Refresh data', '↻ تحديث البيانات': '↻ Refresh data',
    'مؤشرات التدريب والمعرفة': 'Training & Knowledge Metrics', 'إجمالي المجموعات': 'Total datasets',
    'مراحل خط الأنابيب': 'Pipeline stages', 'مرفوع': 'Uploaded', 'استخراج النص': 'Text extraction', 'تقسيم': 'Chunking',
    'فهرسة': 'Indexing', 'مكتمل': 'Completed', 'قيد المعالجة': 'Processing',
    'تتبع مراحل المعالجة (مرفوع ← استخراج النص ← تقسيم ← فهرسة ← مكتمل) وإدارة العمليات الجماعية.': 'Track pipeline stages (Uploaded → Extract → Chunk → Index → Done) and bulk actions.',
    'مجموعات البيانات وخطوط المعالجة': 'Datasets & Processing Pipelines', 'جدول مجموعات البيانات': 'Datasets table',
    'تصفية حالة المجموعات': 'Filter dataset status', 'بحث في مجموعات البيانات': 'Search datasets',
    'ابحث في مجموعات البيانات...': 'Search datasets...', 'بحث بالاسم أو الملف أو الوصف...': 'Search by name, file, or description...',
    'إجراءات جماعية': 'Bulk actions', 'تم تحديد 0': '0 selected', 'إعادة معالجة': 'Reprocess', 'حذف المحدد': 'Delete selected', 'تصدير البيانات': 'Export data',
    'المجموعة / الوصف': 'Dataset / Description', 'الاسم': 'Name', 'الوصف': 'Description', 'الملف': 'File', 'تاريخ الإنشاء': 'Created at', 'تحديد': 'Select',
    'جارٍ تحميل مجموعات البيانات...': 'Loading datasets...', 'رفع ملف إلى مجموعة بيانات': 'Upload file to dataset',
    'رفع الملفات': 'Upload files', 'رفع الملفات وإنشاء مجموعة بيانات': 'Upload files & create dataset', 'رفع الملف': 'Upload file', 'رفع': 'Upload',
    'إنشاء مجموعة بيانات جديدة': 'Create new dataset', 'اسم مجموعة البيانات': 'Dataset name', 'مثال: مراجع التاريخ اليمني': 'e.g. Yemeni History References',
    'وصف مختصر للمحتوى': 'Short content description', 'اختياري': 'Optional', 'مثال: مقرر الفيزياء 2026': 'e.g. Physics Course 2026',
    'إنشاء المجموعة': 'Create dataset', 'اسحب الملف إلى هنا أو اضغط للاختيار': 'Drag file here or click to select',
    'الصيغ المدعومة: PDF, DOCX, TXT, MD, CSV': 'Supported formats: PDF, DOCX, TXT, MD, CSV',
    'عمليات الإدخال': 'Ingestion jobs', 'عمليات الإدخال (Ingestion Jobs)': 'Ingestion Jobs', 'جارٍ تحميل عمليات الإدخال...': 'Loading ingestion jobs...',
    'سجلات المعرفة': 'Knowledge records', 'جارٍ تحميل سجلات المعرفة...': 'Loading knowledge records...',
    'عمليات التدريب': 'Training runs', 'عمليات التدريب والمزامنة': 'Training & Sync Runs',
    'حالة محرك التدريب': 'Training engine status', 'جارٍ التحقق...': 'Checking...',
    'المزامنة التلقائية (Auto-Sync)': 'Auto-Sync', 'جارٍ التحقق من حالة المزامنة...': 'Checking sync status...',
    'بدء المزامنة': 'Start sync', 'إيقاف المزامنة': 'Stop sync', 'فحص فوري': 'Run check now',
    'تفاصيل مجموعة البيانات': 'Dataset details', 'إغلاق التفاصيل': 'Close details',
    'بحث في القائمة الجانبية': 'Search sidebar',
    'أقسام الإدارة': 'Administration sections', 'المستخدمون': 'Users', 'المستخدمون والصلاحيات': 'Users & Permissions',
    'المستخدمون والأدوار والصلاحيات': 'Users, Roles & Permissions', 'إدارة المستخدمين والصلاحيات': 'Manage Users & Permissions',
    'تصفية الحسابات حسب الدور، تعديل الصلاحيات، أو إنشاء حساب جديد.': 'Filter accounts by role, edit permissions, or create a new account.',
    'إجمالي المستخدمين': 'Total users', 'حسابات الطلاب': 'Student accounts', 'مؤشرات الإدارة': 'Administration metrics',
    '＋ إضافة مستخدم جديد': '＋ Add new user', 'إنشاء حساب مستخدم جديد': 'Create new user account', 'إنشاء الحساب وتمكين الدخول': 'Create account & enable login',
    'تصفية حسب الدور': 'Filter by role', 'كل الأدوار': 'All roles', 'بحث في المستخدمين': 'Search users', 'بحث باسم المستخدم...': 'Search by username...',
    'جدول المستخدمين والصلاحيات': 'Users & permissions table', 'الدور': 'Role', 'الدور الحالي': 'Current role', 'الدور المعيّن': 'Assigned role',
    'مدير': 'Admin', 'مدير (admin)': 'Admin (admin)', 'مدير نظام (admin)': 'System Admin (admin)',
    'مطور': 'Developer', 'مطور (developer)': 'Developer (developer)', 'مدرب': 'Trainer', 'مدرب (trainer)': 'Trainer (trainer)',
    'مستخدم / طالب': 'User / Student', 'مستخدم / طالب (user)': 'User / Student (user)',
    'حفظ الدور': 'Save role', 'مصفوفة الصلاحيات': 'Permissions matrix', 'مصفوفة الصلاحيات (RBAC)': 'RBAC Permissions Matrix',
    'تفاصيل المستخدم ومصفوفة الصلاحيات': 'User Details & Permissions Matrix', 'إدارة الدور والحساب': 'Manage role & account',
    'إغلاق لوحة الصلاحيات': 'Close permissions panel', 'المورد': 'Resource', 'قراءة': 'Read', 'كتابة': 'Write',
    'البيانات والتدريب': 'Data & Training', 'البيانات والتدريب': 'Data & Training', 'قاعدة المعرفة': 'Knowledge base',
    'فتح بوابة التدريب': 'Open Training Portal', 'مجموعات البيانات ومحرك التدريب': 'Datasets & Training Engine',
    'إدارة مجموعات البيانات الحالية، تشغيل الفهرسة أو تدريب المعرفة بطريقة RAG.': 'Manage existing datasets and run RAG indexing or knowledge training.',
    'إضافة معرفة مباشرة': 'Add direct knowledge', 'المصدر': 'Source', 'المحتوى': 'Content', 'حفظ وفهرسة المحتوى': 'Save & index content',
    'نشر مقرر أو مادة تعليمية': 'Publish course or study material', 'المادة / التخصص': 'Subject / Major',
    'عنوان الدرس أو الوحدة': 'Lesson or unit title', 'المحتوى التعليمي': 'Educational content', 'نشر المقرر وفهرسته للمساعد': 'Publish & index course for assistant',
    'التشغيل': 'Operations', 'نماذج الذكاء الاصطناعي': 'AI Models', 'مزود الذكاء الاصطناعي': 'AI Provider',
    'التحكم بمزود الذكاء الاصطناعي': 'AI Provider Control', 'المزود': 'Provider', 'النموذج': 'Model', 'اسم النموذج': 'Model name',
    'Ollama محلي': 'Local Ollama', 'Echo محلي تجريبي': 'Local Echo fallback', 'اختبار الاتصال': 'Test connection',
    'مفاتيح API لا تظهر ولا تُحفظ في هذه الواجهة؛ تبقى ضمن متغيرات البيئة الآمنة.': 'API keys are never displayed or stored in this UI; they remain in secure environment variables.',
    'الحساب': 'Account', 'إعدادات المنصة': 'Platform settings', 'إعدادات النظام': 'System settings',
    'إضافة / تحديث إعداد': 'Add / update setting', 'مفتاح الإعداد': 'Setting key', 'القيمة (نص أو JSON)': 'Value (text or JSON)',
    'حفظ وتطبيق الإعداد': 'Save & apply setting', 'سجل الأنشطة': 'Activity log', 'آخر الأنشطة المحمّلة': 'Latest loaded activities',
    'تصدير CSV': 'Export CSV', 'تصدير سجل الأنشطة CSV': 'Export activity log CSV',
    'أحداث النظام': 'System events', 'أحداث النظام والتنبيهات': 'System Events & Alerts', 'حالة الخدمة': 'Service status',
    'إدارة الحسابات، مصفوفة الصلاحيات (RBAC)، المعرفة، التدريب، إعدادات النماذج، ومراقبة نشاط المنصة من مكان واحد.': 'Manage accounts, RBAC permissions, knowledge, training, model settings, and platform activity from one place.',
    'مثال: student_ali': 'e.g. student_ali', 'جارٍ التحميل...': 'Loading...',
    'أقسام المطورين والعمليات': 'Developer & Operations sections', 'أقسام سريعة': 'Quick sections',
    'الصحة': 'Health', 'صحة النظام': 'System Health', 'صحة النظام والعمليات': 'System Health & Operations',
    'مؤشرات صحة النظام': 'System health metrics', 'إصدار المنصة': 'Platform version', 'بيئة التشغيل / Python': 'Runtime / Python',
    'معرف البناء / PID': 'Build ID / PID', 'متصل • مستقر': 'Connected • Healthy',
    'النماذج': 'Models', 'إعدادات النماذج': 'Model settings', 'إعدادات النموذج النشط': 'Active Model Settings',
    'نسخ Endpoint': 'Copy Endpoint', 'الرسم': 'Graph', 'الرسم المعرفي': 'Knowledge Graph',
    'مستكشف الرسم المعرفي': 'Knowledge Graph Explorer', 'مخطط الرسم المعرفي التفاعلي': 'Interactive Knowledge Graph',
    'جارٍ تحميل الرسم المعرفي...': 'Loading knowledge graph...', 'اضغط على أي عقدة في الرسم لعرض تسميتها.': 'Click any node in the graph to view its label.',
    'السجلات': 'Logs', 'السجلات والأحداث': 'Logs & Events', 'الأحداث': 'Events',
    'عارض السجلات التشخيصية': 'Diagnostic Log Viewer', 'بحث في السجلات': 'Search logs', 'بحث في السجلات...': 'Search logs...',
    'تصفية حسب مستوى السجل': 'Filter by log level', 'نسخ بصيغة JSON': 'Copy as JSON',
    'المفاتيح': 'Keys', 'مفاتيح API': 'API Keys', 'مفاتيح API للمطورين': 'Developer API Keys',
    'إنشاء مفتاح جديد': 'Create new key', 'اسم المفتاح': 'Key name', 'مثال: production-cli': 'e.g. production-cli',
    'المفتاح السري مخفي لأغراض الأمان': 'Secret key is hidden for security',
    'لا يتم عرض مفاتيح API أو أسرار البيئة في الواجهة.': 'API keys and environment secrets are never exposed in the UI.',
    'توثيق API': 'API Docs', '↗ فتح توثيق FastAPI': '↗ Open FastAPI Docs',
    'افتح واجهة التوثيق التفاعلي FastAPI / OpenAPI لاستعراض المسارات واختبارها.': 'Open the interactive FastAPI / OpenAPI documentation to browse and test endpoints.',
    'منطقة الخطر': 'Danger Zone', 'إعادة بناء الفهرس': 'Rebuild Index',
    '⚠ إعادة بناء الفهرس (Rebuild Vector Index)': '⚠ Rebuild Vector Index',
    'عملية تشغيلية حساسة تعيد فهرسة جميع مقاطع المعرفة وتحديث المتجهات. يتطلب تأكيداً قبل التنفيذ.': 'Sensitive operation that re-indexes all knowledge chunks and updates vectors. Requires confirmation.',
    'تأكيد العملية': 'Confirm operation',
    'مراقبة صحة الخدمة وإعدادات النموذج النشط والرسم المعرفي والسجلات التشخيصية ومفاتيح API.': 'Monitor service health, active model settings, knowledge graph, diagnostic logs, and API keys.',
  };

  const _origTextNodes = new WeakMap();
  const translateStaticDom = (en) => {
    if (document.title) {
      if (!document.documentElement.dataset.yaiTitleAr) document.documentElement.dataset.yaiTitleAr = document.title;
      const origTitle = document.documentElement.dataset.yaiTitleAr;
      document.title = en ? (STATIC_AR_EN[origTitle] || origTitle) : origTitle;
    }
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, {
      acceptNode(node) {
        const p = node.parentElement;
        if (!p || p.closest('script, style, code, pre, [data-i18n], [data-no-i18n]')) return NodeFilter.FILTER_REJECT;
        return node.nodeValue && node.nodeValue.trim() ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT;
      },
    });
    const nodes = [];
    let n;
    while ((n = walker.nextNode())) nodes.push(n);
    for (const tn of nodes) {
      if (!_origTextNodes.has(tn)) {
        const raw = tn.nodeValue;
        const norm = ' '.concat(raw).trim().replace(/\s+/g, ' ');
        if (!STATIC_AR_EN[norm]) continue;
        _origTextNodes.set(tn, { raw, norm, lead: raw.match(/^\s*/)[0], trail: raw.match(/\s*$/)[0] });
      }
      const meta = _origTextNodes.get(tn);
      if (en) tn.nodeValue = `${meta.lead}${STATIC_AR_EN[meta.norm]}${meta.trail}`;
      else tn.nodeValue = meta.raw;
    }
    $$('[placeholder], [aria-label], [title]').forEach((el) => {
      for (const attr of ['placeholder', 'aria-label', 'title']) {
        if (attr === 'placeholder' && el.hasAttribute('data-i18n-placeholder')) continue;
        if (attr === 'aria-label' && el.hasAttribute('data-i18n-aria-label')) continue;
        if (attr === 'title' && el.hasAttribute('data-i18n-title')) continue;
        const key = `yaiOrig_${attr.replace('-', '_')}`;
        if (!(key in el.dataset)) {
          const val = (el.getAttribute(attr) || '').trim();
          if (val && STATIC_AR_EN[val]) el.dataset[key] = val;
        }
        const orig = el.dataset[key];
        if (orig) el.setAttribute(attr, en ? STATIC_AR_EN[orig] : orig);
      }
    });
  };

  const applyLang = (lang) => {
    const en = lang === 'en';
    document.documentElement.lang = en ? 'en' : 'ar';
    document.documentElement.dir = en ? 'ltr' : 'rtl';
    localStorage.setItem('yai_lang', en ? 'en' : 'ar');
    translateStaticDom(en);
    const langBtn = $('#langToggle');
    if (langBtn) {
      langBtn.setAttribute('aria-pressed', String(en));
      langBtn.textContent = en ? 'AR / EN' : 'EN / AR';
      langBtn.setAttribute('aria-label', en ? 'Switch to Arabic (RTL)' : 'التحويل إلى الإنجليزية (LTR)');
    }
    $$('[data-i18n]').forEach((el) => {
      const arA = el.getAttribute('data-i18n-ar'), enA = el.getAttribute('data-i18n-en');
      if (arA !== null || enA !== null) { el.textContent = en ? (enA ?? arA ?? '') : (arA ?? enA ?? ''); return; }
      const k = el.getAttribute('data-i18n');
      if (k && I18N_MAP[k]) el.textContent = I18N_MAP[k][en ? 1 : 0];
    });
    $$('[data-i18n-placeholder]').forEach((el) => {
      const arA = el.getAttribute('data-placeholder-ar'), enA = el.getAttribute('data-placeholder-en');
      const k = el.getAttribute('data-i18n-placeholder');
      if (arA !== null || enA !== null) el.placeholder = en ? (enA ?? arA ?? '') : (arA ?? enA ?? '');
      else if (k && I18N_MAP[k]) el.placeholder = I18N_MAP[k][en ? 1 : 0];
    });
    $$('[data-i18n-aria-label]').forEach((el) => {
      const arA = el.getAttribute('data-aria-ar'), enA = el.getAttribute('data-aria-en');
      if (arA !== null || enA !== null) el.setAttribute('aria-label', en ? (enA ?? arA ?? '') : (arA ?? enA ?? ''));
    });
    $$('[data-i18n-title]').forEach((el) => {
      const arA = el.getAttribute('data-title-ar'), enA = el.getAttribute('data-title-en');
      if (arA !== null || enA !== null) el.title = en ? (enA ?? arA ?? '') : (arA ?? enA ?? '');
    });
    const setT = (sel, ar, enT) => { const el = $(sel); if (el) el.textContent = en ? enT : ar; };
    const setPh = (sel, ar, enT) => { const el = $(sel); if (el) el.placeholder = en ? enT : ar; };
    setT('#newConversation', '＋ محادثة جديدة', '＋ New chat');
    setT('#chatWelcome h1', 'بماذا يمكنني مساعدتك؟', 'How can I help you?');
    setT('#chatWelcome p', 'اسأل، تعلّم، حلّل، واكتب. ابدأ محادثتك الآن.', 'Ask, learn, analyze, and write. Start your conversation.');
    setT('#openSettings', '⚙ إعدادات المحادثة', '⚙ Chat settings');
    setT('#logoutBtn', 'تسجيل الخروج', 'Sign out');
    setT('#refreshAdmin', 'تحديث البيانات', 'Refresh data');
    setT('#forgotPwBtn', 'نسيت كلمة المرور؟', 'Forgot password?');
    setPh('#message', 'اسأل Yemen AI...', 'Ask Yemen AI...');
    setPh('#conversationSearch', 'ابحث في المحادثات', 'Search conversations');
    setPh('#studentDocSearch', 'ابحث في المستندات أو المحادثات...', 'Search documents or conversations...');
    setPh('#studentQuickInput', 'اطرح سؤالاً أو اطلب تلخيص مستند...', 'Ask a question or summarize a document...');
    setPh('#datasetSearch', 'ابحث في مجموعات البيانات...', 'Search datasets...');
    setPh('#userSearch', 'ابحث باسم المستخدم...', 'Search by username...');
    setPh('#logSearch', 'تصفية السجلات...', 'Filter diagnostic logs...');
    setPh('#cmdkInput', 'ابحث عن صفحة، مستند، أو محادثة...', 'Search pages, documents, or chats...');
    const pw = $('#password'), pwBtn = $('#passwordToggle');
    if (pw && pwBtn) pwBtn.setAttribute('aria-label', pw.type === 'text' ? (en ? 'Hide password' : 'إخفاء كلمة المرور') : (en ? 'Show password' : 'إظهار كلمة المرور'));
    updateTodayDate();
    applyTheme(document.documentElement.dataset.theme || 'light');
  };
  applyLang(localStorage.getItem('yai_lang') || (document.documentElement.lang === 'en' ? 'en' : 'ar'));

  $('#themeToggle')?.addEventListener('click', () => applyTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'));
  $('#langToggle')?.addEventListener('click', () => {
    const next = isEn() ? 'ar' : 'en';
    applyLang(next);
    toast(next === 'en' ? 'Switched to English (LTR)' : 'تم التحويل إلى العربية (RTL)', 'info');
  });

  // ---------------------------------------------------------------------------
  // Global State, Session & Drawer Helpers
  // ---------------------------------------------------------------------------
  let activeConversationId = null;
  let activeDocumentId = null;
  let activeChatTableFile = null;
  let activeChatTableAnalysis = null;
  let activeChatTableAnalysisPromise = Promise.resolve(null);
  let resolveActiveChatTableAnalysis = null;
  let refreshPublicConversationList = async () => {};

  const me = async () => {
    try {
      const u = await api('/api/auth/me');
      $$('[data-profile]').forEach((el) => { el.textContent = u.username; });
      $$('[data-role]').forEach((el) => { el.textContent = u.role; });
      return u;
    } catch { return null; }
  };

  $('#logoutBtn')?.addEventListener('click', async () => {
    try { await api('/api/auth/logout', { method: 'POST' }); } catch {}
    localStorage.removeItem('yemen_ai_session');
    localStorage.removeItem('yemen_ai_token');
    location.href = '/';
  });

  const openDrawer = (drawer, backdrop) => {
    if (backdrop) backdrop.hidden = false;
    if (!drawer) return;
    if (drawer.tagName === 'DIALOG' && typeof drawer.showModal === 'function') { if (!drawer.open) drawer.showModal(); }
    else { drawer.hidden = false; drawer.classList.add('is-open'); }
  };
  const closeDrawer = (drawer, backdrop) => {
    if (backdrop) backdrop.hidden = true;
    if (!drawer) return;
    if (drawer.tagName === 'DIALOG') { if (drawer.open) { try { drawer.close(); } catch { drawer.open = false; } } }
    else { drawer.hidden = true; drawer.classList.remove('is-open', 'open'); }
  };

  const closeSidebar = () => {
    document.body.classList.remove('menu-open');
    $('#menuToggle')?.setAttribute('aria-expanded', 'false');
    closeDrawer($('#mobileNavDrawer'));
  };
  const openMobileNav = () => {
    const dlg = $('#mobileNavDrawer');
    if (dlg && typeof dlg.showModal === 'function') {
      if (dlg.open) closeSidebar();
      else { dlg.showModal(); $('#menuToggle')?.setAttribute('aria-expanded', 'true'); }
      return;
    }
    const opened = document.body.classList.toggle('menu-open');
    $('#menuToggle')?.setAttribute('aria-expanded', String(opened));
  };
  $('#menuToggle')?.addEventListener('click', openMobileNav);
  $('#mobileMoreBtn')?.addEventListener('click', openMobileNav);
  $('#mobileNavDrawer')?.addEventListener('click', (e) => {
    if (e.target === e.currentTarget || e.target.closest('[data-close-drawer], a')) closeSidebar();
  });
  $('#sidebarClose')?.addEventListener('click', closeSidebar);
  $('#sidebarBackdrop')?.addEventListener('click', closeSidebar);

  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape') return;
    closeSidebar();
    if ($('#settingsPanel') && !$('#settingsPanel').hidden) $('#settingsPanel').hidden = true;
    if ($('#sourceDrawer') && !$('#sourceDrawer').hidden) $('#sourceDrawer').hidden = true;
    if ($('#notifDrawer') && !$('#notifDrawer').hidden) { $('#notifDrawer').hidden = true; $('#notifBell')?.setAttribute('aria-expanded', 'false'); }
    closeDrawer($('#datasetDrawer'), $('#datasetDrawerBackdrop'));
    closeDrawer($('#rbacDrawer'), $('#rbacBackdrop'));
    if ($('#authModal') && !$('#authModal').hidden) closeAuthModal();
    if ($('#exportQrModal') && !$('#exportQrModal').hidden) $('#exportQrModal').hidden = true;
    closeDrawer($('#forgotPwDialog'));
  });

  // ---------------------------------------------------------------------------
  // Command Search Modal (Ctrl+K / Cmd+K)
  // ---------------------------------------------------------------------------
  function initCmdk() {
    const dlg = $('#cmdkDialog'), openBtn = $('#cmdkOpen'), input = $('#cmdkInput'), results = $('#cmdkResults');
    if (!dlg) return;
    let cachedItems = [], selectedIndex = 0, loadedRemote = false;

    const getStatic = () => [
      { group: t('الصفحات', 'Pages'), label: t('بوابة الطالب', 'Student Portal'), sub: '/student', url: '/student', icon: '⌂' },
      { group: t('الصفحات', 'Pages'), label: t('المساعد الذكي', 'AI Assistant'), sub: '/assistant', url: '/assistant', icon: '✦' },
      { group: t('الصفحات', 'Pages'), label: t('التدريب والمعرفة', 'Knowledge & Training'), sub: '/knowledge', url: '/knowledge', icon: '▦' },
      { group: t('الصفحات', 'Pages'), label: t('مركز الإدارة', 'Administration'), sub: '/administration', url: '/administration', icon: '⚙' },
      { group: t('الصفحات', 'Pages'), label: t('المطورون والعمليات', 'Operations & Dev'), sub: '/operations', url: '/operations', icon: '⌘' },
      { group: t('إجراءات سريعة', 'Quick Actions'), label: t('تبديل المظهر (فاتح / داكن)', 'Toggle Theme'), sub: t('مظهر الواجهة', 'Appearance'), action: () => $('#themeToggle')?.click(), icon: '◐' },
      { group: t('إجراءات سريعة', 'Quick Actions'), label: t('تبديل اللغة (AR / EN)', 'Switch Language'), sub: t('اللغة والاتجاه', 'Language & Direction'), action: () => $('#langToggle')?.click(), icon: '🌐' },
    ];
    const getFiltered = () => {
      const q = (input?.value || '').trim().toLowerCase();
      const src = cachedItems.length ? cachedItems : getStatic();
      return q ? src.filter((x) => `${x.label} ${x.sub} ${x.group}`.toLowerCase().includes(q)) : src;
    };
    const renderResults = () => {
      if (!results) return;
      const list = getFiltered();
      if (!list.length) { results.innerHTML = `<div class="empty">${esc(t('لا توجد نتائج مطابقة.', 'No matching results.'))}</div>`; return; }
      selectedIndex = (selectedIndex + list.length) % list.length;
      results.innerHTML = list.map((item, i) => (
        `<button type="button" class="cmdk-item${i === selectedIndex ? ' active is-selected' : ''}" role="option" aria-selected="${i === selectedIndex}" data-cmdk-idx="${i}">`
        + `<span class="cmdk-icon" aria-hidden="true">${esc(item.icon || '→')}</span>`
        + `<span class="cmdk-label"><strong>${esc(item.label)}</strong><small>${esc(item.group)} · ${esc(item.sub || '')}</small></span></button>`
      )).join('');
    };
    const activate = (item) => {
      if (!item) return;
      closeDrawer(dlg);
      if (typeof item.action === 'function') { item.action(); return; }
      const href = safeHref(item.url);
      if (href) location.href = href;
    };
    const loadRemote = async () => {
      if (loadedRemote) return;
      loadedRemote = true;
      const extra = [];
      try {
        const d = await api('/api/chat/documents');
        for (const doc of (d.documents || []).slice(0, 20)) extra.push({ group: t('المستندات', 'Documents'), label: doc.filename || t('مستند', 'Document'), sub: `${doc.pages || 0} ${t('صفحة', 'pages')}`, url: `/assistant?doc=${encodeURIComponent(doc.document_id)}`, icon: '▤' });
      } catch {}
      try {
        const c = await api('/api/conversations');
        for (const conv of (c.conversations || []).slice(0, 20)) extra.push({ group: t('المحادثات', 'Conversations'), label: conv.title || t('محادثة', 'Conversation'), sub: `${conv.message_count || 0} ${t('رسالة', 'msgs')}`, url: `/assistant?session=${encodeURIComponent(conv.id)}`, icon: '◷' });
      } catch {}
      cachedItems = [...getStatic(), ...extra];
      renderResults();
    };
    const openCmdk = () => {
      cachedItems = getStatic();
      selectedIndex = 0;
      if (input) input.value = '';
      openDrawer(dlg);
      renderResults();
      input?.focus();
      loadRemote();
    };
    openBtn?.addEventListener('click', openCmdk);
    dlg.addEventListener('click', (e) => {
      if (e.target === dlg || e.target.closest('[data-close-cmdk]')) { closeDrawer(dlg); return; }
      const btn = e.target.closest('[data-cmdk-idx]');
      if (btn) activate(getFiltered()[Number(btn.dataset.cmdkIdx)]);
    });
    input?.addEventListener('input', () => { selectedIndex = 0; renderResults(); });
    input?.addEventListener('keydown', (e) => {
      const list = getFiltered();
      if (e.key === 'ArrowDown') { e.preventDefault(); selectedIndex += 1; renderResults(); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); selectedIndex -= 1; renderResults(); }
      else if (e.key === 'Enter') { e.preventDefault(); activate(list[selectedIndex]); }
    });
    document.addEventListener('keydown', (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        if (dlg.open) closeDrawer(dlg); else openCmdk();
      }
    });
  }

  // ---------------------------------------------------------------------------
  // Notifications (SSE /api/v1/notifications/stream + 30s Polling Fallback)
  // ---------------------------------------------------------------------------
  function initNotifications() {
    const bell = $('#notifBell'), drawer = $('#notifDrawer'), badge = $('#notifBadge');
    const list = $('#notifList'), closeBtn = $('#notifDrawerClose'), readAllBtn = $('#notifReadAllBtn');
    if (!bell || !drawer) return;
    let items = [], pollTimer = null, es = null;

    const renderNotifs = () => {
      const unread = items.filter((n) => !n.read && !n.is_read).length;
      if (badge) { badge.textContent = unread > 99 ? '99+' : String(unread); badge.hidden = unread === 0; }
      if (!list) return;
      list.innerHTML = items.length ? items.map((n) => {
        const nid = n.id ?? n.notification_id, read = Boolean(n.read || n.is_read);
        return `<div class="notif-item ${read ? '' : 'unread'}"><div class="notif-item-head"><strong>${esc(n.title || n.type || t('إشعار', 'Notification'))}</strong>`
          + (read ? '' : `<button class="btn-secondary notif-mark-btn" type="button" data-notif-read="${esc(nid)}">${esc(t('تحديد كمقروء', 'Mark read'))}</button>`)
          + `</div><div class="notif-item-body">${esc(n.message || n.body || n.detail || '')}</div>`
          + `<div class="notif-item-foot"><span>${esc(n.created_at || '')}</span><span>${esc(read ? t('مقروء', 'Read') : t('جديد', 'New'))}</span></div></div>`;
      }).join('') : `<div class="empty">${esc(t('لا توجد إشعارات حالياً.', 'No notifications yet.'))}</div>`;
    };
    const loadNotifs = async () => {
      try { const d = await api('/api/v1/notifications'); items = Array.isArray(d) ? d : (d.notifications || d.items || []); } catch {}
      renderNotifs();
    };
    const startPolling = () => { if (!pollTimer) pollTimer = window.setInterval(loadNotifs, 30000); };
    const connectStream = () => {
      if (!window.EventSource) { startPolling(); return; }
      try {
        es = new EventSource('/api/v1/notifications/stream');
        const onData = (ev) => {
          try {
            const p = JSON.parse(ev.data);
            if (p && typeof p === 'object') {
              if (Array.isArray(p.notifications || p.items)) items = p.notifications || p.items;
              else if (p.id != null || p.notification_id != null) {
                const pid = String(p.id ?? p.notification_id);
                items = [p, ...items.filter((x) => String(x.id ?? x.notification_id) !== pid)];
              }
              renderNotifs();
            } else loadNotifs();
          } catch { loadNotifs(); }
        };
        es.onmessage = onData;
        es.addEventListener('notification', onData);
        es.onerror = () => { es?.close(); es = null; startPolling(); };
      } catch { startPolling(); }
    };
    bell.addEventListener('click', () => {
      const opening = drawer.hidden;
      drawer.hidden = !opening;
      bell.setAttribute('aria-expanded', String(opening));
      if (opening) loadNotifs();
    });
    closeBtn?.addEventListener('click', () => { drawer.hidden = true; bell.setAttribute('aria-expanded', 'false'); });
    readAllBtn?.addEventListener('click', async () => {
      try { await api('/api/v1/notifications/read-all', { method: 'POST' }); items = items.map((n) => ({ ...n, read: true, is_read: true })); renderNotifs(); toast(t('تم تحديد جميع الإشعارات كمقروءة', 'All notifications marked as read'), 'success'); }
      catch (err) { toast(err.message, 'error'); }
    });
    list?.addEventListener('click', async (e) => {
      const btn = e.target.closest('[data-notif-read]');
      if (!btn) return;
      const id = btn.dataset.notifRead;
      try { await api(`/api/v1/notifications/${encodeURIComponent(id)}/read`, { method: 'PATCH' }); items = items.map((n) => (String(n.id ?? n.notification_id) === String(id) ? { ...n, read: true, is_read: true } : n)); renderNotifs(); }
      catch (err) { toast(err.message, 'error'); }
    });
    loadNotifs();
    connectStream();
  }

  // ---------------------------------------------------------------------------
  // Export Chat (POST /api/export/content + QR Modal)
  // ---------------------------------------------------------------------------
  function initExportChat() {
    const btn = $('#exportChatBtn'), fmtEl = $('#exportFormat'), qrModal = $('#exportQrModal');
    const qrImg = $('#exportQrImg'), qrDl = $('#exportQrDownload'), qrClose = $('#exportQrClose'), qrBackdrop = $('#exportQrBackdrop');
    if (!btn) return;
    let activeQrUrl = null;
    const closeQr = () => { if (qrModal) qrModal.hidden = true; if (activeQrUrl) { URL.revokeObjectURL(activeQrUrl); activeQrUrl = null; } };
    qrClose?.addEventListener('click', closeQr);
    qrBackdrop?.addEventListener('click', closeQr);
    btn.addEventListener('click', async () => {
      const fmt = fmtEl?.value || 'docx';
      const content = $$('#messages .message').map((el) => `${el.classList.contains('user') ? t('المستخدم', 'User') : 'Yemen AI'}: ${(el.querySelector('.message-content')?.innerText || el.innerText || '').trim()}`).filter(Boolean).join('\n\n');
      if (!content) { toast(t('لا توجد رسائل لتصديرها', 'No messages to export'), 'warn'); return; }
      const orig = btn.textContent; btn.disabled = true; btn.textContent = '...';
      try {
        const res = await fetch('/api/export/content', { method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin', body: JSON.stringify({ format: fmt, title: 'Yemen AI — سجل المحادثة', content }) });
        if (!res.ok) { let d = {}; try { d = await res.json(); } catch {} throw new Error(d.detail || d.message || t('فشل التصدير', 'Export failed')); }
        const blob = await res.blob(), url = URL.createObjectURL(blob);
        if (fmt === 'qr' && qrModal && qrImg) {
          if (activeQrUrl) URL.revokeObjectURL(activeQrUrl);
          activeQrUrl = url; qrImg.src = url; if (qrDl) qrDl.href = url; qrModal.hidden = false;
          toast(t('تم إنشاء رمز QR', 'QR code generated'), 'success');
        } else {
          const a = document.createElement('a'); a.href = url; a.download = `yemen-ai-export.${fmt === 'qr' ? 'png' : fmt}`;
          document.body.append(a); a.click(); a.remove(); URL.revokeObjectURL(url);
          toast(t(`تم تصدير المحادثة (${fmt.toUpperCase()})`, `Chat exported (${fmt.toUpperCase()})`), 'success');
        }
      } catch (err) { toast(err.message, 'error'); } finally { btn.disabled = false; btn.textContent = orig; }
    });
  }

  // ---------------------------------------------------------------------------
  // Portal 01 — Auth / Login
  // ---------------------------------------------------------------------------
  function initAuth() {
    const loginForm = $('#loginForm');
    if (!loginForm) return;

    const registerForm = $('#registerForm');
    const uIn = $('#username'), pIn = $('#password'), uErr = $('#usernameError'), pErr = $('#passwordError');
    const pwToggle = $('#passwordToggle'), forgotBtn = $('#forgotPwBtn'), forgotDlg = $('#forgotPwDialog');
    const authTitle = $('#authTitle'), authDescription = $('#authDescription');
    const modeButtons = $$('[data-auth-mode]');
    const validate = (el, errEl, msg) => {
      if (!el) return true;
      const ok = el.value.trim().length > 0;
      el.setAttribute('aria-invalid', String(!ok));
      if (errEl) { errEl.textContent = ok ? '' : msg; errEl.hidden = ok; }
      return ok;
    };
    const nextPath = () => {
      const requested = new URLSearchParams(location.search).get('next');
      return requested && requested.startsWith('/') && !requested.startsWith('//') && requested !== '/login'
        ? requested
        : null;
    };
    const roleDestination = (role) => ({
      admin: '/administration',
      developer: '/operations',
      trainer: '/knowledge',
      user: '/assistant'
    }[role] || '/assistant');
    const finishAuthentication = (user) => {
      const target = nextPath() || roleDestination(user?.role);
      location.replace(target);
    };
    const setMode = (mode) => {
      const registering = mode === 'register' && !!registerForm;
      loginForm.hidden = registering;
      if (registerForm) registerForm.hidden = !registering;
      modeButtons.forEach((button) => {
        const active = button.dataset.authMode === (registering ? 'register' : 'login');
        button.classList.toggle('active', active);
        button.setAttribute('aria-pressed', String(active));
      });
      if (authTitle) {
        authTitle.dataset.i18nAr = registering ? 'إنشاء حساب جديد' : 'تسجيل الدخول إلى حسابك';
        authTitle.dataset.i18nEn = registering ? 'Create a new account' : 'Sign in to your account';
        authTitle.textContent = t(authTitle.dataset.i18nAr, authTitle.dataset.i18nEn);
      }
      if (authDescription) {
        authDescription.dataset.i18nAr = registering
          ? 'أنشئ حساباً مجانياً للوصول إلى مساحة العمل وحفظ محادثاتك.'
          : 'أدخل بيانات حسابك للمتابعة إلى مساحة العمل الخاصة بك.';
        authDescription.dataset.i18nEn = registering
          ? 'Create a free account to access your workspace and save your conversations.'
          : 'Enter your account details to continue to your workspace.';
        authDescription.textContent = t(authDescription.dataset.i18nAr, authDescription.dataset.i18nEn);
      }
      const status = $('#loginStatus');
      if (status) status.textContent = '';
      const registerStatus = $('#registerStatus');
      if (registerStatus) registerStatus.textContent = '';
    };
    modeButtons.forEach((button) => button.addEventListener('click', () => setMode(button.dataset.authMode)));

    uIn?.addEventListener('blur', () => validate(uIn, uErr, t('يرجى إدخال اسم المستخدم.', 'Please enter your username.')));
    uIn?.addEventListener('input', () => { if (uIn.getAttribute('aria-invalid') === 'true') validate(uIn, uErr, t('يرجى إدخال اسم المستخدم.', 'Please enter your username.')); });
    pIn?.addEventListener('blur', () => validate(pIn, pErr, t('يرجى إدخال كلمة المرور.', 'Please enter your password.')));
    pIn?.addEventListener('input', () => { if (pIn.getAttribute('aria-invalid') === 'true') validate(pIn, pErr, t('يرجى إدخال كلمة المرور.', 'Please enter your password.')); });
    pwToggle?.addEventListener('click', () => {
      if (!pIn) return;
      const showing = pIn.type === 'text';
      pIn.type = showing ? 'password' : 'text';
      pwToggle.setAttribute('aria-pressed', String(!showing));
      pwToggle.setAttribute('aria-label', showing ? t('إظهار كلمة المرور', 'Show password') : t('إخفاء كلمة المرور', 'Hide password'));
    });
    forgotBtn?.addEventListener('click', () => {
      if (forgotDlg && typeof forgotDlg.showModal === 'function') forgotDlg.showModal();
      else toast(t('تواصل مع مدير المنصة لإعادة تعيين كلمة المرور.', 'Contact your platform administrator to reset your password.'), 'info');
    });
    forgotDlg?.addEventListener('click', (e) => {
      if (e.target === forgotDlg || e.target.closest('[data-close-dialog], button[type="submit"], #forgotPwClose')) closeDrawer(forgotDlg);
    });

    loginForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const uOk = validate(uIn, uErr, t('يرجى إدخال اسم المستخدم.', 'Please enter your username.'));
      const pOk = validate(pIn, pErr, t('يرجى إدخال كلمة المرور.', 'Please enter your password.'));
      if (!uOk || !pOk) { (uOk ? pIn : uIn)?.focus(); return; }
      const btn = loginForm.querySelector('button[type=submit]');
      if (btn?.disabled) return;
      if (btn) btn.disabled = true;
      text('loginStatus', t('جارٍ التحقق من بيانات الدخول...', 'Verifying your credentials...'));
      try {
        const data = await api('/api/auth/login', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ username: uIn.value.trim(), password: pIn.value })
        });
        if (data.access_token) localStorage.setItem('yemen_ai_token', data.access_token);
        finishAuthentication(data.user || {});
      } catch (err) {
        text('loginStatus', err.message || t('تعذر تسجيل الدخول. تحقق من البيانات وحاول مجدداً.', 'Unable to sign in. Check your details and try again.'));
        toast(err.message, 'error');
      } finally {
        if (btn) btn.disabled = false;
      }
    });

    registerForm?.addEventListener('submit', async (e) => {
      e.preventDefault();
      const usernameInput = $('#registerUsername'), passwordInput = $('#registerPassword');
      const confirmInput = $('#registerPasswordConfirm');
      const usernameError = $('#registerUsernameError'), passwordError = $('#registerPasswordError');
      const confirmError = $('#registerConfirmError');
      const username = (usernameInput?.value || '').trim();
      const password = passwordInput?.value || '';
      const confirmation = confirmInput?.value || '';
      const status = $('#registerStatus');
      const button = registerForm.querySelector('button[type=submit]');
      const clearError = (node) => { if (node) { node.textContent = ''; node.hidden = true; } };
      [usernameError, passwordError, confirmError].forEach(clearError);
      if (!/^[A-Za-z0-9_.-]{3,64}$/.test(username)) {
        if (usernameError) { usernameError.textContent = t('اسم المستخدم يجب أن يكون من 3 إلى 64 حرفاً إنجليزياً أو رقماً أو _ أو . أو - فقط.', 'Username must be 3–64 characters and use only English letters, numbers, _, . or -.'); usernameError.hidden = false; }
        usernameInput?.focus(); return;
      }
      if (password.length < 8 || password.length > 256) {
        if (passwordError) { passwordError.textContent = t('كلمة المرور يجب أن تتكون من 8 أحرف على الأقل.', 'Password must contain at least 8 characters.'); passwordError.hidden = false; }
        passwordInput?.focus(); return;
      }
      if (password !== confirmation) {
        if (confirmError) { confirmError.textContent = t('كلمتا المرور غير متطابقتين.', 'Passwords do not match.'); confirmError.hidden = false; }
        confirmInput?.focus(); return;
      }
      if (button?.disabled) return;
      if (button) button.disabled = true;
      if (status) status.textContent = t('جارٍ إنشاء الحساب...', 'Creating your account...');
      try {
        const data = await api('/api/auth/register', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ username: username.toLowerCase(), password })
        });
        if (data.access_token) localStorage.setItem('yemen_ai_token', data.access_token);
        toast(t('تم إنشاء الحساب بنجاح.', 'Your account has been created.'), 'success');
        finishAuthentication(data.user || { role: 'user' });
      } catch (err) {
        if (status) status.textContent = err.message || t('تعذر إنشاء الحساب. تحقق من البيانات وحاول مجدداً.', 'Unable to create the account. Check your details and try again.');
        toast(err.message, 'error');
      } finally {
        if (button) button.disabled = false;
      }
    });

    const authParams = new URLSearchParams(location.search);
    const nextTarget = nextPath() || '/assistant';
    const googleBtn = $('#googleLoginBtn');
    if (googleBtn) {
      googleBtn.href = '/api/auth/google/login?next=' + encodeURIComponent(nextTarget);
      googleBtn.addEventListener('click', (event) => {
        if (googleBtn.getAttribute('aria-disabled') === 'true') event.preventDefault();
      });
      api('/api/auth/google/status').then((data) => {
        if (data.enabled) {
          googleBtn.setAttribute('aria-disabled', 'false');
          googleBtn.classList.remove('is-disabled');
          googleBtn.removeAttribute('title');
        } else {
          googleBtn.setAttribute('aria-disabled', 'true');
          googleBtn.classList.add('is-disabled');
          googleBtn.title = t('تسجيل الدخول عبر Google غير مهيأ حالياً.', 'Google sign-in is not configured yet.');
        }
      }).catch(() => {
        googleBtn.setAttribute('aria-disabled', 'true');
        googleBtn.classList.add('is-disabled');
        googleBtn.title = t('تعذر التحقق من إعداد Google حالياً.', 'Could not verify Google sign-in availability.');
      });
    }
    const gErr = authParams.get('google_error');
    if (gErr) {
      const msg = gErr === 'not_configured'
        ? t('تسجيل الدخول عبر Google غير مفعّل حالياً.', 'Google sign-in is not configured on the server.')
        : t('تعذر إكمال تسجيل الدخول عبر Google. حاول مجدداً.', 'Unable to complete Google sign-in. Please try again.');
      text('loginStatus', msg);
      toast(msg, 'error');
    }
    setMode(authParams.get('mode') === 'register' ? 'register' : 'login');
  }

  // ---------------------------------------------------------------------------
  // Portal 02 — Student Portal
  // ---------------------------------------------------------------------------
  async function student() {
    await me();
    updateTodayDate();
    let allDocs = [], allConvs = [], activeTab = 'all';

    const quickForm = $('#studentQuickForm');
    quickForm?.addEventListener('submit', (e) => {
      e.preventDefault();
      const field = $('#studentQuickInput') || $('#studentQuickPrompt') || $('textarea, input[type="text"], input[type="search"]', quickForm);
      const q = (field?.value || '').trim();
      if (!q) { field?.focus(); return; }
      localStorage.setItem('yai_prefill', q);
      location.href = '/assistant';
    });
    $$('[data-quick-prompt]').forEach((btn) => btn.addEventListener('click', () => {
      const q = (btn.dataset.quickPrompt || btn.textContent || '').trim();
      if (!q) return;
      localStorage.setItem('yai_prefill', q);
      location.href = '/assistant';
    }));

    const quickUpload = $('#studentQuickUpload');
    const doUpload = async (file) => {
      if (!file) return;
      const fd = new FormData(); fd.append('file', file);
      toast(t('جارٍ رفع المستند وقراءته...', 'Uploading and indexing document...'), 'info');
      try { await api('/api/chat/documents', { method: 'POST', body: fd }); toast(t('تم رفع المستند وإضافته إلى مكتبتك', 'Document uploaded and indexed'), 'success'); await loadData(); }
      catch (err) { toast(err.message, 'error'); }
    };
    if (quickUpload?.tagName === 'INPUT') quickUpload.addEventListener('change', async (e) => { await doUpload(e.target.files?.[0]); e.target.value = ''; });
    else if (quickUpload?.tagName === 'FORM') quickUpload.addEventListener('submit', async (e) => { e.preventDefault(); await doUpload($('input[type="file"]', quickUpload)?.files?.[0]); quickUpload.reset(); });

    const renderResume = () => {
      const box = $('#studentResumeList');
      if (!box) return;
      const items = [
        ...allConvs.slice(0, 3).map((c) => ({ kind: 'chat', title: c.title || t('محادثة', 'Chat'), meta: `${c.message_count || 0} ${t('رسالة', 'msgs')}`, href: `/assistant?session=${encodeURIComponent(c.id)}` })),
        ...allDocs.slice(0, 3).map((d) => ({ kind: 'doc', title: d.filename || t('مستند', 'Document'), meta: `${d.pages || 0} ${t('صفحة', 'pages')}`, href: `/assistant?doc=${encodeURIComponent(d.document_id)}` })),
      ].slice(0, 6);
      if (!items.length) {
        box.innerHTML = `<div class="empty">${esc(t('لا توجد جلسات أو مستندات حالياً. مثال للبدء: ارفع ملف PDF أو اطرح سؤالاً في المساعد الذكي.', 'No recent sessions or documents yet. Upload a PDF or ask the AI Assistant to begin.'))}</div>`;
        return;
      }
      box.innerHTML = items.map((x) => (
        `<a class="list-row resume-item" href="${esc(x.href)}"><div><b>${x.kind === 'doc' ? '▤ ' : '◷ '}${esc(x.title)}</b><div class="muted">${esc(x.meta)}</div></div>`
        + `<span class="status status-${x.kind === 'doc' ? 'info' : 'ok'}">${esc(x.kind === 'doc' ? t('مستند', 'Doc') : t('محادثة', 'Chat'))}</span></a>`
      )).join('');
    };

    const renderDocs = () => {
      const target = $('#studentDocsTableBody') || $('#studentDocs');
      if (!target) return;
      const q = ($('#studentDocSearch')?.value || '').trim().toLowerCase();
      const rows = [];
      if (activeTab === 'all' || activeTab === 'docs') allDocs.forEach((d) => rows.push({ kind: 'doc', id: d.document_id, title: d.filename || t('مستند', 'Document'), type: t('مستند', 'Document'), status: t('متاح للتحليل', 'Ready'), updated: `${d.pages || 0} ${t('صفحة', 'pages')}`, href: `/assistant?doc=${encodeURIComponent(d.document_id)}` }));
      if (activeTab === 'all' || activeTab === 'chats') allConvs.forEach((c) => rows.push({ kind: 'chat', id: c.id, title: c.title || t('محادثة جديدة', 'New chat'), type: t('محادثة', 'Chat'), status: t('محفوظة', 'Saved'), updated: c.updated_at ? formatDate(c.updated_at) : `${c.message_count || 0} ${t('رسالة', 'msgs')}`, href: `/assistant?session=${encodeURIComponent(c.id)}` }));
      const filtered = q ? rows.filter((r) => `${r.title} ${r.type} ${r.updated}`.toLowerCase().includes(q)) : rows;
      const isTable = target.tagName === 'TBODY';
      if (!filtered.length) {
        const msg = q ? t('لا توجد نتائج مطابقة للبحث.', 'No matching items found.') : t('لا توجد مستندات أو محادثات بعد.', 'No documents or chats yet.');
        target.innerHTML = isTable ? `<tr><td colspan="5" class="empty">${esc(msg)}</td></tr>` : `<div class="empty">${esc(msg)}</div>`;
        return;
      }
      target.innerHTML = isTable
        ? filtered.map((r) => (
            `<tr><td><a href="${esc(r.href)}"><strong>${esc(r.title)}</strong></a></td><td>${esc(r.type)}</td>`
            + `<td><span class="status status-${r.kind === 'doc' ? 'ok' : 'info'}">${esc(r.status)}</span></td><td><small>${esc(r.updated)}</small></td>`
            + `<td class="actions-cell"><a class="btn-secondary btn-sm" href="${esc(r.href)}">${esc(t('فتح', 'Open'))}</a> `
            + `<button class="btn-secondary btn-sm" type="button" data-student-del-kind="${esc(r.kind)}" data-student-del-id="${esc(r.id)}">${esc(t('حذف', 'Delete'))}</button></td></tr>`
          )).join('')
        : filtered.map((r) => (
            `<div class="list-row"><div><a href="${esc(r.href)}"><b>${esc(r.title)}</b></a><div class="muted">${esc(r.type)} · ${esc(r.updated)}</div></div>`
            + `<div style="display:flex;gap:8px;align-items:center"><span class="status status-${r.kind === 'doc' ? 'ok' : 'info'}">${esc(r.status)}</span>`
            + `<a class="btn-secondary btn-sm" href="${esc(r.href)}">${esc(t('فتح', 'Open'))}</a>`
            + `<button class="btn-secondary btn-sm" type="button" data-student-del-kind="${esc(r.kind)}" data-student-del-id="${esc(r.id)}">${esc(t('حذف', 'Delete'))}</button></div></div>`
          )).join('');
    };

    const loadData = async () => {
      try { allDocs = (await api('/api/chat/documents')).documents || []; } catch { allDocs = []; }
      try { allConvs = (await api('/api/conversations')).conversations || []; text('studentConversation', String(allConvs.length)); }
      catch { allConvs = []; try { text('studentConversation', String(((await api('/api/conversations/default')).messages || []).length)); } catch { text('studentConversation', '—'); } }
      try {
        const courses = (await api('/api/study/courses')).courses || [];
        render('studentCourses', courses, (x) => `<div class="list-row"><div><b>${esc(x.title)}</b><div class="muted">${esc(x.subject || '')}</div></div><span class="status status-ok">${esc(t('مادة منشورة', 'Published'))}</span></div>`);
      } catch { render('studentCourses', []); }
      renderResume();
      renderDocs();
    };

    $$('[data-doc-filter], [data-student-tab]').forEach((tab) => tab.addEventListener('click', () => {
      const raw = tab.dataset.docFilter || tab.dataset.studentTab || 'all';
      activeTab = raw === 'documents' ? 'docs' : raw === 'conversations' ? 'chats' : raw;
      $$('[data-doc-filter], [data-student-tab]').forEach((b) => { b.classList.toggle('active', b === tab); b.setAttribute('aria-selected', String(b === tab)); });
      renderDocs();
    }));
    $('#studentDocSearch')?.addEventListener('input', renderDocs);
    ($('#studentDocsTableBody') || $('#studentDocs'))?.addEventListener('click', async (e) => {
      const btn = e.target.closest('[data-student-del-id]');
      if (!btn) return;
      const kind = btn.dataset.studentDelKind, id = btn.dataset.studentDelId;
      const ok = await confirmAction(kind === 'doc' ? t('حذف المستند', 'Delete document') : t('حذف المحادثة', 'Delete conversation'), t('هل تريد الحذف نهائياً؟', 'Delete this item permanently?'), t('حذف', 'Delete'));
      if (!ok) return;
      try {
        if (kind === 'doc') { await api(`/api/chat/documents/${encodeURIComponent(id)}`, { method: 'DELETE' }); allDocs = allDocs.filter((d) => String(d.document_id) !== String(id)); }
        else { await api(`/api/conversations/${encodeURIComponent(id)}`, { method: 'DELETE' }); allConvs = allConvs.filter((c) => String(c.id) !== String(id)); text('studentConversation', String(allConvs.length)); }
        renderResume(); renderDocs(); toast(t('تم الحذف بنجاح', 'Deleted successfully'), 'success');
      } catch (err) { toast(err.message, 'error'); }
    });
    await loadData();
  }

  // ---------------------------------------------------------------------------
  // Rich Message Formatter, Citations & Source Drawer
  // ---------------------------------------------------------------------------
  function formatRichMessage(raw) {
    const blocks = [];
    let s = String(raw || '').replace(/```([a-zA-Z0-9_-]*)\n?([\s\S]*?)```/g, (_, lang, code) => {
      const idx = blocks.length;
      blocks.push(`<div class="msg-code-wrap"><div class="msg-code-bar"><span>${esc(lang || 'code')}</span><button type="button" class="msg-copy-btn" data-copy-code>${esc(t('نسخ', 'Copy'))}</button></div><pre class="msg-code" dir="ltr"><code>${esc(code.trim())}</code></pre></div>`);
      return `@@CODEBLOCK_${idx}@@`;
    });
    const tableCells = (line) => line.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map(cell => cell.trim());
    const sourceLines = s.split('\n');
    const renderedLines = [];
    for (let i = 0; i < sourceLines.length; i++) {
      const current = sourceLines[i].trim();
      const next = sourceLines[i + 1]?.trim() || '';
      if (current.includes('|') && next.includes('|') && tableCells(next).every(cell => /^:?-{3,}:?$/.test(cell))) {
        const headers = tableCells(current);
        const rows = [];
        let j = i + 2;
        while (j < sourceLines.length && sourceLines[j].trim().includes('|') && rows.length < 200) {
          rows.push(tableCells(sourceLines[j]));
          j++;
        }
        const head = headers.map(cell => '<th dir="auto">' + esc(cell) + '</th>').join('');
        const body = rows.map(row => '<tr>' + headers.map((_, index) => '<td dir="auto">' + esc(row[index] || '') + '</td>').join('') + '</tr>').join('');
        const idx = blocks.length;
        const note = j < sourceLines.length && sourceLines[j].trim().includes('|')
          ? '<div class="msg-table-note">' + esc(t('تم عرض أول 200 صف.', 'Showing the first 200 rows.')) + '</div>'
          : '';
        blocks.push('<div class="msg-table-wrap" role="region" aria-label="' + esc(t('جدول الإجابة', 'Response table')) + '" tabindex="0"><table class="msg-table"><thead><tr>' + head + '</tr></thead><tbody>' + body + '</tbody></table>' + note + '</div>');
        renderedLines.push('@@TABLEBLOCK_' + idx + '@@');
        i = j - 1;
      } else {
        renderedLines.push(sourceLines[i]);
      }
    }
    s = renderedLines.join('\n');
    s = esc(s);
    s = s.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a class="msg-link" dir="auto" href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
    s = s.replace(/(^|[\s(])(https?:\/\/[^\s<)]+)/g, '$1<a class="msg-link" dir="ltr" href="$2" target="_blank" rel="noopener noreferrer">$2</a>');
    s = s.replace(/`([^`]+)`/g, '<bdi dir="ltr"><code class="msg-inline-code">$1</code></bdi>');
    s = s.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    const lines = s.split('\n').map((line) => {
      if (/^@@(?:CODE|TABLE)BLOCK_\d+@@$/.test(line)) return line;
      if (/^###\s+/.test(line)) return `<h4 class="msg-heading" dir="auto">${line.replace(/^###\s+/, '')}</h4>`;
      if (/^##\s+/.test(line)) return `<h3 class="msg-heading" dir="auto">${line.replace(/^##\s+/, '')}</h3>`;
      if (/^#\s+/.test(line)) return `<h3 class="msg-heading" dir="auto">${line.replace(/^#\s+/, '')}</h3>`;
      if (/^[-*]\s+/.test(line)) return `<div class="msg-list-item" dir="auto">• ${line.replace(/^[-*]\s+/, '')}</div>`;
      return `<span class="msg-text-line" dir="auto">${line}</span>`;
    });
    let out = lines.join('<br>');
    blocks.forEach((b, i) => { out = out.replace(`@@CODEBLOCK_${i}@@`, b); out = out.replace(`@@TABLEBLOCK_${i}@@`, b); });
    return out;
  }

  window.__yaiSources = window.__yaiSources || [];
  function highlightInViewer(excerpt) {
    const body = $('#viewerDocBody');
    if (!body || !excerpt) return;
    $$('mark.doc-highlight', body).forEach((m) => m.replaceWith(document.createTextNode(m.textContent || '')));
    body.normalize();
    const needle = String(excerpt).trim().slice(0, 60);
    if (needle.length < 6) return;
    const candidates = [needle, needle.slice(0, 32), ...(needle.split(/\s+/).filter((w) => w.length >= 3).slice(0, 2))];
    const walker = document.createTreeWalker(body, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      const val = node.nodeValue || '';
      const hit = candidates.find((c) => c && val.includes(c));
      if (!hit) continue;
      const pos = val.indexOf(hit), range = document.createRange();
      range.setStart(node, pos); range.setEnd(node, pos + hit.length);
      const mark = document.createElement('mark'); mark.className = 'doc-highlight';
      try { range.surroundContents(mark); mark.scrollIntoView({ behavior: 'smooth', block: 'center' }); } catch {}
      break;
    }
  }
  function openSourceDrawer(idx) {
    const s = window.__yaiSources[idx], dr = $('#sourceDrawer');
    if (!s || !dr) return;
    text('sourceDrawerTitle', s.title || s.source || t('تفاصيل المصدر', 'Source details'));
    const metaEl = $('#sourceDrawerMeta');
    if (metaEl) {
      const badges = [s.source_type || s.source || t('مصدر', 'Source'), s.verification_status || 'unverified', s.content_inspected ? t('محتوى مفحوص', 'Inspected') : t('مقتطف أولي', 'Snippet'), s.page ? `${t('ص', 'p.')} ${s.page}` : null].filter(Boolean);
      metaEl.innerHTML = badges.map((b) => `<span class="source-badge">${esc(b)}</span>`).join('');
    }
    const excerpt = s.excerpt || s.snippet || t('لا يتوفر نص مقتطف لهذا المصدر.', 'No excerpt available for this source.');
    text('sourceDrawerExcerpt', excerpt);
    const lnk = $('#sourceDrawerLink');
    if (lnk) { if (s.url && /^https?:\/\//i.test(s.url)) { lnk.href = s.url; lnk.hidden = false; } else lnk.hidden = true; }
    const fb = $('#sourceFeedbackBtn');
    if (fb) { fb.hidden = !s.evidence_id; fb.dataset.evidenceId = s.evidence_id || ''; }
    dr.hidden = false;
    if (s.excerpt || s.snippet) highlightInViewer(s.excerpt || s.snippet);
  }
  $('#sourceDrawerClose')?.addEventListener('click', () => { const dr = $('#sourceDrawer'); if (dr) dr.hidden = true; });
  $('#sourceFeedbackBtn')?.addEventListener('click', async (e) => {
    const eid = e.currentTarget.dataset.evidenceId;
    if (!eid) return;
    const reason = window.prompt(t('اكتب ملاحظتك حول هذا الدليل أو الاستشهاد:', 'Write your note about this evidence:'));
    if (!reason || reason.trim().length < 2) return;
    try { await api('/api/sources/feedback', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ evidence_id: eid, reason: reason.trim() }) }); toast(t('تم إرسال ملاحظة الدليل بنجاح', 'Evidence feedback submitted'), 'success'); }
    catch (err) { toast(err.message, 'error'); }
  });
  document.addEventListener('click', async (e) => {
    const cbtn = e.target.closest('[data-copy-code]');
    if (cbtn) {
      const ok = await copyText(cbtn.closest('.msg-code-wrap')?.querySelector('code')?.textContent || '', t('تم نسخ الكود', 'Code copied'));
      if (ok) { cbtn.textContent = t('تم النسخ ✓', 'Copied ✓'); window.setTimeout(() => { cbtn.textContent = t('نسخ', 'Copy'); }, 1500); }
      return;
    }
    const rbtn = e.target.closest('[data-copy-reply]');
    if (rbtn) {
      const ok = await copyText(rbtn.closest('.message.assistant')?.querySelector('.message-content')?.textContent || '', t('تم نسخ الرد', 'Reply copied'));
      if (ok) { rbtn.textContent = t('تم النسخ ✓', 'Copied ✓'); window.setTimeout(() => { rbtn.textContent = t('نسخ الرد', 'Copy reply'); }, 1500); }
      return;
    }
    const btn = e.target.closest('[data-source-idx]');
    if (btn) openSourceDrawer(Number(btn.dataset.sourceIdx));
  });

  // ---------------------------------------------------------------------------
  // Portal 03 — AI Assistant + Split View + Document Viewer
  // ---------------------------------------------------------------------------
  function openAuthModal(mode = 'register') { const m = $('#authModal'); if (m) { m.hidden = false; setAuthMode(mode); } }
  function closeAuthModal() { const m = $('#authModal'); if (m) m.hidden = true; }
  function setAuthMode(mode) {
    $$('[data-auth-mode]').forEach((b) => b.classList.toggle('active', b.dataset.authMode === mode));
    if ($('#registerForm')) $('#registerForm').hidden = mode !== 'register';
    if ($('#loginForm')) $('#loginForm').hidden = mode !== 'login';
    text('authTitle', mode === 'register' ? t('إنشاء حساب مجاني', 'Create a free account') : t('تسجيل الدخول', 'Sign in'));
  }
  function updatePublicQuota(count, limit) {
    text('usageCount', `${count} / ${limit}`);
    text('usageText', document.body.dataset.authenticated === 'true' ? t('رسائل مجانية للحساب يومياً', 'Free daily messages (account)') : t('رسائل مجانية للزائر يومياً', 'Free daily messages (guest)'));
    const fill = $('#quotaFill'); if (fill) fill.style.width = `${Math.min(100, (count / Math.max(1, limit)) * 100)}%`;
  }
  function initSplitResizer() {
    const resizer = $('#splitResizer'), ws = $('#splitWorkspace') || resizer?.parentElement || document.documentElement;
    if (!resizer) return;
    const clamp = (v) => Math.max(28, Math.min(60, v));
    const applyW = (pct) => {
      const c = clamp(pct);
      ws.style.setProperty('--viewer-w', `${c.toFixed(1)}%`);
      document.documentElement.style.setProperty('--viewer-w', `${c.toFixed(1)}%`);
      resizer.setAttribute('aria-valuenow', String(Math.round(c)));
      localStorage.setItem('yai_viewer_w', c.toFixed(1));
    };
    const saved = Number(localStorage.getItem('yai_viewer_w'));
    if (Number.isFinite(saved) && saved >= 28 && saved <= 60) applyW(saved);
    let dragging = false;
    resizer.addEventListener('pointerdown', (e) => { dragging = true; resizer.classList.add('is-dragging'); resizer.setPointerCapture?.(e.pointerId); });
    resizer.addEventListener('pointermove', (e) => {
      if (!dragging) return;
      const r = ws.getBoundingClientRect(); if (!r.width) return;
      const dist = document.documentElement.dir === 'rtl' ? (e.clientX - r.left) : (r.right - e.clientX);
      applyW((dist / r.width) * 100);
    });
    const stop = () => { dragging = false; resizer.classList.remove('is-dragging'); };
    resizer.addEventListener('pointerup', stop);
    resizer.addEventListener('pointercancel', stop);
    resizer.addEventListener('keydown', (e) => {
      const cur = parseFloat(getComputedStyle(ws).getPropertyValue('--viewer-w')) || 40;
      const step = e.shiftKey ? 5 : 2, rtl = document.documentElement.dir === 'rtl';
      if (e.key === 'ArrowLeft') { e.preventDefault(); applyW(cur + (rtl ? -step : step)); }
      else if (e.key === 'ArrowRight') { e.preventDefault(); applyW(cur + (rtl ? step : -step)); }
    });
  }
  function initDocViewer() {
    const pane = $('#docViewerPane'), body = $('#viewerDocBody');
    const zoomOut = $('#viewerZoomOut'), zoomIn = $('#viewerZoomIn'), zoomLabel = $('#viewerZoomLabel');
    const fsBtn = $('#viewerFullscreenBtn'), closeBtn = $('#viewerCloseBtn'), toggleBtn = $('#docViewerToggle'), deleteBtn = $('#viewerDeleteBtn');
    if (!pane) return { loadDocument: async () => {} };
    let zoom = 100;
    const setZoom = (v) => { zoom = Math.max(60, Math.min(200, v)); if (body) body.style.fontSize = `${zoom}%`; if (zoomLabel) zoomLabel.textContent = `${zoom}%`; };
    const setOpen = (open) => { pane.hidden = !open; pane.classList.toggle('is-open', open); document.body.classList.toggle('split-view-open', open); toggleBtn?.setAttribute('aria-expanded', String(open)); };
    setZoom(100);
    setOpen(false);
    zoomOut?.addEventListener('click', () => setZoom(zoom - 10));
    zoomIn?.addEventListener('click', () => setZoom(zoom + 10));
    fsBtn?.addEventListener('click', () => fsBtn.setAttribute('aria-pressed', String(pane.classList.toggle('is-fullscreen'))));
    closeBtn?.addEventListener('click', () => setOpen(false));
    deleteBtn?.addEventListener('click', async () => {
      const documentId = activeDocumentId;
      if (!documentId || deleteBtn.disabled) return;
      const confirmed = await confirmAction(
        t('حذف المستند', 'Remove document'),
        t('سيتم حذف الملف المرفوع وفهرسه من مساحة حسابك. لا يمكن التراجع عن هذا الإجراء.', 'The uploaded file and its index will be removed from your account. This cannot be undone.'),
        t('حذف المستند', 'Remove document')
      );
      if (!confirmed) return;
      deleteBtn.disabled = true;
      try {
        await api(`/api/chat/documents/${encodeURIComponent(documentId)}`, { method: 'DELETE' });
        if (activeDocumentId === documentId) activeDocumentId = null;
        const active = $('#activeDoc'); if (active) { active.hidden = true; active.textContent = ''; }
        const retrieval = $('#retrievalMode');
        if (retrieval?.value === 'selected_document_only') {
          retrieval.value = 'automatic';
          localStorage.setItem('yai_chat_retrievalMode', 'automatic');
        }
        if (body) body.innerHTML = `<div class="empty">${esc(t('تم حذف المستند من مساحة حسابك.', 'Document removed from your workspace.'))}</div>`;
        text('viewerDocTitle', t('عارض المستند', 'Document viewer'));
        text('topbarDocName', t('لا يوجد مستند محدد', 'No document selected'));
        text('viewerPageLabel', '—');
        setOpen(false);
        toast(t('تم حذف المستند وملفه وفهرسه.', 'Document, uploaded file and index removed.'), 'success');
      } catch (error) {
        toast(error.message || t('تعذر حذف المستند.', 'Unable to remove document.'), 'error');
      } finally {
        deleteBtn.disabled = false;
      }
    });
    toggleBtn?.addEventListener('click', () => setOpen(pane.hidden));
    const loadDocument = async (docId) => {
      if (!docId) return;
      activeDocumentId = docId; setOpen(true);
      if (body) body.innerHTML = `<div class="empty">${esc(t('جارٍ تحميل المستند...', 'Loading document...'))}</div>`;
      try {
        const [info, outlineRes] = await Promise.all([api(`/api/chat/documents/${encodeURIComponent(docId)}`), api(`/api/chat/documents/${encodeURIComponent(docId)}/outline`).catch(() => null)]);
        const name = info.filename || outlineRes?.filename || t('مستند', 'Document');
        const pages = info.pages || outlineRes?.pages || '—';
        text('viewerDocTitle', name); text('topbarDocName', name); text('viewerPageLabel', `${pages} ${t('صفحة', 'pages')}`);
        const active = $('#activeDoc'); if (active) { active.hidden = false; active.textContent = `${name} · ${pages} ${t('صفحة', 'pages')}`; }
        const sections = outlineRes?.outline || [];
        if (body) {
          body.innerHTML = `<div class="viewer-meta"><h3>${esc(name)}</h3><p class="muted">${esc(t('الصفحات:', 'Pages:'))} ${esc(pages)} · ${esc(t('المقاطع المفهرسة:', 'Chunks:'))} ${esc(info.chunks ?? '—')}</p></div>`
            + (sections.length ? sections.map((sec) => `<section class="viewer-section" data-page="${esc(sec.page || 1)}"><div class="viewer-page-tag">${esc(t('صفحة', 'Page'))} ${esc(sec.page || 1)}</div><p>${esc(sec.summary || '')}</p></section>`).join('')
              : `<p class="muted">${esc(t('المستند مفهرس وجاهز للأسئلة.', 'Document is indexed and ready for Q&A.'))}</p>`);
        }
      } catch (err) { if (body) body.innerHTML = `<div class="empty">${esc(err.message)}</div>`; toast(err.message, 'error'); }
    };
    return { loadDocument, setOpen };
  }

  async function initAssistant() {
    const user = await me();
    document.body.dataset.authenticated = user ? 'true' : 'false';
    if ($('#openAuth')) $('#openAuth').hidden = !!user;
    if ($('#logoutBtn')) $('#logoutBtn').hidden = !user;
    text('accountLabel', user ? user.username : t('زائر', 'Guest'));

    const day = new Date().toISOString().slice(0, 10), quotaKey = `yai_usage_${user ? 'account' : 'guest'}`;
    let usage = { day, count: 0 }; try { usage = JSON.parse(localStorage.getItem(quotaKey) || '{}'); } catch {}
    if (usage.day !== day) usage = { day, count: 0 };
    updatePublicQuota(usage.count || 0, user ? 30 : 8);

    for (const [name, fallback] of Object.entries({ language: 'auto', detail: 'balanced', style: 'clear', retrievalMode: 'automatic', aiMode: 'fast' })) {
      const el = name === 'retrievalMode' || name === 'aiMode' ? $(`#${name}`) : $(`#response${name[0].toUpperCase()}${name.slice(1)}`);
      if (el) {
        const saved = localStorage.getItem(`yai_chat_${name}`);
        const allowedModes = ['fast', 'deep', 'agent'];
        const value = name === 'aiMode' ? (allowedModes.includes(saved) ? saved : fallback) : (saved || fallback);
        el.value = value;
        if (name === 'aiMode' && saved !== value) localStorage.setItem(`yai_chat_${name}`, value);
        el.addEventListener('change', () => localStorage.setItem(`yai_chat_${name}`, el.value));
      }
    }
    api('/api/ai/modes').then((modeState) => {
      const modeSelect = $('#aiMode');
      if (!modeSelect) return;
      let firstAvailableMode = null;
      for (const option of modeSelect.options) {
        const state = modeState.modes?.[option.value];
        const baseLabel = option.dataset.baseLabel || option.textContent;
        option.dataset.baseLabel = baseLabel;
        const unavailable = Boolean(state && (!state.enabled || !state.configured));
        option.disabled = unavailable;
        if (state && !state.enabled) option.textContent = baseLabel + ' — غير متاح حالياً';
        else if (state && !state.configured) option.textContent = baseLabel + ' — يتطلب إعداداً';
        else option.textContent = baseLabel;
        if (!unavailable && firstAvailableMode === null) firstAvailableMode = option.value;
      }
      if (!firstAvailableMode) {
        modeSelect.disabled = true;
        const sendButton = $('#sendMessage');
        if (sendButton) sendButton.disabled = true;
        toast(t('لا توجد أوضاع ذكاء اصطناعي متاحة حالياً.', 'No AI modes are currently available.'), 'error');
        return;
      }
      if (modeSelect.selectedOptions[0]?.disabled) {
        modeSelect.value = firstAvailableMode;
        localStorage.setItem('yai_chat_aiMode', firstAvailableMode);
      }
    }).catch(() => { /* Preserve current choices when the capability endpoint is temporarily unavailable. */ });
    $('#openAuth')?.addEventListener('click', () => openAuthModal('login'));
    $$('[data-close-auth]').forEach((b) => b.addEventListener('click', closeAuthModal));
    $$('[data-auth-mode]').forEach((b) => b.addEventListener('click', () => setAuthMode(b.dataset.authMode)));
    $('#registerForm')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      const form = e.currentTarget;
      const btn = form.querySelector('button[type=submit]');
      const usernameInput = $('#registerUsername');
      const passwordInput = $('#registerPassword');
      const confirmInput = $('#registerPasswordConfirm');
      const username = (usernameInput?.value || '').trim();
      const password = passwordInput?.value || '';
      if (btn?.disabled) return;
      if (!/^[A-Za-z0-9_.-]{3,64}$/.test(username)) {
        text('registerStatus', t('اسم المستخدم يجب أن يكون من 3 إلى 64 حرفاً إنجليزياً أو رقماً أو _ أو . أو - فقط.', 'Username must be 3–64 characters and use only English letters, numbers, _, . or -.'));
        usernameInput?.focus(); return;
      }
      if (password.length < 8) {
        text('registerStatus', t('كلمة المرور يجب ألا تقل عن 8 أحرف.', 'Password must contain at least 8 characters.'));
        passwordInput?.focus(); return;
      }
      if (password !== (confirmInput?.value || '')) {
        text('registerStatus', t('كلمتا المرور غير متطابقتين.', 'Passwords do not match.'));
        confirmInput?.focus(); return;
      }
      if (btn) btn.disabled = true;
      text('registerStatus', t('جارٍ إنشاء الحساب...', 'Creating account...'));
      try {
        const d = await api('/api/auth/register', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username: username.toLowerCase(), password }) });
        if (d.access_token) localStorage.setItem('yemen_ai_token', d.access_token);
        closeAuthModal(); toast(t('تم إنشاء حسابك المجاني وحفظ محادثاتك', 'Account created'), 'success'); location.reload();
      } catch (err) { text('registerStatus', err?.message || t('تعذر إنشاء الحساب. تحقق من البيانات وحاول مجدداً.', 'Could not create account. Check your details and try again.')); }
      finally { if (btn) btn.disabled = false; }
    });
    $('#openSettings')?.addEventListener('click', () => { if ($('#settingsPanel')) $('#settingsPanel').hidden = !$('#settingsPanel').hidden; closeSidebar(); });
    $('#settingsClose')?.addEventListener('click', () => { if ($('#settingsPanel')) $('#settingsPanel').hidden = true; });

    initSplitResizer();
    const docViewer = initDocViewer();

    // Unified composer action menu: all actions stay anchored to the input.
    const composerMenu = $('#composerMenu'), composerAdd = $('#composerAddButton');
    const setComposerMenu = (open) => {
      if (!composerMenu || !composerAdd) return;
      composerMenu.hidden = !open;
      composerAdd.setAttribute('aria-expanded', String(open));
    };
    composerAdd?.addEventListener('click', () => setComposerMenu(composerMenu.hidden));
    composerMenu?.addEventListener('click', (event) => {
      if (event.target.closest('label, button')) setComposerMenu(false);
    });
    document.addEventListener('click', (event) => {
      if (composerMenu && !composerMenu.hidden && !event.target.closest('#composerMenu, #composerAddButton')) setComposerMenu(false);
    });
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && composerMenu && !composerMenu.hidden) {
        setComposerMenu(false); composerAdd?.focus();
      }
    });
    $('#composerAnalysisAction')?.addEventListener('click', () => {
      setComposerMenu(false);
      $('#pythonToolsToggle')?.click();
    });
    $('#composerSettingsAction')?.addEventListener('click', () => {
      setComposerMenu(false);
      const panel = $('#settingsPanel'); if (panel) panel.hidden = false;
      closeSidebar();
    });
    $$('[data-open-analysis]').forEach((button) => button.addEventListener('click', () => {
      if ($('#pythonToolsPanel')?.hidden) $('#pythonToolsToggle')?.click();
    }));

    $('#fileUpload')?.addEventListener('change', async (e) => {
      if (document.body.dataset.authenticated !== 'true') { e.target.value = ''; openAuthModal('register'); toast(t('أنشئ حساباً مجانياً أولاً لإرفاق المستندات', 'Sign in first to upload documents'), 'warn'); return; }
      const f = e.target.files?.[0]; if (!f) return;
      activeChatTableFile = /\.(csv|xlsx)$/i.test(f.name) ? f : null;
      activeChatTableAnalysis = null;
      resolveActiveChatTableAnalysis?.(null);
      resolveActiveChatTableAnalysis = null;
      activeChatTableAnalysisPromise = activeChatTableFile ? new Promise((resolve) => { resolveActiveChatTableAnalysis = resolve; }) : Promise.resolve(null);
      const fd = new FormData(); fd.append('file', f);
      try {
        const d = await api('/api/chat/documents', { method: 'POST', body: fd });
        const active = $('#activeDoc'); if (active) { active.hidden = false; active.textContent = `${d.filename} · ${d.pages || '—'} ${t('صفحة', 'pages')}`; }
        activeDocumentId = d.document_id || null;
        const retrieval = $('#retrievalMode'); if (retrieval) { retrieval.value = 'selected_document_only'; localStorage.setItem('yai_chat_retrievalMode', retrieval.value); }
        toast(t('تم رفع المستند وقراءته. ستعتمد الإجابات الآن على هذا المستند.', 'Document indexed. Replies will now use this document as their source.'), 'success');
        if (d.document_id) await docViewer.loadDocument(d.document_id);

        if (/\.(csv|xlsx)$/i.test(f.name)) {
          try {
            const analysisForm = new FormData(); analysisForm.append('file', f);
            const analysis = await api('/api/tools/analyze-file', { method: 'POST', body: analysisForm });
            activeChatTableAnalysis = analysis;
            resolveActiveChatTableAnalysis?.(analysis);
            resolveActiveChatTableAnalysis = null;
            const lines = [
              `### ${t('تحليل الملف', 'File analysis')}: ${analysis.source_filename || f.name}`,
              `- ${t('عدد الصفوف', 'Rows')}: ${analysis.rows}`,
              `- ${t('عدد الأعمدة', 'Columns')}: ${analysis.columns.length}`,
              `- ${t('الأعمدة', 'Column names')}: ${analysis.columns.join('، ')}`,
              `- ${t('الصفوف المكررة', 'Duplicate rows')}: ${analysis.duplicate_rows ?? 0}`,
              `- ${t('القيم المفقودة', 'Missing values')}: ${Object.entries(analysis.missing_values || {}).map(([name, count]) => `${name}: ${count}`).join('، ')}`,
              ...Object.entries(analysis.numeric_statistics || {}).map(([name, stats]) =>
                `- ${name}: ${t('المتوسط', 'mean')}=${stats.mean ?? '—'}, ${t('الوسيط', 'median')}=${stats.median ?? '—'}, ${t('الانحراف المعياري', 'std')}=${stats.std ?? '—'}, ${t('القيم الشاذة', 'outliers')}=${analysis.outlier_summary?.[name]?.count ?? 0}`
              ),
              analysis.truncated_to_10000_rows ? t('ملاحظة: تم الاقتصار على أول 10,000 صف.', 'Note: Analysis is limited to the first 10,000 rows.') : ''
            ].filter(Boolean);
            drawMsg('assistant', lines.join('\n'));
          } catch (analysisError) {
            activeChatTableAnalysis = null;
            resolveActiveChatTableAnalysis?.(null);
            resolveActiveChatTableAnalysis = null;
            toast(t('تم إرفاق الملف، لكن تعذر إكمال التحليل التلقائي: ', 'File attached, but automatic analysis failed: ') + analysisError.message, 'warn');
          }
        }
      } catch (err) { resolveActiveChatTableAnalysis?.(null); resolveActiveChatTableAnalysis = null; activeChatTableAnalysis = null; toast(err.message, 'error'); } finally { e.target.value = ''; }
    });

    const newId = () => `chat-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    const messages = $('#messages'), welcome = $('#chatWelcome');
    const cleanPrompt = (v) => String(v || '').replace(/^\[تفضيلات المستخدم:[\s\S]*?\]\n\n/, '');
    const drawMsg = (role, content) => {
      if (!messages) return;
      const kind = role === 'user' ? 'user' : 'assistant';
      messages.insertAdjacentHTML('beforeend', `<article class="message ${kind}"><div class="message-content" dir="auto">${kind === 'assistant' ? formatRichMessage(cleanPrompt(content)) : esc(cleanPrompt(content))}</div>${kind === 'assistant' ? `<div class="msg-actions"><button type="button" class="msg-copy-btn" data-copy-reply>${esc(t('نسخ الرد', 'Copy reply'))}</button></div>` : ''}</article>`);
    };
    const ensureChatPlotly = () => {
      if (window.Plotly) return Promise.resolve(true);
      return new Promise((resolve) => {
        const script = document.createElement('script');
        script.src = '/api/tools/plotly.js';
        script.onload = () => resolve(!!window.Plotly);
        script.onerror = () => resolve(false);
        document.head.append(script);
      });
    };
    const appendChartFallback = (host, figure) => {
      const trace = figure?.data?.[0] || {};
      const labels = trace.labels || trace.x || [];
      const values = trace.values || trace.y || [];
      const table = document.createElement('table');
      table.className = 'msg-table';
      const head = document.createElement('thead');
      const headerRow = document.createElement('tr');
      const leftHead = document.createElement('th');
      leftHead.textContent = trace.labels ? t('الفئة', 'Category') : t('المحور الأفقي', 'X axis');
      headerRow.append(leftHead);
      if (values.length) {
        const rightHead = document.createElement('th');
        rightHead.textContent = t('القيمة', 'Value');
        headerRow.append(rightHead);
      }
      head.append(headerRow);
      const body = document.createElement('tbody');
      const count = Math.min(labels.length, 100);
      for (let index = 0; index < count; index += 1) {
        const row = document.createElement('tr');
        const labelCell = document.createElement('td');
        labelCell.textContent = String(labels[index] ?? '');
        row.append(labelCell);
        if (values.length) {
          const valueCell = document.createElement('td');
          valueCell.textContent = String(values[index] ?? '');
          row.append(valueCell);
        }
        body.append(row);
      }
      table.append(head, body);
      const wrapper = document.createElement('div');
      wrapper.className = 'msg-table-wrap message-chart-fallback';
      wrapper.append(table);
      host.replaceChildren(wrapper);
    };
    const appendChatChart = async (article, promptText) => {
      if (!activeChatTableFile || !activeChatTableAnalysis) return;
      const analysis = activeChatTableAnalysis;
      const numeric = Object.keys(analysis.numeric_statistics || analysis.numeric_summary || {});
      const columns = analysis.columns || [];
      const lower = String(promptText || '').toLowerCase();
      const kind = /\b(pie|donut)\b|دائري|دائرة/.test(lower) ? 'pie'
        : /\bscatter\b|انتشار/.test(lower) ? 'scatter'
        : /\bhistogram\b|مدرج/.test(lower) ? 'histogram'
        : /\bbox(?:\s*plot)?\b|صندوقي/.test(lower) ? 'box'
        : /\bline\b|خطي|اتجاه/.test(lower) ? 'line'
        : 'bar';
      let x = '';
      let y = '';
      if (kind === 'histogram') {
        x = numeric[0] || '';
      } else if (kind === 'scatter') {
        x = numeric[0] || '';
        y = numeric[1] || '';
      } else {
        x = columns.find((column) => !numeric.includes(column)) || columns[0] || '';
        y = numeric.find((column) => column !== x) || '';
      }
      if (!x || (kind !== 'histogram' && !y)) {
        throw new Error(t('لا توجد أعمدة مناسبة لإنشاء الرسم من الملف الحالي.', 'The active file has no suitable columns for this chart.'));
      }
      const body = new FormData();
      body.append('file', activeChatTableFile);
      body.append('x', x);
      body.append('y', y);
      body.append('kind', kind);
      const result = await api('/api/tools/chart-file', { method: 'POST', body });
      const content = article.querySelector('.message-content');
      if (!content) return;
      const section = document.createElement('section');
      section.className = 'message-chart';
      const title = document.createElement('p');
      title.className = 'message-chart-title';
      title.textContent = t('رسم من الملف: ', 'Chart from file: ') + activeChatTableFile.name;
      const host = document.createElement('div');
      host.className = 'message-chart-plot';
      host.setAttribute('role', 'img');
      host.setAttribute('aria-label', t('رسم بياني مستخرج من الملف المرفق', 'Chart generated from the attached file'));
      section.append(title, host);
      content.append(section);
      if (await ensureChatPlotly()) {
        try {
          const layout = {
            ...(result.chart.layout || {}),
            font: { ...(result.chart.layout?.font || {}), family: 'Tahoma, Arial, sans-serif' },
            autosize: true,
            xaxis: { ...(result.chart.layout?.xaxis || {}), automargin: true },
            yaxis: { ...(result.chart.layout?.yaxis || {}), automargin: true },
          };
          await window.Plotly.newPlot(host, result.chart.data, layout, { responsive: true, displaylogo: false });
        } catch {
          appendChartFallback(host, result.chart);
        }
      } else {
        appendChartFallback(host, result.chart);
      }
    };
    const showEmpty = () => { if (messages) { messages.innerHTML = ''; messages.hidden = true; } if (welcome) welcome.hidden = false; };
    const showConv = (items) => {
      if (!messages) return;
      messages.innerHTML = ''; (items || []).forEach((it) => drawMsg(it.role, it.content));
      const has = !!(items && items.length); messages.hidden = !has; if (welcome) welcome.hidden = has;
      $('#chatScrollArea')?.scrollTo({ top: $('#chatScrollArea').scrollHeight });
    };

    let historyItems = [];
    const renderHistory = () => {
      const list = $('#conversationList'); if (!list) return;
      const term = ($('#conversationSearch')?.value || '').trim().toLowerCase();
      const vis = historyItems.filter((x) => (x.title || '').toLowerCase().includes(term));
      list.innerHTML = vis.length ? vis.map((x) => (
        `<div class="conversation-row ${x.id === activeConversationId ? 'active' : ''}"><button type="button" class="conversation-open" data-open-session="${esc(x.id)}"><span>${esc(x.title || t('محادثة جديدة', 'New chat'))}</span><small>${esc(x.message_count ?? 0)}</small></button>`
        + `<button type="button" class="conversation-delete" data-delete-session="${esc(x.id)}" aria-label="${esc(t('حذف المحادثة', 'Delete chat'))}">×</button></div>`
      )).join('') : `<p class="conversation-empty">${esc(term ? t('لا توجد نتائج مطابقة.', 'No matching chats.') : t('ستظهر محادثاتك السابقة هنا.', 'Your chats will appear here.'))}</p>`;
    };
    refreshPublicConversationList = async () => { try { historyItems = (await api('/api/conversations')).conversations || []; } catch { historyItems = []; } renderHistory(); };
    const loadConv = async (id) => {
      activeConversationId = id; localStorage.setItem('yemen_ai_session', id); closeSidebar();
      try { showConv(await api(`/api/conversations/${encodeURIComponent(id)}`)); renderHistory(); } catch (err) { toast(err.message, 'error'); }
    };

    $('#conversationList')?.addEventListener('click', async (e) => {
      const rm = e.target.closest('[data-delete-session]');
      if (rm) {
        e.stopPropagation();
        if (!await confirmAction(t('حذف المحادثة', 'Delete conversation'), t('حذف هذه المحادثة نهائياً؟', 'Delete permanently?'), t('حذف', 'Delete'))) return;
        const id = rm.dataset.deleteSession;
        try {
          await api(`/api/conversations/${encodeURIComponent(id)}`, { method: 'DELETE' });
          historyItems = historyItems.filter((x) => x.id !== id);
          if (activeConversationId === id) { activeConversationId = newId(); localStorage.setItem('yemen_ai_session', activeConversationId); showEmpty(); }
          renderHistory(); toast(t('تم حذف المحادثة', 'Deleted'), 'success');
        } catch (err) { toast(err.message, 'error'); }
        return;
      }
      const openItem = e.target.closest('[data-open-session]');
      if (openItem) await loadConv(openItem.dataset.openSession);
    });
    $('#conversationSearch')?.addEventListener('input', renderHistory);
    $('#newConversation')?.addEventListener('click', () => { window.YemenAIVoice?.stopSpeaking(); activeConversationId = newId(); localStorage.setItem('yemen_ai_session', activeConversationId); showEmpty(); closeSidebar(); $('#message')?.focus(); renderHistory(); });
    $$('[data-prompt]').forEach((b) => b.addEventListener('click', () => { const m = $('#message'); if (!m || !b.dataset.prompt) return; m.value = b.dataset.prompt; m.dispatchEvent(new Event('input', { bubbles: true })); $('#chatForm')?.requestSubmit(); }));

    $('#chatForm')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      const msgEl = $('#message');
      const sendButton = $('#sendMessage');
      const voiceButton = $('#voiceRecordButton');
      if (!msgEl || !messages || sendButton?.dataset.sending === 'true') return;
      if (sendButton) { sendButton.dataset.sending = 'true'; sendButton.disabled = true; }
      if (voiceButton) voiceButton.disabled = true;
      try {
        if (window.YemenAIVoice?.isRecording()) {
          if ($('#voiceStatus')) { $('#voiceStatus').textContent = t('جارٍ إنهاء التسجيل وتفريغ الكلام...', 'Finishing recording and transcribing...'); $('#voiceStatus').hidden = false; }
          await window.YemenAIVoice.stopAndGetTranscript();
        }
      } catch (voiceError) {
        toast(voiceError.message || t('تعذر إنهاء التسجيل الصوتي.', 'Unable to finish the voice recording.'), 'error');
        if (sendButton) { sendButton.disabled = false; delete sendButton.dataset.sending; }
        if (voiceButton) voiceButton.disabled = false;
        return;
      }
      const q = (msgEl.value || '').trim();
      if (!q) {
        if (window.YemenAIVoice?.hasPendingAudio()) toast(t('لم يتم العثور على نص لإرساله. تأكد من وضوح الصوت أو اكتب رسالتك.', 'No transcribed text was found. Check the audio or type a message.'), 'warn');
        if (sendButton) { sendButton.disabled = false; delete sendButton.dataset.sending; }
        if (voiceButton) voiceButton.disabled = false;
        return;
      }
      $('#chatForm')?.setAttribute('aria-busy', 'true');
      const lang = $('#responseLanguage')?.value || 'auto', detail = $('#responseDetail')?.value || 'balanced', style = $('#responseStyle')?.value || 'clear', mode = $('#retrievalMode')?.value || 'automatic', aiMode = $('#aiMode')?.value || 'fast';
      const L = { ar: 'أجب باللغة العربية.', en: 'Answer in English.', auto: 'استخدم لغة السؤال.' };
      const D = { brief: 'اجعل الإجابة مختصرة.', balanced: 'وازن بين الوضوح والتفصيل.', detailed: 'قدّم إجابة مفصلة ومنظمة.' };
      const S = { clear: 'استخدم أسلوباً واضحاً ومباشراً.', academic: 'استخدم أسلوباً أكاديمياً.', technical: 'استخدم أسلوباً تقنياً دقيقاً.' };
      const prefsText = `${L[lang] || L.auto} ${D[detail] || D.balanced} ${S[style] || S.clear}`.trim();
      activeConversationId = activeConversationId || localStorage.getItem('yemen_ai_session') || newId();
      localStorage.setItem('yemen_ai_session', activeConversationId);
      if (welcome) welcome.hidden = true; messages.hidden = false;
      messages.insertAdjacentHTML('beforeend', `<article class="message user"><div class="message-content">${esc(q)}</div></article><article class="message assistant" id="pending" role="status" aria-live="polite" aria-atomic="true"><div class="message-content">${esc(t('جارٍ إعداد الرد...', 'Thinking...'))}</div></article>`);
      msgEl.value = ''; msgEl.style.height = 'auto'; msgEl.dispatchEvent(new Event('input', { bubbles: true }));
      try {
        const d = await api('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: q, preferences: prefsText, session_id: activeConversationId, document_id: activeDocumentId && mode === 'selected_document_only' ? activeDocumentId : null, retrieval_mode: mode, ai_mode: aiMode }) });
        window.YemenAIVoice?.clearAfterSend();
        $('#pending')?.remove();
        const sources = d.sources?.length ? `<details class="message-sources"><summary class="message-sources-toggle">${esc(t('عرض المصادر', 'Show sources'))} (${d.sources.length})</summary><div class="message-sources-list">${d.sources.map((s, i) => {
          const idx = window.__yaiSources.push(s) - 1;
          const ext = s.url && /^https?:\/\//i.test(s.url) ? ` <a class="msg-link" href="${esc(s.url)}" target="_blank" rel="noopener noreferrer" aria-label="${esc(t('فتح المصدر الأصلي', 'Open original source'))}">↗</a>` : '';
          return `<button type="button" class="source-chip-btn citation-chip" data-source-idx="${idx}">${esc(`[${i + 1}] ${s.title || s.source || t('مصدر', 'Source')}${s.page ? ` · ${t('ص', 'p.')} ${s.page}` : ''}`)}</button>${ext}`;
        }).join('')}</div></details>` : '';
        messages.insertAdjacentHTML('beforeend', `<article class="message assistant"><div class="message-content" dir="auto">${formatRichMessage(d.reply || d.detail || t('لم يصل رد نصي.', 'No text reply.'))}</div>${sources}<div class="msg-actions"><button type="button" class="msg-copy-btn" data-copy-reply>${esc(t('نسخ الرد', 'Copy reply'))}</button></div></article>`);
        const chartIntentText = q.toLowerCase();
        const chartNegated = /لا\s*(?:أريد|اريد|ترسم|تنشئ|تعمل)|بدون.{0,12}(?:رسم|مخطط)|\b(?:no|don't|do not|without)\b.{0,24}\b(?:chart|plot|graph)\b/.test(chartIntentText);
        const chartRequested = !chartNegated && (/\b(chart|plot|graph)\b|رسم|مخطط|بياني/.test(chartIntentText));
        if (chartRequested) {
          const requestedFile = activeChatTableFile;
          const pendingAnalysis = activeChatTableAnalysisPromise;
          const resolvedAnalysis = activeChatTableAnalysis || await pendingAnalysis;
          if (requestedFile && requestedFile === activeChatTableFile && resolvedAnalysis) {
            activeChatTableAnalysis = resolvedAnalysis;
            try { await appendChatChart(messages.lastElementChild, q); }
            catch (chartError) { toast(t('تعذر إنشاء الرسم: ', 'Could not create chart: ') + chartError.message, 'warn'); }
          } else {
            toast(t('أرفق ملف CSV أو XLSX أولاً وانتظر اكتمال تحليله لإنشاء رسم من بياناته.', 'Attach a CSV or XLSX file and wait for its analysis before creating a chart.'), 'warn');
          }
        }
        const curDay = new Date().toISOString().slice(0, 10), key = `yai_usage_${document.body.dataset.authenticated === 'true' ? 'account' : 'guest'}`;
        let u = { day: curDay, count: 0 }; try { u = JSON.parse(localStorage.getItem(key) || '{}'); } catch {}
        if (u.day !== curDay) u = { day: curDay, count: 0 }; u.count = (u.count || 0) + 1; localStorage.setItem(key, JSON.stringify(u));
        updatePublicQuota(u.count, document.body.dataset.authenticated === 'true' ? 30 : 8);
        if (d.usage?.daily_limit) text('chatStatus', `${t('الحد المجاني اليومي:', 'Daily limit:')} ${d.usage.daily_limit}`);
        await refreshPublicConversationList();
      } catch (err) {
        if (!msgEl.value.trim()) {
          msgEl.value = q;
          msgEl.style.height = 'auto';
          msgEl.style.height = `${Math.min(msgEl.scrollHeight, 180)}px`;
          msgEl.dispatchEvent(new Event('input', { bubbles: true }));
        }
        const p = $('#pending .message-content');
        if (p) { p.textContent = err.message; p.parentElement?.classList.add('error'); p.parentElement?.removeAttribute('id'); }
        toast(err.message, 'error');
      } finally {
        $('#chatForm')?.setAttribute('aria-busy', 'false');
        if (sendButton) { sendButton.disabled = false; delete sendButton.dataset.sending; }
        if (voiceButton) voiceButton.disabled = false;
        msgEl.focus();
        $('#chatScrollArea')?.scrollTo({ top: $('#chatScrollArea').scrollHeight, behavior: 'smooth' });
      }
    });
    $('#message')?.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); $('#chatForm')?.requestSubmit(); } });
    $('#message')?.addEventListener('input', (e) => { e.target.style.height = 'auto'; e.target.style.height = `${Math.min(e.target.scrollHeight, 180)}px`; });
    text('chatStatus', user ? t('الحساب المجاني: 30 رسالة يومياً', 'Free account: 30/day') : t('الزائر: 8 رسائل يومياً', 'Guest: 8/day'));

    await refreshPublicConversationList();
    const params = new URLSearchParams(location.search);
    const current = params.get('session') || localStorage.getItem('yemen_ai_session');
    if (current && historyItems.some((x) => x.id === current)) { activeConversationId = current; await loadConv(current); }
    else { activeConversationId = newId(); localStorage.setItem('yemen_ai_session', activeConversationId); showEmpty(); renderHistory(); }
    if (params.get('doc')) await docViewer.loadDocument(params.get('doc'));
    const prefill = localStorage.getItem('yai_prefill');
    if (prefill && $('#message')) {
      localStorage.removeItem('yai_prefill');
      $('#message').value = prefill; $('#message').style.height = 'auto'; $('#message').style.height = `${Math.min($('#message').scrollHeight, 180)}px`; $('#message').focus();
    }
  }

  // ---------------------------------------------------------------------------
  // Portal 04 — Knowledge & Training
  // ---------------------------------------------------------------------------
  async function knowledge() {
    await me();
    let allDatasets = [], allJobs = [], allKnowledge = [], activeCat = 'all', activeDrawerDs = null;
    const selectedIds = new Set();
    const STAGES = [['مرفوع', 'Uploaded'], ['استخراج النص', 'Extract'], ['تقسيم', 'Chunk'], ['فهرسة', 'Index'], ['مكتمل', 'Completed']];

    const stageIdx = (ds) => {
      const latest = allJobs.find((j) => Number(j.dataset_id) === Number(ds.id));
      if (!ds.filename) return -1;
      if (latest?.status === 'completed') return 4;
      if (latest?.status === 'running' || latest?.status === 'in_progress') return 2;
      if (latest?.status === 'failed') return 1;
      return 0;
    };
    const pipelineHtml = (ds) => {
      const idx = stageIdx(ds);
      const failed = allJobs.some((j) => Number(j.dataset_id) === Number(ds.id) && j.status === 'failed') && idx === 1;
      return `<div class="pipeline-steps">${STAGES.map(([ar, en], i) => `<span class="pipeline-step ${failed && i === 1 ? 'is-error' : (i <= idx ? 'is-done' : (i === idx + 1 && idx >= 0 ? 'is-pending' : ''))}">${esc(t(ar, en))}</span>`).join('<span class="pipeline-arrow" aria-hidden="true">→</span>')}</div>`;
    };
    const updateBulk = () => {
      const n = selectedIds.size;
      const bar = $('#bulkActionBar'), cnt = $('#bulkCount');
      if (cnt) cnt.textContent = t(`تم تحديد ${n}`, `${n} selected`);
      if (bar) bar.hidden = n === 0;
    };
    const openDsDrawer = (ds) => {
      if (!ds) return;
      activeDrawerDs = ds;
      text('drawerDatasetTitle', ds.name || t('تفاصيل المجموعة', 'Dataset details'));
      text('drawerDatasetSubtitle', ds.filename || ds.description || `ID #${ds.id}`);
      const jobs = allJobs.filter((j) => Number(j.dataset_id) === Number(ds.id));
      const idx = stageIdx(ds);
      if ($('#drawerTimeline')) $('#drawerTimeline').innerHTML = STAGES.map(([ar, en], i) => `<div class="timeline-step ${i <= idx ? 'is-done' : ''}"><span>${i + 1}</span><b>${esc(t(ar, en))}</b></div>`).join('');
      if ($('#drawerMeta')) $('#drawerMeta').innerHTML = `<div><small>${esc(t('المعرف', 'ID'))}</small><strong>#${esc(ds.id)}</strong></div><div><small>${esc(t('الملف', 'File'))}</small><strong>${esc(ds.filename || '—')}</strong></div><div><small>${esc(t('الوصف', 'Description'))}</small><strong>${esc(ds.description || '—')}</strong></div><div><small>${esc(t('تاريخ الإنشاء', 'Created'))}</small><strong>${esc(formatDate(ds.created_at))}</strong></div>`;
      render('drawerJobs', jobs, (j) => `<div class="list-row"><div><b>${esc(j.status || '—')}</b><div class="muted">${esc(j.filename || '')} · ${esc(j.chunks ?? 0)} ${esc(t('مقطع', 'chunks'))}</div></div><small>${esc(formatDate(j.created_at))}</small></div>`);
      openDrawer($('#datasetDrawer'), $('#datasetDrawerBackdrop'));
    };
    const renderDatasets = () => {
      const q = ($('#datasetSearch')?.value || '').trim().toLowerCase();
      const filtered = allDatasets.filter((ds) => {
        if (q && !`${ds.name || ''} ${ds.description || ''} ${ds.filename || ''}`.toLowerCase().includes(q)) return false;
        const s = stageIdx(ds);
        if (activeCat === 'completed' || activeCat === 'indexed') return s === 4;
        if (activeCat === 'uploaded' || activeCat === 'pending') return s >= 0 && s < 4;
        if (activeCat === 'empty') return s === -1;
        return true;
      });
      render('datasetsTableBody', filtered, (x) => (
        `<tr data-ds-row="${esc(x.id)}"><td><input type="checkbox" data-select-ds="${esc(x.id)}" ${selectedIds.has(String(x.id)) ? 'checked' : ''} aria-label="${esc(t('تحديد', 'Select'))} ${esc(x.name)}"></td>`
        + `<td><button type="button" class="link-btn" data-open-ds="${esc(x.id)}"><strong>${esc(x.name)}</strong></button><div class="muted">${esc(x.description || x.filename || '')}</div></td>`
        + `<td>${esc(x.filename ? x.filename.split('.').pop()?.toUpperCase() : '—')}</td>`
        + `<td>${pipelineHtml(x)}</td><td><small>${esc(formatDate(x.created_at))}</small></td>`
        + `<td class="actions-cell"><button class="btn-secondary btn-sm" type="button" data-ingest="${esc(x.id)}">${esc(t('فهرسة', 'Ingest'))}</button> `
        + `<button class="btn-secondary btn-sm" type="button" data-train="${esc(x.id)}">${esc(t('تدريب', 'Train'))}</button> `
        + `<button class="btn-secondary btn-sm" type="button" data-del-ds="${esc(x.id)}">${esc(t('حذف', 'Delete'))}</button></td></tr>`
      ));
      if ($('#datasets') && !$('#datasetsTableBody')) {
        render('datasets', filtered, (x) => `<div class="list-row" data-ds-row="${esc(x.id)}"><div><b>${esc(x.name)}</b><div class="muted">${esc(x.description || x.filename || '')}</div>${pipelineHtml(x)}</div><div><button class="btn-secondary btn-sm" data-ingest="${esc(x.id)}">${esc(t('فهرسة', 'Ingest'))}</button> <button class="btn-secondary btn-sm" data-train="${esc(x.id)}">${esc(t('تدريب', 'Train'))}</button></div></div>`);
      }
      updateBulk();
    };
    const loadAll = async () => {
      const [dsR, jR, kR, tR, sR] = await Promise.allSettled([api('/api/datasets'), api('/api/ingestion/jobs'), api('/api/knowledge'), api('/api/training/status'), api('/api/training/auto-sync/status')]);
      allDatasets = dsR.status === 'fulfilled' && Array.isArray(dsR.value) ? dsR.value : [];
      allJobs = jR.status === 'fulfilled' && Array.isArray(jR.value) ? jR.value : [];
      allKnowledge = kR.status === 'fulfilled' && Array.isArray(kR.value) ? kR.value : [];
      text('kpiDatasets', String(allDatasets.length)); text('kpiJobs', String(allJobs.length)); text('kpiKnowledge', String(allKnowledge.length));
      text('jobsCountBadge', String(allJobs.length)); text('knowledgeCountBadge', String(allKnowledge.length));
      if (tR.status === 'fulfilled') { const ts = tR.value || {}; text('kpiTraining', String(ts.runs_count ?? ts.total_runs ?? (Array.isArray(ts.runs) ? ts.runs.length : 0))); text('trainingStatus', JSON.stringify(ts, null, 2)); }
      else { text('kpiTraining', '—'); text('trainingStatus', tR.reason?.message || '—'); }
      if (sR.status === 'fulfilled') { const running = Boolean(sR.value?.running || sR.value?.active || sR.value?.enabled); text('autoSyncStatus', running ? t('تعمل حالياً', 'Running') : t('متوقفة', 'Stopped')); text('autoSyncBadge', running ? t('نشط', 'Active') : t('متوقف', 'Idle')); }
      render('ingestionJobs', allJobs, (j) => `<div class="list-row"><div><b>${esc(j.filename || `Dataset #${j.dataset_id}`)}</b><div class="muted">${esc(j.status || '—')} · ${esc(j.chunks ?? 0)} ${esc(t('مقطع', 'chunks'))}</div></div><small>${esc(formatDate(j.created_at))}</small></div>`);
      const kHtml = (k) => `<div class="list-row"><div><b>${esc(k.title)}</b><div class="muted">${esc(k.source || '')}</div></div><small>${esc(formatDate(k.created_at))}</small></div>`;
      render('knowledgeRecords', allKnowledge, kHtml); render('knowledgeList', allKnowledge, kHtml);
      renderDatasets();
    };
    await loadAll();

    $('#refreshKnowledge')?.addEventListener('click', loadAll);
    $('#datasetSearch')?.addEventListener('input', renderDatasets);
    ['#sidebarSearch', '#topSearch'].forEach((s) => $(s)?.addEventListener('input', (e) => { if ($('#datasetSearch')) { $('#datasetSearch').value = e.target.value; renderDatasets(); } }));
    $$('[data-ds-filter], [data-dataset-filter]').forEach((tab) => tab.addEventListener('click', () => {
      activeCat = tab.dataset.dsFilter || tab.dataset.datasetFilter || 'all';
      $$('[data-ds-filter], [data-dataset-filter]').forEach((b) => b.classList.toggle('active', b === tab));
      renderDatasets();
    }));
    $('#selectAllDatasets')?.addEventListener('change', (e) => {
      selectedIds.clear();
      if (e.target.checked) allDatasets.forEach((d) => selectedIds.add(String(d.id)));
      renderDatasets();
    });
    const focusNewDs = () => { $('#newDatasetForm')?.scrollIntoView({ behavior: 'smooth', block: 'center' }); $('#datasetName')?.focus(); };
    $('#openNewDatasetBtn')?.addEventListener('click', focusNewDs);
    $('#heroNewDatasetBtn')?.addEventListener('click', focusNewDs);
    $('#uploadDatasetFile')?.addEventListener('change', (e) => text('dropzoneFileName', e.target.files?.[0]?.name || ''));

    const onTableClick = async (e) => {
      const openBtn = e.target.closest('[data-open-ds], [data-open-dataset]');
      if (openBtn) { openDsDrawer(allDatasets.find((x) => String(x.id) === String(openBtn.dataset.openDs || openBtn.dataset.openDataset))); return; }
      const delBtn = e.target.closest('[data-del-ds], [data-delete-dataset]');
      if (delBtn) {
        const id = delBtn.dataset.delDs || delBtn.dataset.deleteDataset;
        if (!await confirmAction(t('حذف مجموعة البيانات', 'Delete dataset'), t('هل تريد حذف هذه المجموعة نهائياً؟', 'Delete permanently?'), t('حذف', 'Delete'))) return;
        try { await api(`/api/datasets/${encodeURIComponent(id)}`, { method: 'DELETE' }); selectedIds.delete(String(id)); toast(t('تم الحذف', 'Deleted'), 'success'); await loadAll(); }
        catch (err) { toast(err.message, 'error'); }
        return;
      }
      if (e.target.closest('[data-select-ds], [data-ingest], [data-train]')) return;
      const row = e.target.closest('[data-ds-row]');
      if (row) openDsDrawer(allDatasets.find((x) => String(x.id) === String(row.dataset.dsRow)));
    };
    $('#datasetsTableBody')?.addEventListener('click', onTableClick);
    $('#datasetsTableBody')?.addEventListener('change', (e) => {
      const cb = e.target.closest('[data-select-ds]'); if (!cb) return;
      if (cb.checked) selectedIds.add(String(cb.dataset.selectDs)); else selectedIds.delete(String(cb.dataset.selectDs));
      updateBulk();
    });
    $('#datasetDrawerClose')?.addEventListener('click', () => closeDrawer($('#datasetDrawer'), $('#datasetDrawerBackdrop')));
    $('#datasetDrawerBackdrop')?.addEventListener('click', () => closeDrawer($('#datasetDrawer'), $('#datasetDrawerBackdrop')));
    $('#drawerIngestBtn')?.addEventListener('click', async () => { if (!activeDrawerDs) return; try { await api(`/api/datasets/${encodeURIComponent(activeDrawerDs.id)}/ingest`, { method: 'POST' }); toast(t('بدأت الفهرسة', 'Ingestion started'), 'success'); await loadAll(); } catch (err) { toast(err.message, 'error'); } });
    $('#drawerTrainBtn')?.addEventListener('click', async () => { if (!activeDrawerDs) return; try { const d = await api('/api/training/run', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ dataset_id: Number(activeDrawerDs.id) }) }); toast(d.message || t('بدأ التدريب', 'Training started'), 'success'); } catch (err) { toast(err.message, 'error'); } });
    $('#drawerDeleteBtn')?.addEventListener('click', async () => {
      if (!activeDrawerDs) return;
      if (!await confirmAction(t('حذف مجموعة البيانات', 'Delete dataset'), t('حذف هذه المجموعة نهائياً؟', 'Delete permanently?'), t('حذف', 'Delete'))) return;
      try { await api(`/api/datasets/${encodeURIComponent(activeDrawerDs.id)}`, { method: 'DELETE' }); closeDrawer($('#datasetDrawer'), $('#datasetDrawerBackdrop')); toast(t('تم الحذف', 'Deleted'), 'success'); await loadAll(); } catch (err) { toast(err.message, 'error'); }
    });

    $('#bulkClearBtn')?.addEventListener('click', () => { selectedIds.clear(); renderDatasets(); });
    $('#bulkIngestBtn')?.addEventListener('click', async () => {
      const ids = [...selectedIds]; let ok = 0;
      for (const id of ids) { try { await api(`/api/datasets/${encodeURIComponent(id)}/ingest`, { method: 'POST' }); ok += 1; } catch (err) { toast(`#${id}: ${err.message}`, 'warn'); } }
      toast(t(`تمت فهرسة ${ok} من ${ids.length}`, `Ingested ${ok}/${ids.length}`), 'success'); await loadAll();
    });
    $('#bulkExportBtn')?.addEventListener('click', () => {
      const items = allDatasets.filter((x) => selectedIds.has(String(x.id))); if (!items.length) return;
      const url = URL.createObjectURL(new Blob([JSON.stringify(items, null, 2)], { type: 'application/json' }));
      const a = document.createElement('a'); a.href = url; a.download = 'yemen-ai-datasets.json'; document.body.append(a); a.click(); a.remove(); URL.revokeObjectURL(url);
      toast(t('تم تصدير البيانات المحددة', 'Exported selected datasets'), 'success');
    });
    $('#bulkDeleteBtn')?.addEventListener('click', async () => {
      const ids = [...selectedIds]; if (!ids.length) return;
      if (!await confirmAction(t('حذف المجموعات المحددة', 'Delete selected'), t(`حذف ${ids.length} مجموعة بيانات؟`, `Delete ${ids.length} datasets?`), t('حذف الكل', 'Delete all'))) return;
      for (const id of ids) { try { await api(`/api/datasets/${encodeURIComponent(id)}`, { method: 'DELETE' }); selectedIds.delete(id); } catch (err) { toast(`#${id}: ${err.message}`, 'error'); } }
      toast(t('تم حذف المجموعات المحددة', 'Deleted selected'), 'success'); await loadAll();
    });

    $('#newDatasetForm')?.addEventListener('submit', async (e) => {
      e.preventDefault(); const n = ($('#datasetName')?.value || '').trim(), d = ($('#datasetDescription')?.value || '').trim();
      try { await api(`/api/datasets?name=${encodeURIComponent(n)}&description=${encodeURIComponent(d)}`, { method: 'POST' }); toast(t('تم إنشاء مجموعة البيانات', 'Dataset created'), 'success'); e.target.reset(); await loadAll(); } catch (err) { toast(err.message, 'error'); }
    });
    $('#datasetUploadForm')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      try { await api('/api/datasets/upload', { method: 'POST', body: new FormData(e.target) }); toast(t('تم رفع الملف بنجاح', 'File uploaded'), 'success'); e.target.reset(); text('dropzoneFileName', ''); await loadAll(); } catch (err) { toast(err.message, 'error'); }
    });
    $('#runAutoSyncBtn')?.addEventListener('click', async () => { try { await api('/api/training/auto-sync/run', { method: 'POST' }); toast(t('تم تشغيل فحص المزامنة', 'Sync scan triggered'), 'success'); await loadAll(); } catch (err) { toast(err.message, 'error'); } });
    $('#startAutoSyncBtn')?.addEventListener('click', async () => { try { await api('/api/training/auto-sync/start', { method: 'POST' }); toast(t('تم تشغيل المزامنة التلقائية', 'Auto-sync started'), 'success'); await loadAll(); } catch (err) { toast(err.message, 'error'); } });
    $('#stopAutoSyncBtn')?.addEventListener('click', async () => { try { await api('/api/training/auto-sync/stop', { method: 'POST' }); toast(t('تم إيقاف المزامنة التلقائية', 'Auto-sync stopped'), 'warn'); await loadAll(); } catch (err) { toast(err.message, 'error'); } });
  }

  // ---------------------------------------------------------------------------
  // Portal 05 — Administration + RBAC Drawer
  // ---------------------------------------------------------------------------
  const ROLE_CAPS = {
    user: ['chat', 'documents', 'courses_read'],
    trainer: ['chat', 'documents', 'courses_read', 'datasets', 'knowledge', 'training', 'courses_write'],
    developer: ['chat', 'documents', 'courses_read', 'datasets', 'knowledge', 'training', 'courses_write', 'operations', 'api_keys', 'system_events'],
    admin: ['chat', 'documents', 'courses_read', 'datasets', 'knowledge', 'training', 'courses_write', 'operations', 'api_keys', 'system_events', 'users_manage', 'settings_manage', 'model_config'],
  };
  const CAP_LABELS = [
    ['chat', 'المحادثة الذكية', 'AI Chat'], ['documents', 'تحليل المستندات', 'Documents'], ['courses_read', 'عرض المقررات', 'View Courses'],
    ['datasets', 'مجموعات البيانات', 'Datasets'], ['knowledge', 'قاعدة المعرفة', 'Knowledge'], ['training', 'التدريب', 'Training'],
    ['courses_write', 'نشر المقررات', 'Publish Courses'], ['operations', 'وحدة التشغيل', 'Operations'], ['api_keys', 'مفاتيح API', 'API Keys'],
    ['system_events', 'أحداث النظام', 'System Events'], ['users_manage', 'إدارة المستخدمين', 'Users'], ['settings_manage', 'إعدادات المنصة', 'Settings'], ['model_config', 'إعدادات النماذج', 'Model Config'],
  ];

  async function administration() {
    await me();
    let allUsers = [], allActivities = [], activeRbacUser = null;

    const renderUsers = () => {
      const q = ($('#userSearch')?.value || '').trim().toLowerCase(), rf = $('#userRoleFilter')?.value || 'all';
      const filtered = allUsers.filter((u) => (!q || String(u.username || '').toLowerCase().includes(q)) && (rf === 'all' || u.role === rf));
      render('users', filtered, (x) => (
        `<tr><td><strong>${esc(x.username)}</strong></td><td><span class="role-badge role-${esc(x.role)}">${esc(x.role)}</span></td>`
        + `<td class="actions-cell"><select aria-label="${esc(t('تغيير دور المستخدم', 'Change role for user'))} ${esc(x.username)}" data-role-select="${esc(x.id)}"><option value="user" ${x.role === 'user' ? 'selected' : ''}>${esc(t('مستخدم', 'User'))}</option><option value="trainer" ${x.role === 'trainer' ? 'selected' : ''}>${esc(t('مدرب', 'Trainer'))}</option><option value="developer" ${x.role === 'developer' ? 'selected' : ''}>${esc(t('مطور', 'Developer'))}</option><option value="admin" ${x.role === 'admin' ? 'selected' : ''}>${esc(t('مدير', 'Admin'))}</option></select> `
        + `<button class="btn-secondary btn-sm" type="button" data-save-role="${esc(x.id)}">${esc(t('حفظ', 'Save'))}</button> `
        + `<button class="btn-secondary btn-sm" type="button" data-open-rbac="${esc(x.id)}">${esc(t('الصلاحيات', 'Permissions'))}</button> `
        + `<button class="btn-secondary btn-sm" type="button" data-delete-user="${esc(x.id)}">${esc(t('حذف', 'Delete'))}</button></td></tr>`
      ));
      text('userCount', String(allUsers.length)); text('adminUsersCount', String(allUsers.length));
    };
    const loadUsers = async () => {
      try { allUsers = await api('/api/users'); renderUsers(); text('usersError', ''); } catch (err) { text('usersError', err.message); render('users', []); }
    };
    const renderRbacMatrix = (role) => {
      const caps = new Set(ROLE_CAPS[role] || ROLE_CAPS.user);
      const body = $('#rbacMatrixBody'); if (!body) return;
      body.innerHTML = CAP_LABELS.map(([k, ar, en]) => (
        `<tr><td>${esc(t(ar, en))}</td><td><input type="checkbox" ${caps.has(k) ? 'checked' : ''} disabled></td><td>${caps.has(k) ? esc(t('مسموح', 'Allowed')) : esc(t('مقيد', 'Restricted'))}</td></tr>`
      )).join('');
    };
    const openRbacDrawer = (u) => {
      activeRbacUser = u;
      text('rbacUsername', u.username); text('rbacUserSubtitle', `${t('الدور الحالي:', 'Current role:')} ${u.role}`); text('rbacUserMeta', `${t('المعرف:', 'ID:')} #${u.id}`);
      if ($('#rbacRoleSelect')) $('#rbacRoleSelect').value = u.role;
      renderRbacMatrix(u.role);
      const logs = allActivities.filter((a) => String(a.details || '').includes(u.username) || a.action === 'user_role_updated').slice(0, 6);
      render('rbacDiffLog', logs, (l) => `<div class="list-row"><div><b>${esc(l.action)}</b><div class="muted">${esc(l.details || '')}</div></div><small>${esc(formatDate(l.created_at))}</small></div>`);
      openDrawer($('#rbacDrawer'), $('#rbacBackdrop'));
    };
    const loadAdminData = async () => {
      try { const d = await api('/api/dashboard'); text('adminDatasetCount', String(d.stats?.datasets ?? '—')); text('adminActivityCount', String((d.recent || []).length)); text('adminHealth', t('متصل', 'Healthy')); } catch { text('adminHealth', t('تعذر التحميل', 'Unavailable')); }
      try { render('adminDatasets', await api('/api/datasets'), (x) => `<div class="list-row"><div><b>${esc(x.name)}</b><div class="muted">${esc(x.filename || x.description || t('بدون ملف', 'No file'))}</div></div><div><button class="btn-secondary btn-sm" data-ingest="${esc(x.id)}">${esc(t('فهرسة', 'Ingest'))}</button> <button class="btn-secondary btn-sm" data-train="${esc(x.id)}">${esc(t('تدريب RAG', 'Train RAG'))}</button></div></div>`); } catch { render('adminDatasets', []); }
      try { render('adminKnowledge', await api('/api/knowledge'), (x) => `<div class="list-row"><div><b>${esc(x.title)}</b><div class="muted">${esc(x.source || '')}</div></div><button class="btn-secondary btn-sm" data-delete-knowledge="${esc(x.id)}">${esc(t('حذف', 'Delete'))}</button></div>`); } catch { render('adminKnowledge', []); }
      try { allActivities = await api('/api/activities'); render('adminActivities', allActivities, (x) => `<div class="list-row"><div><b>${esc(x.action)}</b><div class="muted">${esc(x.portal || '')} · ${esc(x.details || '')}</div></div><small>${esc(x.created_at || '')}</small></div>`); } catch { allActivities = []; render('adminActivities', []); }
      try { render('adminEvents', await api('/api/system/events'), (x) => `<div class="list-row"><div><b>${esc(x.event)}</b><div class="muted">${esc(x.level || '')} · ${esc(x.details || '')}</div></div><small>${esc(x.created_at || '')}</small></div>`); } catch { render('adminEvents', []); }
      try {
        const items = (await api('/api/settings')).items || [];
        const el = $('#adminSettings'); if (el) el.innerHTML = items.length ? items.map((x) => `<div class="list-row"><label>${esc(x.key)}<input data-setting-key="${esc(x.key)}" value="${esc(typeof x.value === 'string' ? x.value : JSON.stringify(x.value))}"></label><button class="btn-secondary btn-sm" data-save-setting="${esc(x.key)}">${esc(t('حفظ', 'Save'))}</button></div>`).join('') : `<p class="muted">${esc(t('لا توجد إعدادات مخصصة محفوظة حتى الآن.', 'No custom settings saved yet.'))}</p>`;
      } catch (err) { text('settingsError', err.message); }
      try {
        const d = await api('/api/models/config'), c = d.config || {};
        if ($('#adminProvider')) $('#adminProvider').value = c.provider || 'echo';
        if ($('#adminModel')) $('#adminModel').value = c.model || '';
        if ($('#adminBaseUrl')) $('#adminBaseUrl').value = c.base_url || '';
        text('adminModelRuntime', d.runtime?.status || d.runtime?.provider || t('تم جلب حالة المحرك', 'Loaded'));
      } catch (err) { text('adminModelRuntime', err.message); }
      try { text('adminTrainingStatus', JSON.stringify(await api('/api/training/status'), null, 2)); } catch (err) { text('adminTrainingStatus', err.message); }
      try { render('adminCourses', (await api('/api/study/courses')).courses || [], (x) => `<div class="list-row"><div><b>${esc(x.title)}</b><div class="muted">${esc(x.subject || '')} · ${esc(x.uploader || '')}</div></div><span class="status status-ok">${esc(t('منشور', 'Published'))}</span></div>`); } catch { render('adminCourses', []); }
    };

    await loadUsers(); await loadAdminData();
    const toggleNewUser = (show) => {
      const f = $('#newUserForm'); if (!f) return;
      const open = typeof show === 'boolean' ? show : f.hidden;
      f.hidden = !open; $('#toggleNewUserBtn')?.setAttribute('aria-expanded', String(open));
      if (open) { f.scrollIntoView({ behavior: 'smooth', block: 'center' }); $('#newUsername')?.focus(); }
    };
    $('#toggleNewUserBtn')?.addEventListener('click', () => toggleNewUser());
    $('#heroAddUserBtn')?.addEventListener('click', () => toggleNewUser(true));
    $('#cancelNewUserBtn')?.addEventListener('click', () => toggleNewUser(false));
    $('#userSearch')?.addEventListener('input', renderUsers);
    $('#userRoleFilter')?.addEventListener('change', renderUsers);
    $('#rbacRoleSelect')?.addEventListener('change', (e) => renderRbacMatrix(e.target.value));
    $('#rbacDrawerClose')?.addEventListener('click', () => closeDrawer($('#rbacDrawer'), $('#rbacBackdrop')));
    $('#rbacCancelBtn')?.addEventListener('click', () => closeDrawer($('#rbacDrawer'), $('#rbacBackdrop')));
    $('#rbacBackdrop')?.addEventListener('click', () => closeDrawer($('#rbacDrawer'), $('#rbacBackdrop')));
    $('#rbacSaveBtn')?.addEventListener('click', async () => {
      if (!activeRbacUser) return;
      const newRole = $('#rbacRoleSelect')?.value || activeRbacUser.role;
      if (newRole === activeRbacUser.role) { toast(t('لم يتغير الدور', 'Role unchanged'), 'info'); return; }
      if (!await confirmAction(t('تحديث دور المستخدم', 'Update role'), t(`تغيير دور ${activeRbacUser.username} إلى ${newRole}؟`, `Change ${activeRbacUser.username}'s role to ${newRole}?`), t('تأكيد', 'Confirm'))) return;
      try { await api(`/api/users/${encodeURIComponent(activeRbacUser.id)}/role`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ role: newRole }) }); closeDrawer($('#rbacDrawer'), $('#rbacBackdrop')); toast(t('تم تحديث الدور', 'Role updated'), 'success'); await loadUsers(); await loadAdminData(); }
      catch (err) { toast(err.message, 'error'); }
    });

    $('#newUserForm')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      try { await api('/api/users', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username: $('#newUsername').value.trim(), password: $('#newPassword').value, role: $('#newRole').value }) }); toast(t('تم إنشاء الحساب', 'Account created'), 'success'); e.target.reset(); toggleNewUser(false); await loadUsers(); } catch (err) { toast(err.message, 'error'); }
    });
    $('#users')?.addEventListener('click', async (e) => {
      const rbac = e.target.closest('[data-open-rbac]'); if (rbac) { const u = allUsers.find((x) => String(x.id) === String(rbac.dataset.openRbac)); if (u) openRbacDrawer(u); return; }
      const save = e.target.closest('[data-save-role]');
      if (save) { const id = save.dataset.saveRole, role = $(`[data-role-select="${id}"]`)?.value; try { await api(`/api/users/${encodeURIComponent(id)}/role`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ role }) }); toast(t('تم تحديث الدور', 'Role updated'), 'success'); await loadUsers(); } catch (err) { toast(err.message, 'error'); } return; }
      const del = e.target.closest('[data-delete-user]');
      if (del && await confirmAction(t('حذف الحساب', 'Delete account'), t('حذف هذا الحساب نهائياً؟', 'Permanently delete this user?'), t('حذف', 'Delete'))) {
        try { await api(`/api/users/${encodeURIComponent(del.dataset.deleteUser)}`, { method: 'DELETE' }); toast(t('تم حذف الحساب', 'Deleted'), 'success'); await loadUsers(); } catch (err) { toast(err.message, 'error'); }
      }
    });
    $('#newSettingForm')?.addEventListener('submit', async (e) => {
      e.preventDefault(); const key = $('#newSettingKey').value.trim(), raw = $('#newSettingValue').value; let value; try { value = JSON.parse(raw); } catch { value = raw; }
      try { await api(`/api/settings/${encodeURIComponent(key)}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ value }) }); toast(t('تم حفظ الإعداد', 'Setting saved'), 'success'); e.target.reset(); await loadAdminData(); } catch (err) { toast(err.message, 'error'); }
    });
    $('#adminSettings')?.addEventListener('click', async (e) => {
      const b = e.target.closest('[data-save-setting]'); if (!b) return; const k = b.dataset.saveSetting; let v = $(`[data-setting-key="${k}"]`)?.value; try { v = JSON.parse(v); } catch {}
      try { await api(`/api/settings/${encodeURIComponent(k)}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ value: v }) }); toast(t('تم تحديث الإعداد', 'Updated'), 'success'); } catch (err) { toast(err.message, 'error'); }
    });
    $('#newKnowledgeForm')?.addEventListener('submit', async (e) => {
      e.preventDefault(); try { await api('/api/knowledge', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ title: $('#knowledgeTitle').value, content: $('#knowledgeContent').value, source: $('#knowledgeSource').value || 'admin_manual' }) }); toast(t('تمت إضافة المعرفة وفهرستها', 'Knowledge added'), 'success'); e.target.reset(); await loadAdminData(); } catch (err) { toast(err.message, 'error'); }
    });
    $('#newCourseForm')?.addEventListener('submit', async (e) => {
      e.preventDefault(); try { await api('/api/study/courses', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ subject: $('#courseSubject').value.trim(), title: $('#courseTitle').value.trim(), content: $('#courseContent').value.trim() }) }); toast(t('تم نشر المادة', 'Course published'), 'success'); e.target.reset(); await loadAdminData(); } catch (err) { toast(err.message, 'error'); }
    });
    $('#adminKnowledge')?.addEventListener('click', async (e) => {
      const b = e.target.closest('[data-delete-knowledge]');
      if (b && await confirmAction(t('حذف المعرفة', 'Delete knowledge'), t('حذف عنصر المعرفة وإزالة مقاطعه من الفهرس؟', 'Delete item and chunks?'), t('حذف', 'Delete'))) {
        try { await api(`/api/knowledge/${encodeURIComponent(b.dataset.deleteKnowledge)}`, { method: 'DELETE' }); toast(t('تم الحذف', 'Deleted'), 'success'); await loadAdminData(); } catch (err) { toast(err.message, 'error'); }
      }
    });
    $('#adminModelForm')?.addEventListener('submit', async (e) => {
      e.preventDefault(); try { const d = await api('/api/models/config', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ provider: $('#adminProvider').value, model: $('#adminModel').value.trim(), base_url: $('#adminBaseUrl').value.trim() }) }); text('adminModelRuntime', d.runtime?.status || d.message || t('تم التطبيق', 'Applied')); toast(t('تم تطبيق إعداد المزود', 'Provider updated'), 'success'); } catch (err) { toast(err.message, 'error'); }
    });
    $('#testModelBtn')?.addEventListener('click', async () => {
      const btn = $('#testModelBtn'); if (btn) btn.disabled = true;
      try {
        const body = $('#adminProvider') ? JSON.stringify({ provider: $('#adminProvider').value, model: ($('#adminModel')?.value || '').trim(), base_url: ($('#adminBaseUrl')?.value || '').trim() }) : undefined;
        const d = await api('/api/models/test', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body });
        const msg = d.ok ? `${t('متصل بنجاح', 'Connected')} · ${d.provider || ''} · ${d.latency_ms ?? 0}ms` : `${t('فشل الاختبار:', 'Failed:')} ${d.error || ''}`;
        text('adminModelRuntime', msg); toast(msg, d.ok ? 'success' : 'error');
      } catch (err) { text('adminModelRuntime', err.message); toast(err.message, 'error'); } finally { if (btn) btn.disabled = false; }
    });
    $('#refreshAdmin')?.addEventListener('click', async () => { await Promise.all([loadUsers(), loadAdminData()]); toast(t('تم التحديث', 'Refreshed'), 'info'); });
  }

  // ---------------------------------------------------------------------------
  // Portal 06 — Developer & Operations Console
  // ---------------------------------------------------------------------------
  function renderGraphSvg(data) {
    const svg = $('#graphSvg'); if (!svg) return;
    const rawN = Array.isArray(data?.nodes) ? data.nodes : [], rawE = Array.isArray(data?.edges) ? data.edges : [];
    const sample = rawN.length === 0;
    const cleanLabel = (v, fb) => { const s = String(v ?? fb).replace(/[_]+/g, ' ').trim(); return s.length > 16 ? s.slice(0, 15) + '…' : s; };
    const nodes = sample ? [{ id: 'core', label: 'Yemen AI' }, { id: 'docs', label: t('المستندات', 'Documents') }, { id: 'rag', label: 'RAG' }, { id: 'courses', label: t('المقررات', 'Courses') }, { id: 'kb', label: t('المعرفة', 'Knowledge') }]
      : rawN.slice(0, 7).map((n, i) => ({ id: String(n.id ?? n.node_id ?? n.name ?? i), label: cleanLabel(n.label ?? n.name ?? n.id, `N${i + 1}`) }));
    const ids = new Set(nodes.map((n) => n.id));
    const edges = sample ? [['core', 'docs'], ['core', 'rag'], ['core', 'courses'], ['core', 'kb'], ['docs', 'rag'], ['courses', 'kb']].map(([source, target]) => ({ source, target }))
      : rawE.map((e) => ({ source: String(e.source ?? e.from ?? ''), target: String(e.target ?? e.to ?? '') })).filter((e) => ids.has(e.source) && ids.has(e.target));
    const w = 520, h = 250, cx = w / 2, cy = h / 2, rx = 155, ry = 76, pos = new Map();
    nodes.forEach((n, i) => {
      if (i === 0 && nodes.length > 2) { pos.set(n.id, { x: cx, y: cy }); return; }
      const ringCount = Math.max(1, nodes.length - (nodes.length > 2 ? 1 : 0));
      const ang = ((i - (nodes.length > 2 ? 1 : 0)) / ringCount) * Math.PI * 2 - Math.PI / 2;
      pos.set(n.id, { x: cx + Math.cos(ang) * rx, y: cy + Math.sin(ang) * ry });
    });
    const drawnEdges = edges.length ? edges : nodes.slice(1).map((n) => ({ source: nodes[0].id, target: n.id }));
    svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
    svg.innerHTML = drawnEdges.map((e) => { const a = pos.get(e.source), b = pos.get(e.target); return a && b ? `<line x1="${a.x.toFixed(1)}" y1="${a.y.toFixed(1)}" x2="${b.x.toFixed(1)}" y2="${b.y.toFixed(1)}" stroke="var(--border-strong,#CBD5E1)" stroke-width="1.5"/>` : ''; }).join('')
      + nodes.map((n, i) => { const p = pos.get(n.id), col = i === 0 ? 'var(--accent-primary,#1E3A8A)' : 'var(--accent-amber,#E5850A)'; const labelY = i === 0 ? p.y + 34 : (p.y < cy ? p.y - 18 : p.y + 26); return `<g class="graph-node" data-node-idx="${i}" tabindex="0" style="cursor:pointer"><circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${i === 0 ? 18 : 11}" fill="${col}" fill-opacity="0.14" stroke="${col}" stroke-width="2"/><circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${i === 0 ? 5 : 3.5}" fill="${col}"/><text x="${p.x.toFixed(1)}" y="${labelY.toFixed(1)}" text-anchor="middle" font-size="11" font-weight="${i === 0 ? 600 : 500}" fill="var(--text-primary,#0F2958)">${esc(n.label)}</text><title>${esc(n.label)}</title></g>`; }).join('')
      + (sample ? `<text x="${w / 2}" y="20" text-anchor="middle" font-size="11" fill="var(--accent-amber,#E5850A)">${esc(t('بيانات عيّنة توضيحية', 'Illustrative sample data'))}</text>` : '');
    svg.onclick = (e) => {
      const g = e.target.closest('[data-node-idx]');
      if (g) { const n = nodes[Number(g.dataset.nodeIdx)]; if (n) text('graphNodeCaption', `${n.label} (${n.id})${sample ? ` · ${t('بيانات عيّنة توضيحية', 'Sample')}` : ''}`); }
    };
  }

  async function operations() {
    await me();
    let allEvents = [], activeLevel = 'all';
    try {
      const h = await api('/api/health'), ok = h.status === 'ok' || h.status === 'healthy';
      text('apiHealth', h.status || '—'); text('version', h.version || '—');
      const b = $('#apiStatusBadge'); if (b) { b.textContent = ok ? t('متصل', 'Online') : (h.status || '—'); b.classList.toggle('status-ok', ok); b.classList.toggle('status-error', !ok); }
    } catch { text('apiHealth', t('غير متاح', 'Unavailable')); const b = $('#apiStatusBadge'); if (b) { b.textContent = t('غير متصل', 'Offline'); b.classList.add('status-error'); } }
    try {
      const rt = await api('/api/admin/runtime');
      text('runtimeEnv', rt.cpu_percent != null || rt.memory_mb != null ? [rt.cpu_percent != null ? `${rt.cpu_percent}% CPU` : '', rt.memory_mb != null ? `${rt.memory_mb} MB` : ''].filter(Boolean).join(' · ') : `${rt.environment || '—'} · Py ${rt.python_version || '—'}`);
      text('runtimeBuild', `${rt.build_id || '—'}${rt.process_id ? ` · PID ${rt.process_id}` : ''}`);
      if (rt.version) text('version', rt.version);
    } catch { text('runtimeEnv', t('غير متاح', 'Unavailable')); }
    try {
      const c = (await api('/api/models/config')).config || {};
      text('cfgProvider', c.provider || '—'); text('cfgModel', c.model || '—'); text('cfgEndpoint', c.base_url || `${location.origin}/api`);
      text('modelConfig', JSON.stringify({ provider: c.provider || '—', model: c.model || '—', base_url: c.base_url || '—' }, null, 2));
    } catch { text('modelConfig', t('غير متاح', 'Unavailable')); }
    $('#copyEndpointBtn')?.addEventListener('click', () => copyText($('#cfgEndpoint')?.textContent || `${location.origin}/api`, t('تم نسخ عنوان Endpoint', 'Endpoint copied')));
    $('#testDevModelBtn')?.addEventListener('click', async () => {
      const btn = $('#testDevModelBtn'); if (btn) btn.disabled = true;
      try { const d = await api('/api/models/test', { method: 'POST' }); const m = d.ok ? `${t('نجح الاختبار', 'OK')} · ${d.provider || ''} · ${d.latency_ms ?? 0}ms` : `${t('فشل:', 'Failed:')} ${d.error || ''}`; text('devModelTestResult', m); toast(m, d.ok ? 'success' : 'error'); }
      catch (err) { text('devModelTestResult', err.message); toast(err.message, 'error'); } finally { if (btn) btn.disabled = false; }
    });
    const loadGraph = async () => {
      try {
        const g = await api('/api/graph/overview');
        const nc = g?.stats?.nodes ?? (Array.isArray(g?.nodes) ? g.nodes.length : 0), ec = g?.stats?.edges ?? (Array.isArray(g?.edges) ? g.edges.length : 0);
        text('graphStats', nc || ec ? `${t('العقد:', 'Nodes:')} ${nc} · ${t('الروابط:', 'Edges:')} ${ec}` : t('لا توجد عقد مفهرسة (بيانات عيّنة توضيحية).', 'No indexed nodes (sample graph).'));
        renderGraphSvg(g);
      } catch { text('graphStats', t('غير متاح', 'Unavailable')); renderGraphSvg({}); }
    };
    await loadGraph();
    $('#refreshGraphBtn')?.addEventListener('click', loadGraph);

    const getEvents = () => {
      const q = ($('#logSearch')?.value || '').trim().toLowerCase();
      return allEvents.filter((ev) => {
        const lvl = String(ev.level || 'info').toLowerCase();
        if (activeLevel === 'warn' && !lvl.includes('warn')) return false;
        if (activeLevel === 'error' && !lvl.includes('err')) return false;
        return !q || `${ev.event || ''} ${ev.action || ''} ${ev.level || ''} ${ev.details || ''}`.toLowerCase().includes(q);
      });
    };
    const renderEvents = () => render('systemEvents', getEvents(), (x) => {
      const lvl = String(x.level || 'info').toUpperCase();
      const cls = lvl.includes('ERR') ? 'log-error' : (lvl.includes('WARN') ? 'log-warn' : 'log-info');
      return `<div class="list-row log-line ${cls}" style="font-family:var(--font-mono,ui-monospace,monospace);direction:ltr;text-align:left"><span><strong class="log-level">[${esc(lvl)}]</strong> ${esc(x.created_at ? `${x.created_at} ` : '')}${esc(x.event || x.action || JSON.stringify(x))}${x.details ? ` — ${esc(x.details)}` : ''}</span></div>`;
    }, t('لا توجد أحداث مطابقة.', 'No matching events.'));
    try { const evRes = await api('/api/system/events'); allEvents = Array.isArray(evRes) ? evRes : []; } catch { allEvents = []; }
    renderEvents();
    $$('[data-log-level]').forEach((p) => p.addEventListener('click', () => {
      activeLevel = (p.dataset.logLevel || 'all').toLowerCase();
      if (activeLevel === 'warning') activeLevel = 'warn';
      $$('[data-log-level]').forEach((b) => b.classList.toggle('active', b === p));
      renderEvents();
    }));
    $('#logSearch')?.addEventListener('input', renderEvents);
    $('#copyLogsJsonBtn')?.addEventListener('click', () => copyText(JSON.stringify(getEvents(), null, 2), t('تم نسخ السجلات بصيغة JSON', 'Logs copied')));

    const loadDevKeys = async () => {
      try {
        const d = await api('/api/v1/developer/keys'), items = Array.isArray(d) ? d : (d.keys || d.items || []);
        render('devKeysList', items, (k) => {
          const kid = k.id ?? k.key_id ?? k.name, st = k.active === false ? t('معطل', 'Revoked') : t('نشط', 'Active');
          return `<div class="list-row"><div><b>${esc(k.name || 'API Key')}</b><div class="muted">${esc(k.prefix || k.key_prefix || `ID #${kid}`)} · ${esc(k.created_at || '')}</div></div><div style="display:flex;gap:8px;align-items:center"><span class="status ${k.active === false ? 'status-error' : 'status-ok'}">${esc(st)}</span><button class="btn-secondary btn-sm" type="button" data-delete-dev-key="${esc(kid)}">${esc(t('حذف', 'Delete'))}</button></div></div>`;
        });
      } catch { render('devKeysList', []); }
    };
    await loadDevKeys();
    $('#devKeyForm')?.addEventListener('submit', async (e) => {
      e.preventDefault(); const name = ($('#devKeyName')?.value || '').trim(); if (!name) return;
      const btn = e.target.querySelector('button[type=submit]'); if (btn) btn.disabled = true;
      try {
        const d = await api('/api/v1/developer/keys', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name }) });
        const raw = d.key || d.api_key || d.token || d.secret, box = $('#devKeyCreated');
        if (box && raw) {
          box.hidden = false;
          box.innerHTML = `<div><strong>${esc(t('تم إنشاء المفتاح (احفظه الآن):', 'Key created (save it now):'))}</strong><div class="dev-key-code">${esc(raw)}</div></div><button class="btn-secondary" type="button" id="copyDevKeyBtn">${esc(t('نسخ', 'Copy'))}</button>`;
          $('#copyDevKeyBtn')?.addEventListener('click', () => copyText(raw, t('تم نسخ المفتاح', 'Key copied')));
        }
        toast(d.message || t('تم إنشاء مفتاح API', 'Key created'), 'success'); e.target.reset(); await loadDevKeys();
      } catch (err) { toast(err.message, 'error'); } finally { if (btn) btn.disabled = false; }
    });
    $('#devKeysList')?.addEventListener('click', async (e) => {
      const del = e.target.closest('[data-delete-dev-key]'); if (!del) return;
      if (!await confirmAction(t('حذف مفتاح API', 'Revoke API key'), t('حذف مفتاح API هذا نهائياً؟', 'Revoke permanently?'), t('حذف', 'Revoke'))) return;
      try { await api(`/api/v1/developer/keys/${encodeURIComponent(del.dataset.deleteDevKey)}`, { method: 'DELETE' }); toast(t('تم حذف المفتاح', 'Revoked'), 'success'); await loadDevKeys(); } catch (err) { toast(err.message, 'error'); }
    });
    $('#rebuildIndex')?.addEventListener('click', async () => {
      if (!await confirmAction(t('إعادة بناء فهرس المعرفة', 'Rebuild index'), t('تأكيد إعادة بناء فهرس المعرفة؟ قد تستغرق العملية بعض الوقت.', 'Rebuild the knowledge index?'), t('إعادة البناء', 'Rebuild'))) return;
      const b = $('#rebuildIndex'); if (b) b.disabled = true;
      try { const d = await api('/api/intelligence/rebuild-index', { method: 'POST' }); toast(d.message || t('تم إرسال طلب إعادة البناء', 'Rebuild started'), 'success'); } catch (err) { toast(err.message, 'error'); } finally { if (b) b.disabled = false; }
    });
  }

  // Global Dataset Ingest / Train delegation
  document.addEventListener('click', async (e) => {
    const ingest = e.target.closest('[data-ingest]'), train = e.target.closest('[data-train]');
    if (ingest) { ingest.disabled = true; try { await api(`/api/datasets/${encodeURIComponent(ingest.dataset.ingest)}/ingest`, { method: 'POST' }); toast(t('بدأت الفهرسة', 'Ingestion started'), 'success'); } catch (err) { toast(err.message, 'error'); } finally { ingest.disabled = false; } }
    if (train) { train.disabled = true; try { const d = await api('/api/training/run', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ dataset_id: Number(train.dataset.train) }) }); toast(d.message || t('بدأ التدريب', 'Training started'), 'success'); } catch (err) { toast(err.message, 'error'); } finally { train.disabled = false; } }
  });

  // Boot
  initCmdk();
  initNotifications();
  initExportChat();
  initAuth();
  const page = document.body.dataset.page;
  if (page === 'student') student();
  if (page === 'assistant') initAssistant();
  if (page === 'knowledge') knowledge();
  if (page === 'administration') administration();
  if (page === 'operations') operations();
})();