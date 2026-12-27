function renderStarters() {
        el.startersGrid.innerHTML = t('starters').map(function (s, idx) {
          const unavailable = Boolean(s.demoPdf);
          return (
            '<button class="starter-chip" type="button" data-starter-idx="' + idx + '"' +
              (unavailable ? ' disabled aria-disabled="true" title="لا يوجد مرفق PDF تجريبي في الخادم الحالي"' : '') + '>' +
              '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2L14.5 9.5L22 12L14.5 14.5L12 22L9.5 14.5L2 12L9.5 9.5Z"/></svg>' +
              '<span>' + escHtml(s.label) + (unavailable ? (state.lang === 'ar' ? ' · غير متاح' : ' · unavailable') : '') + '</span>' +
            '</button>'
          );
        }).join('');
      }