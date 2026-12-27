(() => {
  'use strict';
  const markUnavailableStarter = () => {
    const button = document.querySelector('[data-starter-idx="1"]');
    if (!button) return;
    button.disabled = true;
    button.setAttribute('aria-disabled', 'true');
    const isArabic = (document.documentElement.lang || '').toLowerCase().startsWith('ar') ||
      document.documentElement.dir === 'rtl';
    button.title = isArabic
      ? 'تحليل PDF التجريبي غير متاح؛ استخدم إرفاق ملف حقيقي.'
      : 'Demo PDF is unavailable; attach a real file instead.';
    const label = button.querySelector('span');
    const suffix = isArabic ? ' · غير متاح' : ' · unavailable';
    if (label && !label.textContent.includes(suffix)) label.textContent += suffix;
  };
  const apply = () => {
    markUnavailableStarter();
    const grid = document.getElementById('startersGrid');
    if (grid && !grid.__yemenAiUnavailableObserver) {
      const observer = new MutationObserver(markUnavailableStarter);
      observer.observe(grid, { childList: true, subtree: true });
      grid.__yemenAiUnavailableObserver = observer;
    }
  };
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', apply, { once: true });
  } else {
    apply();
  }
})();