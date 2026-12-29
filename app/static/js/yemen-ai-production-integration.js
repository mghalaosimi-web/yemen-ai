let googleAuthAvailable = false;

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
      const err = new Error(typeof message === 'string' ? message : JSON.stringify(message));
      err.status = response.status;
      throw err;
    }
    return data;
  };

  const recoverExpiredSession = async function () {
    try {
      await fetch('/api/auth/logout', { method: 'POST', credentials: 'same-origin' });
    } catch (_) {}
    if (typeof state !== 'undefined' && state.user) {
      state.user = null;
      if (typeof saveState === 'function') saveState();
      if (typeof renderUserFooter === 'function') renderUserFooter();
    }
  };

  const loadServerConversations = async function () {
    try {
      const data = await apiRequest('/api/conversations');
      const rows = Array.isArray(data.conversations) ? data.conversations : [];
      const localById = new Map(state.conversations.filter(function (item) { return !item.isDemo; }).map(function (item) { return [item.id, item]; }));
      state.conversations = rows.map(function (row) {
        const local = localById.get(row.id);
        return local || {
          id: row.id, title: row.title || (state.lang === 'ar' ? 'محادثة جديدة' : 'New conversation'),
          mode: 'flash', isDemo: false, pinned: false, messages: [], updatedAt: row.updated_at
        };
      });
      if (!state.activeChatId || !state.conversations.some(function (item) { return item.id === state.activeChatId; })) {
        state.activeChatId = state.conversations.length ? state.conversations[0].id : null;
      }
      saveState();
      renderSidebar();
      if (state.activeChatId) await loadServerHistory(state.activeChatId);
      else renderMainView();
    } catch (err) {
      if (err && err.status === 401) {
        await recoverExpiredSession();
      }
      // A fresh guest has no guest cookie until their first chat request.
    }
  };

  const loadServerHistory = async function (sessionId) {
    if (!sessionId) return;
    try {
      const rows = await apiRequest('/api/conversations/' + encodeURIComponent(sessionId));
      const conversation = state.conversations.find(function (item) { return item.id === sessionId; });
      if (!conversation || !Array.isArray(rows)) return;
      const existingMessages = Array.isArray(conversation.messages) ? conversation.messages : [];
      conversation.messages = rows.map(function (row, index) {
        const role = row.role === 'user' ? 'user' : 'assistant';
        const content = String(row.content || '');
        const prev = existingMessages[index];
        const msg = {
          id: 'server-' + String(row.id || index),
          role: role,
          content: content,
          createdAt: row.created_at
        };
        if (role === 'assistant' && prev && prev.role === 'assistant' && prev.content && content && prev.content.indexOf(content) === 0) {
          if (prev.activity) msg.activity = prev.activity;
          if (prev.sources) msg.sources = prev.sources;
          if (prev.engine) msg.engine = prev.engine;
        }
        return msg;
      });
      renderMainView();
      renderSidebar();
      saveState();
    } catch (_) {}
  };

  document.addEventListener('click', function (event) {
    const deleteButton = event.target.closest('[data-del-chat]');
    if (deleteButton) {
      event.preventDefault();
      event.stopPropagation();
      const sessionId = deleteButton.getAttribute('data-del-chat');
      const conversation = state.conversations.find(function (item) { return item.id === sessionId; });
      if (!conversation) return;
      if (conversation.isDemo) {
        state.conversations = state.conversations.filter(function (item) { return item.id !== sessionId; });
        if (state.activeChatId === sessionId) state.activeChatId = null;
        saveState();
        renderSidebar();
        renderMainView();
        return;
      }
      apiRequest('/api/conversations/' + encodeURIComponent(sessionId), { method: 'DELETE' })
        .then(function () {
          state.conversations = state.conversations.filter(function (item) { return item.id !== sessionId; });
          if (state.activeChatId === sessionId) state.activeChatId = null;
          saveState();
          renderSidebar();
          renderMainView();
          showToast(state.lang === 'ar' ? 'تم حذف المحادثة من الخادم' : 'Conversation deleted from server');
        })
        .catch(function (error) {
          showToast(error.message, 'error');
        });
      return;
    }
    const chatItem = event.target.closest('[data-open-chat]');
    if (chatItem) {
      const sessionId = chatItem.getAttribute('data-open-chat');
      window.setTimeout(function () { loadServerHistory(sessionId); }, 0);
    }
    const feedbackButton = event.target.closest('[data-fb-up], [data-fb-down]');
    if (feedbackButton) {
      const messageId = feedbackButton.getAttribute('data-fb-up') || feedbackButton.getAttribute('data-fb-down');
      const conversation = state.conversations.find(function (item) { return item.id === state.activeChatId; });
      if (!conversation || !state.user) return;
      const index = conversation.messages.findIndex(function (item) { return item.id === messageId; });
      if (index < 0 || conversation.messages[index].role !== 'assistant') return;
      const previous = conversation.messages.slice(0, index).reverse().find(function (item) { return item.role === 'user'; });
      const answer = conversation.messages[index];
      if (!previous || !answer.content) return;
      apiRequest('/api/chat/feedback', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: previous.content,
          answer: answer.content,
          rating: feedbackButton.hasAttribute('data-fb-up') ? 5 : 1,
          notes: '',
          session_id: String(state.activeChatId)
        })
      }).then(function () {
        showToast(state.lang === 'ar' ? 'تم إرسال تقييمك' : 'Feedback submitted');
      }).catch(function (error) {
        showToast(error.message, 'error');
      });
    }
  }, true);

  const refreshRealUser = async function () {
    try {
      const me = await apiRequest('/api/auth/me');
      state.user = { name: me.username, username: me.username, role: me.role, email: me.role || 'user' };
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
        const priorSteps = message.activity && Array.isArray(message.activity.steps)
          ? message.activity.steps.filter(function (step) { return step.status === 'completed'; })
          : [];
        message.activity = message.activity || { steps: [] };
        message.activity.status = 'running';
        message.activity.summary = state.lang === 'ar' ? 'جارٍ إرسال الطلب إلى Yemen AI...' : 'Sending request to Yemen AI...';
        message.activity.steps = priorSteps.concat([{
          title: state.lang === 'ar' ? 'معالجة الطلب' : 'Processing request',
          status: 'running',
          detail: chosenMode
        }]);
      });

      const modeMap = { flash: 'fast', fast: 'fast', deep: 'deep', agent: 'agent' };
      const chatPayload = JSON.stringify({
        message: prompt || (state.lang === 'ar' ? 'حلل المستند المرفق واستخرج أهم النقاط.' : 'Analyze the attached document and extract key points.'),
        session_id: String(chatId).replace(/[^A-Za-z0-9_.:-]/g, '-').slice(0, 120),
        document_id: documentId,
        retrieval_mode: 'automatic',
        ai_mode: modeMap[chosenMode] || 'fast'
      });
      let result;
      try {
        result = await apiRequest('/api/chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: chatPayload
        });
      } catch (chatErr) {
        if (chatErr && chatErr.status === 401 && !documentId) {
          await recoverExpiredSession();
          if (typeof showToast === 'function') {
            showToast(state.lang === 'ar' ? 'انتهت الجلسة السابقة؛ تمت المتابعة كضيف.' : 'Previous session expired; continuing as guest.');
          }
          result = await apiRequest('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: chatPayload
          });
        } else {
          throw chatErr;
        }
      }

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
      loadServerConversations();
    } catch (error) {
      const needsSignIn = !state.user && error && (error.status === 429 || (error.status === 401 && !!document.getElementById('authModal')));
      patch(function (message) {
        message.content = needsSignIn
          ? (state.lang === 'ar'
              ? '**انتهت الجلسة التجريبية أو هذه الميزة تتطلب حساباً.** سجّل الدخول أو أنشئ حساباً مجانياً للمتابعة وحفظ محادثاتك.'
              : '**Trial limit reached or sign-in required.** Sign in or create a free account to continue and save your chats.')
          : (state.lang === 'ar' ? '**تعذر إكمال الطلب:** ' : '**Request failed:** ') + String(error.message || error);
        message.activity = message.activity || { steps: [] };
        message.activity.status = 'failed';
        message.activity.summary = state.lang === 'ar' ? 'فشل الاتصال بالخدمة الفعلية' : 'The live service request failed';
        (message.activity.steps || []).forEach(function (step) { if (step.status === 'running') step.status = 'failed'; });
      });
      if (needsSignIn && typeof openAuthModal === 'function') {
        openAuthModal('signin');
      }
    } finally {
      state.isGenerating = false;
      saveState();
      updateSendBtnState();
    }
  };

  // Pinning and renaming are local-only prototype actions; keep their controls
  // visible but disabled until persistent backend contracts exist.
  const renderSidebarOriginal = renderSidebar;
  renderSidebar = function () {
    renderSidebarOriginal();
    if (el.sidebarList) {
      el.sidebarList.querySelectorAll('[data-pin-chat], [data-rename-chat]').forEach(function (button) {
        button.disabled = true;
        button.setAttribute('aria-disabled', 'true');
        button.title = state.lang === 'ar'
          ? 'هذه الوظيفة غير متصلة بالخادم حالياً.'
          : 'This action is not connected to the server yet.';
      });
    }
  };

  // The browser SpeechRecognition API has no pause operation.
  if (el.voicePauseBtn) {
    el.voicePauseBtn.disabled = true;
    el.voicePauseBtn.setAttribute('aria-disabled', 'true');
    el.voicePauseBtn.title = state.lang === 'ar'
      ? 'الإيقاف المؤقت غير مدعوم في واجهة التعرف الصوتي الحالية.'
      : 'Pause is not supported by the current speech-recognition interface.';
  }

  // Prototype-only execution lab actions have no corresponding backend route.
  // Keep their positions in the owner's design, but do not let them run fake work.
  const unavailableReason = state.lang === 'ar'
    ? 'هذه الأداة غير متصلة بخدمة فعلية حالياً.'
    : 'This control is not connected to a live backend capability yet.';
  const renderLabGridOriginal = renderLabGrid;
  renderLabGrid = function () {
    renderLabGridOriginal();
    if (el.labGrid) {
      el.labGrid.querySelectorAll('button').forEach(function (button) {
        button.disabled = true;
        button.setAttribute('aria-disabled', 'true');
        button.title = unavailableReason;
      });
    }
  };
  if (el.pickDemoPdfBtn) {
    el.pickDemoPdfBtn.disabled = true;
    el.pickDemoPdfBtn.setAttribute('aria-disabled', 'true');
    el.pickDemoPdfBtn.title = unavailableReason;
  }

  // Never persist a fake signed-in identity. Restore the real HttpOnly-cookie session.
  refreshRealUser().then(function () {
    if (location.pathname === '/login') {
      openAuthModal(state.user ? 'account' : 'signin');
    }
    return loadServerConversations();
  });
  apiRequest('/api/auth/google/status').then(function (data) {
    googleAuthAvailable = !!(data && data.enabled);
  }).catch(function () { googleAuthAvailable = false; });

  // Expose truthful mode availability to the existing mode selector without
  // displaying provider names or changing the approved visual design.
  apiRequest('/api/ai/modes').then(function (data) {
    const modes = data && data.modes ? data.modes : {};
    const map = { flash: 'fast', deep: 'deep', agent: 'agent' };
    const keys = Object.keys(map);
    const applyAvailability = function () {
      const available = [];
      keys.forEach(function (key) {
        const option = document.querySelector('[data-set-mode="' + key + '"]');
        const status = modes[map[key]];
        const unavailable = !!status && (status.enabled === false || status.configured === false);
        if (option) {
          option.disabled = unavailable;
          option.setAttribute('aria-disabled', String(unavailable));
          option.title = unavailable
            ? (state.lang === 'ar' ? 'هذا الوضع غير مفعّل حالياً على الخادم' : 'This mode is not enabled on the server')
            : '';
        }
        if (!unavailable) available.push(key);
      });
      return available;
    };

    let available = applyAvailability();
    if (!available.length) {
      showToast(state.lang === 'ar'
        ? 'لا توجد أوضاع ذكاء اصطناعي مهيأة حالياً. حاول لاحقاً.'
        : 'No AI modes are configured right now. Please try again later.', 'error');
      return;
    }

    // A persisted default may become unavailable after a deployment or
    // configuration change. Fall back to a real available mode and persist it.
    if (!available.includes(state.mode)) {
      state.mode = available[0];
      if (!available.includes(state.defaultMode)) state.defaultMode = available[0];
      saveState();
      renderAgentLabels();
      renderSettingsDropdowns();
      applyAvailability();
    }
  }).catch(function () {});

  if (typeof document !== 'undefined') {
    document.addEventListener('keydown', function (event) {
      var target = event.target;
      var tag = target && target.tagName ? target.tagName.toLowerCase() : '';
      var isEditable = tag === 'input' || tag === 'textarea' || (target && target.isContentEditable);

      if (event.key === '/' && !isEditable && !event.ctrlKey && !event.metaKey && !event.altKey) {
        var composer = document.getElementById('composerInput') || document.getElementById('chatInput') || document.querySelector('textarea[data-chat-input], textarea');
        if (composer && typeof composer.focus === 'function') {
          event.preventDefault();
          composer.focus();
        }
      } else if (event.key === 'Enter' && (event.ctrlKey || event.metaKey) && isEditable) {
        var sendBtn = document.getElementById('sendBtn') || document.querySelector('button[data-send-btn], button[type="submit"]');
        if (sendBtn && !sendBtn.disabled && typeof sendBtn.click === 'function') {
          event.preventDefault();
          sendBtn.click();
        }
      }
    });

    var attachCopyButtons = function () {
      var blocks = document.querySelectorAll('pre');
      blocks.forEach(function (pre) {
        if (pre.dataset.yemenCopyAttached === '1') return;
        pre.dataset.yemenCopyAttached = '1';
        if (getComputedStyle(pre).position === 'static') {
          pre.style.position = 'relative';
        }
        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'yemen-copy-code-btn';
        btn.textContent = 'نسخ';
        btn.setAttribute('aria-label', 'Copy code');
        btn.style.cssText = 'position:absolute;top:6px;left:6px;padding:2px 8px;font-size:11px;border-radius:6px;border:1px solid rgba(255,255,255,0.2);background:rgba(15,41,88,0.85);color:#fff;cursor:pointer;z-index:2;';
        btn.addEventListener('click', function () {
          var codeEl = pre.querySelector('code');
          var text = '';
          if (codeEl) {
            text = codeEl.innerText;
          } else {
            var clone = pre.cloneNode(true);
            var cloneBtn = clone.querySelector('.yemen-copy-code-btn');
            if (cloneBtn && cloneBtn.parentNode) cloneBtn.parentNode.removeChild(cloneBtn);
            text = clone.textContent || '';
          }
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(text).then(function () {
              btn.textContent = 'تم النسخ';
              setTimeout(function () { btn.textContent = 'نسخ'; }, 1500);
            }).catch(function () {});
          }
        });
        pre.appendChild(btn);
      });
    };

    if (typeof MutationObserver !== 'undefined' && document.body) {
      var copyScheduled = false;
      var observer = new MutationObserver(function () {
        if (copyScheduled) return;
        copyScheduled = true;
        var run = function () { copyScheduled = false; attachCopyButtons(); };
        if (typeof requestAnimationFrame === 'function') requestAnimationFrame(run);
        else setTimeout(run, 16);
      });
      observer.observe(document.body, { childList: true, subtree: true });
      attachCopyButtons();
    }
  }
})();
