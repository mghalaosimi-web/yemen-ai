/* Yemen AI production template integration adapter.
 * This code runs inside the template's existing closure so the original UI
 * state/rendering remains authoritative while requests use the real API.
 */
(function installYemenAIProductionAdapter() {
  const apiRequest = async function (url, options) {
    const response = await fetch(url, Object.assign({ credentials: 'same-origin' }, options || {}));
    let data = {};
    try { data = await response.json(); } catch (_) {}
    if (!response.ok) {
      const message = data.detail || data.message || ('HTTP ' + response.status);
      throw new Error(typeof message === 'string' ? message : JSON.stringify(message));
    }
    return data;
  };

  const refreshRealUser = async function () {
    try {
      const me = await apiRequest('/api/auth/me');
      state.user = { name: me.username, username: me.username, role: me.role, email: me.username };
    } catch (_) {
      state.user = null;
    }
    renderUserFooter();
    saveState();
  };

  runSimulation = async function (chatId, msgId, prompt, file, chosenMode) {
    state.isGenerating = true;
    updateSendBtnState();
    const patch = function (fn) {
      const conversation = state.conversations.find(function (item) { return item.id === chatId; });
      if (!conversation) return;
      const message = conversation.messages.find(function (item) { return item.id === msgId; });
      if (!message) return;
      fn(message);
      renderMessages();
    };
    try {
      let documentId = null;
      if (file) {
        if (!file.rawFile) {
          throw new Error(state.lang === 'ar'
            ? 'تعذر الوصول إلى الملف الأصلي. أعد إرفاقه من جهازك.'
            : 'The original file is unavailable. Please attach it again.');
        }
        patch(function (message) {
          message.activity = {
            status: 'running',
            summary: state.lang === 'ar' ? 'جارٍ رفع المستند وفهرسته على الخادم...' : 'Uploading and indexing the document...',
            steps: [{ title: state.lang === 'ar' ? 'رفع الملف' : 'Upload file', status: 'running', detail: file.name }]
          };
        });
        const form = new FormData();
        form.append('file', file.rawFile, file.name);
        const uploaded = await apiRequest('/api/chat/documents', { method: 'POST', body: form });
        documentId = uploaded.document_id;
        patch(function (message) {
          message.activity.steps[0].status = 'completed';
          message.activity.steps.push({
            title: state.lang === 'ar' ? 'فهرسة المحتوى' : 'Index content',
            status: 'completed',
            detail: String(uploaded.chunks || 0) + (state.lang === 'ar' ? ' مقطع' : ' chunks')
          });
          message.activity.summary = uploaded.message || (state.lang === 'ar' ? 'اكتمل تجهيز المستند' : 'Document is ready');
        });
      }

      patch(function (message) {
        message.activity = message.activity || { steps: [] };
        message.activity.status = 'running';
        message.activity.summary = state.lang === 'ar' ? 'جارٍ إرسال الطلب إلى Yemen AI...' : 'Sending request to Yemen AI...';
        message.activity.steps = (message.activity.steps || []).concat([{
          title: state.lang === 'ar' ? 'معالجة الطلب' : 'Processing request',
          status: 'running',
          detail: chosenMode
        }]);
      });

      const modeMap = { flash: 'fast', fast: 'fast', deep: 'deep', agent: 'agent' };
      const result = await apiRequest('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: prompt || (state.lang === 'ar' ? 'حلل المستند المرفق واستخرج أهم النقاط.' : 'Analyze the attached document and extract key points.'),
          session_id: String(chatId).replace(/[^A-Za-z0-9_.:-]/g, '-').slice(0, 120),
          document_id: documentId,
          retrieval_mode: 'automatic',
          ai_mode: modeMap[chosenMode] || 'fast'
        })
      });

      if (!result || !result.reply) throw new Error(state.lang === 'ar' ? 'لم يُرجع الخادم إجابة.' : 'The server returned no answer.');
      let answer = String(result.reply);
      const sources = Array.isArray(result.sources) ? result.sources : [];
      if (sources.length) {
        const sourceLines = sources.slice(0, 8).map(function (source, index) {
          const label = source.title || source.source || source.filename || source.name || ('Source ' + (index + 1));
          const url = source.url || source.href;
          return url && /^https?:\/\//i.test(String(url))
            ? (index + 1) + '. [' + String(label).replace(/[\[\]]/g, '') + '](' + url + ')'
            : (index + 1) + '. ' + String(label);
        });
        answer += '\n\n' + (state.lang === 'ar' ? '### المصادر المسترجعة\n' : '### Retrieved sources\n') + sourceLines.join('\n');
      }
      patch(function (message) {
        message.content = answer;
        message.activity = message.activity || { steps: [] };
        message.activity.status = 'completed';
        message.activity.summary = state.lang === 'ar' ? 'اكتملت المعالجة من خادم Yemen AI' : 'Completed by the Yemen AI server';
        const steps = message.activity.steps || [];
        steps.forEach(function (step) { if (step.status === 'running') step.status = 'completed'; });
        message.sources = sources;
        message.engine = 'Yemen AI';
      });
      saveState();
    } catch (error) {
      patch(function (message) {
        message.content = (state.lang === 'ar' ? '**تعذر إكمال الطلب:** ' : '**Request failed:** ') + String(error.message || error);
        message.activity = message.activity || { steps: [] };
        message.activity.status = 'failed';
        message.activity.summary = state.lang === 'ar' ? 'فشل الاتصال بالخدمة الفعلية' : 'The live service request failed';
        (message.activity.steps || []).forEach(function (step) { if (step.status === 'running') step.status = 'failed'; });
      });
    } finally {
      state.isGenerating = false;
      saveState();
      updateSendBtnState();
    }
  };

  // Never persist a fake signed-in identity. Restore the real HttpOnly-cookie session.
  refreshRealUser();
  // Expose truthful mode availability to the existing mode selector without
  // displaying provider names or changing the approved visual design.
  apiRequest('/api/ai/modes').then(function (data) {
    const modes = data && data.modes ? data.modes : {};
    const map = { flash: 'fast', deep: 'deep', agent: 'agent' };
    Object.keys(map).forEach(function (key) {
      const option = document.querySelector('[data-set-mode="' + key + '"]');
      if (option && modes[map[key]] && (modes[map[key]].enabled === false || modes[map[key]].configured === false)) {
        option.setAttribute('aria-disabled', 'true');
        option.title = state.lang === 'ar' ? 'هذا الوضع غير مفعّل حالياً على الخادم' : 'This mode is not enabled on the server';
      }
    });
  }).catch(function () {});
})();
