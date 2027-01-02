let googleAuthAvailable = false;

/* Yemen AI production template integration adapter.
 * This code runs inside the template's existing closure so the original UI
 * state/rendering remains authoritative while requests use the real API.
 */
(function installYemenAIProductionAdapter() {
  const apiRequest = async function (url, options) {
    const controller = typeof AbortController === 'function' ? new AbortController() : null;
    const timeoutMs = (options && options.timeoutMs) ? options.timeoutMs : 70000;
    const timer = controller ? setTimeout(function () { controller.abort(); }, timeoutMs) : null;
    let response;
    try {
      const fetchOpts = Object.assign({ credentials: 'same-origin' }, options || {});
      if (controller && !fetchOpts.signal) fetchOpts.signal = controller.signal;
      response = await fetch(url, fetchOpts);
    } catch (netErr) {
      if (netErr && netErr.name === 'AbortError') {
        const tErr = new Error(typeof state !== 'undefined' && state.lang === 'ar'
          ? 'انتهت مهلة معالجة الطلب (قد يكون الملف كبيراً جداً). جرّب ملفاً أصغر أو أعد المحاولة.'
          : 'Request timed out while processing. Please try a smaller file or retry.');
        tErr.status = 408;
        throw tErr;
      }
      throw netErr;
    } finally {
      if (timer) clearTimeout(timer);
    }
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
      if (state.activeChatId && !state.conversations.some(function (item) { return item.id === state.activeChatId; })) {
        state.activeChatId = null;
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
    } catch (err) {
      if (err && err.status === 401) {
        state.user = null;
      }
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
            title: uploaded.is_image
              ? (state.lang === 'ar' ? 'تجهيز الصورة' : 'Prepare image')
              : (state.lang === 'ar' ? 'فهرسة المحتوى' : 'Index content'),
            status: 'completed',
            detail: uploaded.is_image
              ? (state.lang === 'ar' ? 'جاهزة للتعديل والتحليل' : 'Ready for edit/analysis')
              : (String(uploaded.chunks || 0) + (state.lang === 'ar' ? ' مقطع' : ' chunks'))
          });
          message.activity.summary = uploaded.message || (state.lang === 'ar' ? 'اكتمل تجهيز الملف' : 'File is ready');
        });
      }

      patch(function (message) {
        const priorSteps = message.activity && Array.isArray(message.activity.steps)
          ? message.activity.steps.filter(function (step) { return step.status === 'completed'; })
          : [];
        message.activity = message.activity || { steps: [] };
        message.activity.status = 'running';
        message.activity.summary = state.lang === 'ar' ? 'جارٍ التفكير...' : 'Thinking...';
        message.activity.steps = priorSteps.concat([{
          title: state.lang === 'ar' ? 'معالجة الطلب' : 'Processing request',
          status: 'running',
          detail: chosenMode
        }]);
      });

      const modeMap = { flash: 'fast', fast: 'fast', deep: 'deep', agent: 'agent' };
      const rawMsg = prompt || (state.lang === 'ar' ? 'حلل المستند المرفق واستخرج أهم النقاط.' : 'Analyze the attached document and extract key points.');
      const useResearchRoute = /^\/(research|بحث)\b/i.test(rawMsg.trim());
      const useRunRoute = !useResearchRoute && /^\/run\b/i.test(rawMsg.trim());
      const useDataRoute = !useResearchRoute && !useRunRoute && /^\/data\b/i.test(rawMsg.trim());
      const useBuildRoute = !useResearchRoute && !useRunRoute && !useDataRoute && /^\/build\b/i.test(rawMsg.trim());
      const useVisualRoute = !useResearchRoute && !useRunRoute && !useDataRoute && !useBuildRoute && /^\/(diagram|poster|مخطط)\b/i.test(rawMsg.trim());
      const useStoryboardRoute = !useResearchRoute && !useRunRoute && !useDataRoute && !useBuildRoute && !useVisualRoute && /^\/storyboard\b/i.test(rawMsg.trim());
      const useRepoPlanRoute = !useResearchRoute && !useRunRoute && !useDataRoute && !useBuildRoute && !useVisualRoute && !useStoryboardRoute && /^\/repo-plan\b/i.test(rawMsg.trim());
      const useAnimationRoute = !useResearchRoute && !useRunRoute && !useDataRoute && !useBuildRoute && !useVisualRoute && !useStoryboardRoute && !useRepoPlanRoute && (Boolean(window.__yaiAnimationActive) || /^\/(animate|anim)\b/i.test(rawMsg.trim()));
      const useGitHubRoute = !useResearchRoute && !useRunRoute && !useDataRoute && !useBuildRoute && !useVisualRoute && !useStoryboardRoute && !useRepoPlanRoute && !useAnimationRoute && (Boolean(window.__yaiGithubActive) || /^\/(repo|github)\b/i.test(rawMsg.trim()));
      const useCyberRoute = !useResearchRoute && !useRunRoute && !useDataRoute && !useBuildRoute && !useVisualRoute && !useStoryboardRoute && !useRepoPlanRoute && !useAnimationRoute && !useGitHubRoute && (Boolean(window.__yaiCyberDefenseActive) || /^\/(cyber|sec)\b/i.test(rawMsg.trim()));
      const cleanCyberMsg = rawMsg.replace(/^\/(cyber|sec)\s*/i, '').trim() || rawMsg;
      const cleanAnimMsg = rawMsg.replace(/^\/(animate|anim|storyboard)\s*/i, '').trim() || rawMsg;
      const cleanRepoMsg = rawMsg.replace(/^\/(repo|github|repo-plan)\s*/i, '').trim() || rawMsg;

      let result;
      let generatedSvg = null;
      if (useRunRoute) {
        const code = rawMsg.replace(/^\/run\s*/i, '').trim() || 'print("Yemen AI Sandbox OK")';
        const rRes = await apiRequest('/api/capabilities/run-code', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ code })
        });
        result = {
          reply: '💻 **نتيجة التنفيذ المعزول** (`exit ' + rRes.exit_code + '`):\n```text\n' + (rRes.stdout || rRes.stderr || '(no output)') + '\n```',
          sources: []
        };
      } else if (useDataRoute) {
        const rawData = rawMsg.replace(/^\/data\s*/i, '').trim();
        const dRes = await apiRequest('/api/capabilities/analyze-data', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ raw_text: rawData, title: 'تحليل البيانات' })
        });
        generatedSvg = dRes.svg_chart || null;
        result = {
          reply: '📊 **تحليل البيانات** (`' + dRes.format + '` — `' + dRes.rows_count + '` صفوف):\n```json\n' + JSON.stringify(dRes.numeric_stats, null, 2) + '\n```',
          sources: []
        };
      } else if (useBuildRoute) {
        const appPrompt = rawMsg.replace(/^\/build\s*/i, '').trim() || 'تطبيق Yemen AI';
        const bRes = await apiRequest('/api/capabilities/build-app', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ prompt: appPrompt, template: 'landing' })
        });
        result = {
          reply: '🌐 **تم بناء الصفحة الكاملة:** `' + bRes.title + '` (' + bRes.size_bytes + ' bytes)\n```html\n' + bRes.html_code.slice(0, 2200) + '\n```',
          sources: []
        };
      } else if (useVisualRoute) {
        const title = rawMsg.replace(/^\/(diagram|poster|مخطط)\s*/i, '').trim() || 'مخطط Yemen AI';
        const vRes = await apiRequest('/api/capabilities/visual-asset', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ title, kind: 'diagram' })
        });
        generatedSvg = vRes.svg_markup || null;
        result = { reply: '🖼️ **تم إنشاء المخطط البصري:** ' + title, sources: [] };
      } else if (useResearchRoute) {
        const q = rawMsg.replace(/^\/(research|بحث)\s*/i, '').trim() || rawMsg;
        const rRes = await apiRequest('/api/capabilities/deep-research', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ query: q, include_security: true })
        });
        result = { reply: rRes.markdown_report || '', sources: rRes.findings || [] };
      } else if (useStoryboardRoute) {
        const sbRes = await apiRequest('/api/animation/storyboard', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ prompt: cleanAnimMsg, scenes_count: 3, style: window.__yaiAnimStyle || 'vibrant' })
        });
        const sb = (sbRes && sbRes.storyboard) || {};
        const scenes = sb.scenes || [];
        generatedSvg = scenes[0] ? scenes[0].svg_markup : null;
        result = {
          reply: '🎞️ **تم توليد القصة المصورة (Storyboard):** ' + (sb.title || cleanAnimMsg) + '\n- عدد المشاهد: `' + scenes.length + '` | المدة الإجمالية: `' + (sb.total_duration_sec || 10.5) + 's`',
          sources: []
        };
      } else if (useRepoPlanRoute) {
        const repoSlug = (window.__yaiActiveRepo || 'mghalaosimi-web/yemen-ai').split('/');
        const pRes = await apiRequest('/api/github/repos/' + encodeURIComponent(repoSlug[0] || 'mghalaosimi-web') + '/' + encodeURIComponent(repoSlug[1] || 'yemen-ai') + '/ai-plan', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ instruction: cleanRepoMsg, ref: window.__yaiActiveRepoBranch || 'main' })
        });
        result = { reply: pRes.plan_markdown || '', sources: [] };
      } else if (useAnimationRoute) {
        patch(function (message) {
          message.engine = 'Yemen AI Animation Studio';
          if (message.activity && message.activity.steps && message.activity.steps.length) {
            message.activity.steps[message.activity.steps.length - 1].title = state.lang === 'ar' ? 'توليد مشهد رسوم متحركة' : 'Generating animated scene';
          }
        });
        const animRes = await apiRequest('/api/animation/generate', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            prompt: cleanAnimMsg,
            style: window.__yaiAnimStyle || 'vibrant',
            duration_sec: 4.0,
            fps: 30
          })
        });
        const sc = (animRes && animRes.scene) || {};
        generatedSvg = sc.svg_markup || null;
        result = {
          reply: state.lang === 'ar'
            ? ('🎬 **تم توليد المشهد المتحرك:** ' + (sc.title || cleanAnimMsg) + '\n- الطبقات: `' + ((sc.layers || []).length) + '` | المدة: `' + (sc.duration_sec || 4) + 's` | السرعة: `' + (sc.fps || 30) + ' FPS`\n- المهارة المطبقة: `' + (sc.skill_id || 'squash_stretch') + '`')
            : ('🎬 **Animated Scene Generated:** ' + (sc.title || cleanAnimMsg) + '\n- Layers: `' + ((sc.layers || []).length) + '` | Duration: `' + (sc.duration_sec || 4) + 's` | FPS: `' + (sc.fps || 30) + '`'),
          sources: []
        };
      } else if (useGitHubRoute) {
        patch(function (message) {
          message.engine = 'Yemen AI GitHub Developer';
          if (message.activity && message.activity.steps && message.activity.steps.length) {
            message.activity.steps[message.activity.steps.length - 1].title = state.lang === 'ar' ? 'جلب وتحليل مستودع GitHub' : 'Fetching & analyzing GitHub repo';
          }
        });
        if (/^(search|ابحث)\b/i.test(cleanRepoMsg)) {
          const q = cleanRepoMsg.replace(/^(search|ابحث(\s+عن)?)\s*/i, '').trim() || 'yemen ai';
          const sRes = await apiRequest('/api/github/search?q=' + encodeURIComponent(q));
          const items = (sRes && sRes.items) || [];
          result = {
            reply: (state.lang === 'ar' ? '🔍 **نتائج البحث في GitHub عن:** `' : '🔍 **GitHub Search Results for:** `') + q + '`\n\n' +
              (items.length ? items.map(function (it, idx) {
                return (idx + 1) + '. **[' + it.full_name + '](' + it.html_url + ')** ⭐ ' + it.stars + ' · `' + it.language + '`\n   ' + (it.description || '');
              }).join('\n') : 'لم يتم العثور على نتائج.'),
            sources: []
          };
        } else {
          const repoSlug = (window.__yaiActiveRepo || 'mghalaosimi-web/yemen-ai').split('/');
          const owner = repoSlug[0] || 'mghalaosimi-web';
          const repo = repoSlug[1] || 'yemen-ai';
          const devRes = await apiRequest('/api/github/repos/' + encodeURIComponent(owner) + '/' + encodeURIComponent(repo) + '/ai-develop', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              instruction: cleanRepoMsg,
              path: window.__yaiActiveRepoFile || null,
              ref: window.__yaiActiveRepoBranch || 'main'
            })
          });
          result = { reply: devRes.reply || '', sources: [] };
        }
      } else if (useCyberRoute) {
        patch(function (message) {
          message.engine = 'Yemen AI Cyber Defense';
          if (message.activity && message.activity.steps && message.activity.steps.length) {
            message.activity.steps[message.activity.steps.length - 1].title = state.lang === 'ar' ? 'استشارة وكيل الدفاع السيبراني' : 'Consulting Cyber Defense Agent';
          }
        });
        result = await apiRequest('/api/cyber/mentor', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            message: cleanCyberMsg,
            agent_role: window.__yaiCyberAgentRole || 'auto',
            ai_mode: modeMap[chosenMode] || 'fast',
            use_live_sources: true
          })
        });
      } else {
        const activeProj = typeof window.__yaiGetActiveProjectContext === 'function' ? window.__yaiGetActiveProjectContext() : null;
        const projPrefix = activeProj && activeProj.system_prompt
          ? ('[تعليمات المشروع: ' + activeProj.name + ']\n' + activeProj.system_prompt + '\n\n')
          : '';
        const effectiveSessionId = activeProj
          ? ('proj-' + activeProj.id + '-' + String(chatId)).replace(/[^A-Za-z0-9_.:-]/g, '-').slice(0, 120)
          : String(chatId).replace(/[^A-Za-z0-9_.:-]/g, '-').slice(0, 120);
        const chatPayload = JSON.stringify({
          message: projPrefix + rawMsg,
          session_id: effectiveSessionId,
          document_id: documentId,
          retrieval_mode: 'automatic',
          ai_mode: modeMap[chosenMode] || 'fast'
        });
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
      }

      if (!result || !result.reply) throw new Error(state.lang === 'ar' ? 'لم يُرجع الخادم إجابة.' : 'The server returned no answer.');
      let answer = String(result.reply);
      if (typeof window.__yaiRecordProjectMessage === 'function') {
        window.__yaiRecordProjectMessage(rawMsg, answer);
      }
      if (useCyberRoute && result.agent) {
        const agentBadge = (state.lang === 'ar' ? '🛡️ **الوكيل السيبراني:** ' : '🛡️ **Cyber Agent:** ') + String(result.agent.label || result.agent.id || 'Cyber Mentor');
        answer = agentBadge + '\n\n' + answer;
      }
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
        if (generatedSvg) message.svgMarkup = generatedSvg;
        message.activity = message.activity || { steps: [] };
        message.activity.status = 'completed';
        message.activity.summary = state.lang === 'ar' ? 'تم التنفيذ' : 'Done';
        const steps = message.activity.steps || [];
        steps.forEach(function (step) { if (step.status === 'running') step.status = 'completed'; });
        message.sources = sources;
        message.engine = useAnimationRoute ? 'Yemen AI Animation Studio' : (useCyberRoute ? 'Yemen AI Cyber Defense' : 'Yemen AI');
      });
      saveState();
      if (typeof window.__yemenDriveAutoSync === 'function') window.__yemenDriveAutoSync();
      if (state.user) {
        apiRequest('/api/conversations').then(function (data) {
          const rows = Array.isArray(data && data.conversations) ? data.conversations : [];
          if (!rows.length) return;
          const byId = new Map(state.conversations.map(function (c) { return [c.id, c]; }));
          let changed = false;
          rows.forEach(function (row) {
            const existing = byId.get(row.id);
            if (!existing) {
              state.conversations.push({
                id: row.id,
                title: row.title || (state.lang === 'ar' ? 'محادثة جديدة' : 'New conversation'),
                mode: 'flash', isDemo: false, pinned: false, messages: [], updatedAt: row.updated_at
              });
              changed = true;
            } else if (row.updated_at && existing.updatedAt !== row.updated_at) {
              existing.updatedAt = row.updated_at;
              if (row.title && existing.title !== row.title) existing.title = row.title;
              changed = true;
            }
          });
          if (changed) { saveState(); renderSidebar(); }
        }).catch(function () {});
      }
    } catch (error) {
      const needsSignIn = !state.user && error && (error.status === 429 || (error.status === 401 && !!document.getElementById('authModal')));
      const safeErr = String(error && error.message ? error.message : error);
      patch(function (message) {
        message.content = needsSignIn
          ? (state.lang === 'ar'
              ? '**انتهت الجلسة التجريبية أو هذه الميزة تتطلب حساباً.** سجّل الدخول أو أنشئ حساباً مجانياً للمتابعة وحفظ محادثاتك.'
              : '**Trial limit reached or sign-in required.** Sign in or create a free account to continue and save your chats.')
          : (state.lang === 'ar' ? '**تعذر إكمال الطلب:** \u2066' + safeErr + '\u2069' : '**Request failed:** ' + safeErr);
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

    /* ── Enhanced UI polish, real Settings logo, back navigation & live voice call ── */
    if (!document.getElementById('yemenEnhancedStyles') && document.head) {
      var styleEl = document.createElement('style');
      styleEl.id = 'yemenEnhancedStyles';
      styleEl.textContent = [
        '.yemen-settings-brand-card{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px;padding:26px 20px;margin-bottom:14px;border-radius:18px;border:1px solid var(--border);background:radial-gradient(circle at 50% 0%,rgba(30,58,138,.08),transparent 65%),var(--surface);text-align:center;}',
        'html[data-theme="dark"] .yemen-settings-brand-card{background:radial-gradient(circle at 50% 0%,rgba(245,158,11,.10),transparent 65%),var(--surface);}',
        '.yemen-settings-brand-card svg{max-width:210px;height:auto;display:block;}',
        '.yemen-settings-brand-sub{font-size:12.5px;color:var(--muted);font-weight:600;}',
        '.msg-row{animation:yemenFadeUp .18s ease-out;}',
        '@keyframes yemenFadeUp{from{opacity:.0;transform:translateY(4px);}to{opacity:1;transform:none;}}',
        'pre{direction:ltr;text-align:left;padding-top:30px !important;border-radius:12px !important;overflow-x:auto;}',
        '#composerShell{padding-bottom:max(10px,env(safe-area-inset-bottom));}',
        '.yemen-call-btn{color:var(--royal,#1E3A8A);}',
        '.yemen-call-overlay{position:fixed;inset:0;z-index:9999;display:none;flex-direction:column;align-items:center;justify-content:space-between;padding:max(28px,env(safe-area-inset-top)) 20px max(34px,env(safe-area-inset-bottom));background:radial-gradient(circle at 50% 30%,rgba(30,58,138,.36),rgba(9,16,32,.97) 68%);color:#f8fafc;backdrop-filter:blur(14px);}',
        '.yemen-call-overlay.open{display:flex;}',
        '.yemen-call-head{width:100%;max-width:520px;display:flex;align-items:center;justify-content:space-between;font-size:14px;font-weight:700;}',
        '.yemen-call-stage{display:flex;flex-direction:column;align-items:center;gap:22px;max-width:520px;width:100%;text-align:center;}',
        '.yemen-call-orb{width:148px;height:148px;border-radius:999px;border:2px solid rgba(255,255,255,.25);display:flex;align-items:center;justify-content:center;cursor:pointer;background:radial-gradient(circle at 35% 30%,#3b82f6,#1e3a8a 65%,#0f172a);box-shadow:0 0 42px rgba(59,130,246,.45);transition:transform .2s ease,box-shadow .25s ease;}',
        '.yemen-call-orb[data-state="listening"]{background:radial-gradient(circle at 35% 30%,#10b981,#0f766e 68%,#064e3b);box-shadow:0 0 54px rgba(16,185,129,.55);animation:yemenPulse 1.6s ease-in-out infinite;}',
        '.yemen-call-orb[data-state="thinking"]{background:radial-gradient(circle at 35% 30%,#f59e0b,#d97706 68%,#78350f);box-shadow:0 0 52px rgba(245,158,11,.55);animation:yemenPulse 1.1s ease-in-out infinite;}',
        '.yemen-call-orb[data-state="speaking"]{background:radial-gradient(circle at 35% 30%,#60a5fa,#1d4ed8 68%,#1e3a8a);box-shadow:0 0 60px rgba(96,165,250,.65);animation:yemenSpeak .75s ease-in-out infinite;}',
        '.yemen-call-orb[data-state="muted"]{background:radial-gradient(circle at 35% 30%,#64748b,#334155 70%,#0f172a);box-shadow:none;}',
        '@keyframes yemenPulse{0%,100%{transform:scale(1);}50%{transform:scale(1.07);}}',
        '@keyframes yemenSpeak{0%,100%{transform:scale(1);}50%{transform:scale(1.12);}}',
        '.yemen-call-status{font-size:19px;font-weight:800;margin:0;}',
        '.yemen-call-caption{min-height:54px;max-height:140px;overflow-y:auto;width:100%;padding:12px 16px;border-radius:14px;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.12);font-size:14.5px;line-height:1.65;color:#e2e8f0;}',
        '.yemen-call-actions{display:flex;align-items:center;justify-content:center;gap:18px;width:100%;max-width:420px;}',
        '.yemen-call-circle{width:58px;height:58px;border-radius:999px;border:1px solid rgba(255,255,255,.22);background:rgba(255,255,255,.12);color:#fff;display:inline-flex;align-items:center;justify-content:center;cursor:pointer;transition:transform .15s ease,background .15s ease;}',
        '.yemen-call-circle:hover{transform:scale(1.06);background:rgba(255,255,255,.2);}',
        '.yemen-call-circle.is-end{background:#dc2626;border-color:#ef4444;width:66px;height:66px;}',
        '.yemen-call-circle.is-muted{background:#475569;}'
      ].join('');
      document.head.appendChild(styleEl);
    }

    /* ── 1. Real Official Yemen AI Logo prominently inside Settings ── */
    var renderSettingsBrandCard = function () {
      var container = document.querySelector('#settingsView .settings-container');
      if (!container || typeof renderYemenAILogo !== 'function') return;
      var card = document.getElementById('yemenSettingsBrandCard');
      if (!card) {
        card = document.createElement('div');
        card.id = 'yemenSettingsBrandCard';
        card.className = 'yemen-settings-brand-card';
        container.insertBefore(card, container.firstChild);
      }
      var isAr = typeof state === 'undefined' || state.lang !== 'en';
      card.innerHTML =
        renderYemenAILogo(200, 'full') +
        '<div class="yemen-settings-brand-sub">' +
        (isAr ? 'منصة اليمن للذكاء الاصطناعي • الشعار الرسمي' : 'Yemen AI Platform • Official Brand') +
        '</div>';
    };
    renderSettingsBrandCard();
    if (typeof MutationObserver !== 'undefined') {
      var themeObserver = new MutationObserver(renderSettingsBrandCard);
      themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme', 'lang'] });
    }

    /* ── 2. Back button & browser history always return to main screen ── */
    var voiceCallActive = false;
    var endVoiceCallRef = null;
    var pushReturnState = function (viewTag) {
      try {
        if (!history.state || history.state.yemenOverlay !== viewTag) {
          history.pushState({ yemenOverlay: viewTag }, '', location.pathname + location.search + location.hash);
        }
      } catch (_) {}
    };
    var goHomeMain = function () {
      if (voiceCallActive && typeof endVoiceCallRef === 'function') {
        endVoiceCallRef(true);
        return true;
      }
      var authModal = document.getElementById('authModal');
      if (authModal && authModal.classList.contains('open')) {
        authModal.classList.remove('open');
        return true;
      }
      var shell = document.getElementById('appShell');
      if (shell && shell.classList.contains('mobile-sidebar-open')) {
        shell.classList.remove('mobile-sidebar-open');
        return true;
      }
      if (typeof state !== 'undefined' && state.view === 'settings' && typeof navigateView === 'function') {
        navigateView('chat', true);
        return true;
      }
      return false;
    };
    window.addEventListener('popstate', function () {
      goHomeMain();
    });
    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape') {
        goHomeMain();
      }
    });
    var backBtnEl = document.getElementById('backFromSettingsBtn');
    if (backBtnEl) {
      backBtnEl.addEventListener('click', function () {
        if (typeof navigateView === 'function') navigateView('chat', true);
      });
    }
    var openSettingsEl = document.getElementById('openSettingsBtn');
    if (openSettingsEl) {
      openSettingsEl.addEventListener('click', function () {
        pushReturnState('settings');
      });
    }

    /* ── 3. Free Browser-Native Two-Way Live Voice Call Mode ── */
    var composerRight = document.querySelector('.composer-right');
    var micBtnEl = document.getElementById('micBtn');
    if (composerRight && !document.getElementById('liveVoiceCallBtn')) {
      var callBtn = document.createElement('button');
      callBtn.id = 'liveVoiceCallBtn';
      callBtn.type = 'button';
      callBtn.className = 'icon-btn yemen-call-btn';
      callBtn.title = (typeof state !== 'undefined' && state.lang === 'en') ? 'Live voice call' : 'محادثة صوتية مباشرة';
      callBtn.setAttribute('aria-label', callBtn.title);
      callBtn.innerHTML = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/></svg>';
      if (micBtnEl && micBtnEl.nextSibling) composerRight.insertBefore(callBtn, micBtnEl.nextSibling);
      else composerRight.appendChild(callBtn);

      var overlay = document.createElement('div');
      overlay.id = 'yemenVoiceCallOverlay';
      overlay.className = 'yemen-call-overlay';
      overlay.setAttribute('role', 'dialog');
      overlay.setAttribute('aria-modal', 'true');
      overlay.setAttribute('aria-label', 'المحادثة الصوتية المباشرة');
      overlay.innerHTML =
        '<div class="yemen-call-head">' +
          '<button id="yemenCallBackBtn" type="button" class="yemen-call-circle" style="width:42px;height:42px;" aria-label="رجوع"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/></svg></button>' +
          '<span id="yemenCallTitle">مكالمة صوتية • Yemen AI</span>' +
          '<span id="yemenCallTimer" style="direction:ltr;font-variant-numeric:tabular-nums;">00:00</span>' +
        '</div>' +
        '<div class="yemen-call-stage">' +
          '<button id="yemenCallOrb" type="button" class="yemen-call-orb" data-state="listening" aria-label="مقاطعة والتحدث">' +
            '<svg width="46" height="46" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round"><path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="23"/></svg>' +
          '</button>' +
          '<p id="yemenCallStatus" class="yemen-call-status">أستمع لك الآن...</p>' +
          '<div id="yemenCallCaption" class="yemen-call-caption">تحدث بحرية وسأجيبك بصوتي مباشرة.</div>' +
        '</div>' +
        '<div class="yemen-call-actions">' +
          '<button id="yemenCallMuteBtn" type="button" class="yemen-call-circle" aria-label="كتم الميكروفون" title="كتم الميكروفون"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/></svg></button>' +
          '<button id="yemenCallEndBtn" type="button" class="yemen-call-circle is-end" aria-label="إنهاء المكالمة" title="إنهاء المكالمة"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M10.68 13.31a16 16 0 0 0 3.41 2.6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7 2 2 0 0 1 1.72 2v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.42 19.42 0 0 1-3.33-2.67m-2.67-3.34a19.79 19.79 0 0 1-3.07-8.63A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91"/><line x1="23" y1="1" x2="1" y2="23"/></svg></button>' +
        '</div>';
      document.body.appendChild(overlay);

      var callOrb = document.getElementById('yemenCallOrb');
      var callStatus = document.getElementById('yemenCallStatus');
      var callCaption = document.getElementById('yemenCallCaption');
      var callTimer = document.getElementById('yemenCallTimer');
      var callMuteBtn = document.getElementById('yemenCallMuteBtn');
      var callEndBtn = document.getElementById('yemenCallEndBtn');
      var callBackBtn = document.getElementById('yemenCallBackBtn');

      var recognition = null;
      var callMuted = false;
      var callBusy = false;
      var callTimerId = null;
      var callSeconds = 0;
      var silenceTimer = null;
      var finalBuffer = '';

      var setCallState = function (mode, label, captionText) {
        callOrb.dataset.state = mode;
        callStatus.textContent = label;
        if (typeof captionText === 'string') callCaption.textContent = captionText;
      };

      var cleanSpeechText = function (text) {
        return String(text || '')
          .replace(/```[\s\S]*?```/g, ' (مقطع برمجي معروض في المحادثة) ')
          .replace(/[*_#`>~\[\]]+/g, ' ')
          .replace(/https?:\/\/\S+/g, '')
          .replace(/\s+/g, ' ')
          .trim()
          .slice(0, 700);
      };

      var stopListening = function () {
        if (silenceTimer) { clearTimeout(silenceTimer); silenceTimer = null; }
        if (recognition) {
          try { recognition.onend = null; recognition.stop(); } catch (_) {}
          recognition = null;
        }
      };

      var speakAndContinue = function (replyText) {
        if (!voiceCallActive) return;
        var isAr = typeof state === 'undefined' || state.lang !== 'en';
        if (typeof window.speechSynthesis === 'undefined') {
          setCallState('listening', isAr ? 'أستمع لك الآن...' : 'Listening...', replyText);
          startListening();
          return;
        }
        try { window.speechSynthesis.cancel(); } catch (_) {}
        var spoken = cleanSpeechText(replyText);
        if (!spoken) { startListening(); return; }
        setCallState('speaking', isAr ? 'أتحدث معك... (اضغط للمقاطعة)' : 'Speaking... (tap to interrupt)', replyText);
        var utter = new SpeechSynthesisUtterance(spoken);
        utter.lang = isAr ? 'ar-SA' : 'en-US';
        utter.rate = 1.02;
        var voices = window.speechSynthesis.getVoices ? window.speechSynthesis.getVoices() : [];
        var match = voices.find(function (v) { return String(v.lang || '').toLowerCase().indexOf(isAr ? 'ar' : 'en') === 0; });
        if (match) utter.voice = match;
        utter.onend = function () {
          callBusy = false;
          if (voiceCallActive && !callMuted) startListening();
        };
        utter.onerror = function () {
          callBusy = false;
          if (voiceCallActive && !callMuted) startListening();
        };
        window.speechSynthesis.speak(utter);
      };

      var submitVoiceTurn = async function (spokenPrompt) {
        var cleaned = String(spokenPrompt || '').trim();
        if (!cleaned || !voiceCallActive) return;
        stopListening();
        callBusy = true;
        var isAr = typeof state === 'undefined' || state.lang !== 'en';
        setCallState('thinking', isAr ? 'جارٍ التفكير...' : 'Thinking...', cleaned);

        var chatId = (typeof state !== 'undefined' && state.activeChatId) ? state.activeChatId : ('voice-' + Date.now());
        var payload = JSON.stringify({
          message: cleaned,
          session_id: String(chatId).replace(/[^A-Za-z0-9_.:-]/g, '-').slice(0, 120),
          retrieval_mode: 'automatic',
          ai_mode: 'fast'
        });

        try {
          var result;
          try {
            result = await apiRequest('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: payload });
          } catch (err) {
            if (err && err.status === 401) {
              await recoverExpiredSession();
              result = await apiRequest('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: payload });
            } else {
              throw err;
            }
          }
          var answer = result && result.reply ? String(result.reply) : (isAr ? 'لم أتلق إجابة.' : 'No reply received.');
          if (typeof state !== 'undefined') {
            var conv = state.conversations.find(function (c) { return c.id === state.activeChatId; });
            if (!conv) {
              conv = { id: chatId, title: cleaned.slice(0, 42), mode: 'flash', isDemo: false, pinned: false, messages: [], updatedAt: new Date().toISOString() };
              state.conversations.unshift(conv);
              state.activeChatId = conv.id;
            }
            conv.messages.push({ id: 'vu-' + Date.now(), role: 'user', content: cleaned });
            conv.messages.push({ id: 'va-' + Date.now(), role: 'assistant', content: answer, engine: 'Yemen AI' });
            saveState();
            renderMessages();
          }
          speakAndContinue(answer);
        } catch (err) {
          callBusy = false;
          setCallState('listening', isAr ? 'تعذر الرد، حاول التحدث مجدداً' : 'Could not reply, please speak again', String(err && err.message ? err.message : err));
          if (voiceCallActive && !callMuted) setTimeout(startListening, 1200);
        }
      };

      var mergeCallTranscript = function (segments) {
        if (typeof mergeVoiceTranscriptSegments === 'function') {
          return mergeVoiceTranscriptSegments(segments);
        }
        var out = '';
        var outWords = [];
        var norm = function (s) { return String(s || '').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim().split(/\s+/).filter(Boolean); };
        segments.forEach(function (seg) {
          var clean = String(seg || '').trim();
          var nw = norm(clean);
          if (!clean || !nw.length) return;
          if (!outWords.length) { out = clean; outWords = nw; return; }
          if (nw.length >= outWords.length && outWords.every(function (w, idx) { return w === nw[idx]; })) {
            out = clean; outWords = nw; return;
          }
          if (nw.length <= outWords.length) {
            for (var s = 0; s <= outWords.length - nw.length; s++) {
              if (nw.every(function (w, idx) { return outWords[s + idx] === w; })) return;
            }
          }
          var ov = Math.min(outWords.length, nw.length);
          while (ov > 0 && !outWords.slice(-ov).every(function (w, idx) { return w === nw[idx]; })) ov--;
          var rest = clean.split(/\s+/).slice(ov).join(' ');
          if (rest) { out = out + ' ' + rest; outWords = outWords.concat(nw.slice(ov)); }
        });
        return out.trim();
      };

      var langAttempt = 0;
      var turnSubmitted = false;
      var callErrorMap = function (code, isAr) {
        var ar = {
          'not-allowed': 'لم يُسمح بالوصول إلى الميكروفون. فعّل إذن الميكروفون من إعدادات المتصفح ثم اضغط الكرة للمحاولة.',
          'service-not-allowed': 'خدمة التعرف الصوتي محظورة في هذا المتصفح. جرّب Chrome أو Edge.',
          'audio-capture': 'تعذر العثور على ميكروفون متاح. تحقق من جهاز الصوت ثم اضغط الكرة للمحاولة.',
          'network': 'انقطع الاتصال بخدمة التعرف الصوتي. تحقق من الإنترنت ثم اضغط الكرة للمحاولة.',
          'language-not-supported': 'اللغة غير مدعومة على هذا الجهاز؛ جارٍ تجربة لغة عربية عامة...'
        };
        var en = {
          'not-allowed': 'Microphone permission denied. Allow mic access in browser settings and tap the orb.',
          'service-not-allowed': 'Speech recognition is blocked in this browser. Try Chrome or Edge.',
          'audio-capture': 'No available microphone detected. Check your audio input and tap the orb.',
          'network': 'Speech recognition network error. Check your connection and tap the orb.',
          'language-not-supported': 'Selected locale unsupported; trying generic Arabic...'
        };
        return (isAr ? ar : en)[code] || (isAr ? 'تعذر التقاط الصوت (' + code + '). اضغط الكرة للمحاولة.' : 'Voice error (' + code + '). Tap the orb to retry.');
      };

      var startListening = function () {
        if (!voiceCallActive || callMuted || callBusy) return;
        var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
        var isAr = typeof state === 'undefined' || state.lang !== 'en';
        if (!SR) {
          setCallState('muted', isAr ? 'المتصفح لا يدعم المكالمة المباشرة' : 'Unsupported browser', isAr ? 'استخدم Google Chrome أو Microsoft Edge لتفعيل المحادثة الصوتية المباشرة.' : 'Use Google Chrome or Microsoft Edge for live voice calls.');
          return;
        }
        if (typeof stopVoiceEngine === 'function') {
          try { stopVoiceEngine(); } catch (_) {}
        }
        stopListening();
        finalBuffer = '';
        turnSubmitted = false;
        try {
          recognition = new SR();
          recognition.lang = isAr ? (langAttempt > 0 ? 'ar' : 'ar-SA') : 'en-US';
          recognition.interimResults = true;
          // Single-turn mode prevents Android Chrome from duplicating cumulative final segments.
          recognition.continuous = false;
          recognition.maxAlternatives = 1;
          var latestTranscript = '';

          recognition.onresult = function (event) {
            var segments = [];
            for (var i = 0; i < event.results.length; i++) {
              var seg = event.results[i] && event.results[i][0] ? event.results[i][0].transcript : '';
              if (seg) segments.push(seg);
            }
            latestTranscript = mergeCallTranscript(segments);
            if (latestTranscript) callCaption.textContent = latestTranscript;
            if (silenceTimer) clearTimeout(silenceTimer);
            if (latestTranscript) {
              silenceTimer = setTimeout(function () {
                if (latestTranscript && !turnSubmitted && voiceCallActive && !callMuted) {
                  turnSubmitted = true;
                  var textToSend = latestTranscript;
                  latestTranscript = '';
                  submitVoiceTurn(textToSend);
                }
              }, 1200);
            }
          };

          recognition.onerror = function (ev) {
            var code = ev && ev.error ? ev.error : 'unknown';
            if (code === 'aborted' || code === 'no-speech') return;
            if (code === 'language-not-supported' && isAr && langAttempt === 0) {
              langAttempt = 1;
              setCallState('thinking', isAr ? 'جارٍ ضبط اللغة...' : 'Adjusting language...', callErrorMap(code, isAr));
              setTimeout(startListening, 350);
              return;
            }
            setCallState('muted', isAr ? 'تعذر الاتصال الصوتي' : 'Voice connection issue', callErrorMap(code, isAr));
            callBusy = true;
          };

          recognition.onend = function () {
            recognition = null;
            if (silenceTimer) { clearTimeout(silenceTimer); silenceTimer = null; }
            if (!voiceCallActive || callMuted || callBusy) return;
            if (latestTranscript && !turnSubmitted) {
              turnSubmitted = true;
              var sendNow = latestTranscript;
              latestTranscript = '';
              submitVoiceTurn(sendNow);
              return;
            }
            setTimeout(startListening, 350);
          };

          setCallState('listening', isAr ? 'أستمع لك الآن...' : 'Listening...');
          recognition.start();
        } catch (err) {
          callBusy = true;
          setCallState('muted', isAr ? 'تعذر تشغيل الميكروفون' : 'Could not start microphone', isAr ? 'أغلق أي تسجيل صوتي آخر ثم اضغط الكرة لإعادة المحاولة.' : 'Close any other recording and tap the orb to retry.');
        }
      };

      var endVoiceCall = function () {
        voiceCallActive = false;
        callBusy = false;
        callMuted = false;
        langAttempt = 0;
        turnSubmitted = false;
        stopListening();
        if (callTimerId) { clearInterval(callTimerId); callTimerId = null; }
        try { if (window.speechSynthesis) window.speechSynthesis.cancel(); } catch (_) {}
        overlay.classList.remove('open');
        callMuteBtn.classList.remove('is-muted');
      };
      endVoiceCallRef = endVoiceCall;

      callBtn.addEventListener('click', async function () {
        var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
        var isAr = typeof state === 'undefined' || state.lang !== 'en';
        if (!window.isSecureContext) {
          if (typeof showToast === 'function') showToast(isAr ? 'المكالمة الصوتية تتطلب فتح الموقع عبر HTTPS.' : 'Voice call requires HTTPS.', 'error');
          return;
        }
        if (typeof stopVoiceEngine === 'function') {
          try { stopVoiceEngine(); } catch (_) {}
        }
        // Unlock TTS inside the user gesture for mobile browsers.
        try {
          if (window.speechSynthesis && typeof SpeechSynthesisUtterance !== 'undefined') {
            window.speechSynthesis.cancel();
            var unlock = new SpeechSynthesisUtterance('');
            unlock.volume = 0;
            window.speechSynthesis.speak(unlock);
          }
        } catch (_) {}

        voiceCallActive = true;
        callMuted = false;
        callBusy = false;
        langAttempt = 0;
        callSeconds = 0;
        callTimer.textContent = '00:00';
        overlay.classList.add('open');
        pushReturnState('voice-call');
        if (callTimerId) clearInterval(callTimerId);
        callTimerId = setInterval(function () {
          callSeconds += 1;
          var m = String(Math.floor(callSeconds / 60)).padStart(2, '0');
          var s = String(callSeconds % 60).padStart(2, '0');
          callTimer.textContent = m + ':' + s;
        }, 1000);

        if (!SR) {
          setCallState('muted', isAr ? 'المتصفح لا يدعم المكالمة المباشرة' : 'Unsupported browser', isAr ? 'افتح المنصة في Google Chrome أو Microsoft Edge للاستفادة من المكالمة الصوتية المباشرة.' : 'Open in Chrome or Edge for live voice calls.');
          return;
        }
        if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
          setCallState('thinking', isAr ? 'جارٍ طلب إذن الميكروفون...' : 'Requesting microphone...');
          try {
            var preflight = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
            preflight.getTracks().forEach(function (t) { try { t.stop(); } catch (_) {} });
          } catch (permErr) {
            callBusy = true;
            setCallState('muted', isAr ? 'مطلوب إذن الميكروفون' : 'Microphone permission required', callErrorMap('not-allowed', isAr));
            return;
          }
        }
        if (!voiceCallActive) return;
        callCaption.textContent = isAr ? 'تحدث بحرية وسأجيبك بصوتي مباشرة.' : 'Speak freely and I will reply aloud.';
        startListening();
      });

      callOrb.addEventListener('click', function () {
        if (!voiceCallActive) return;
        try { if (window.speechSynthesis) window.speechSynthesis.cancel(); } catch (_) {}
        callBusy = false;
        callMuted = false;
        turnSubmitted = false;
        callMuteBtn.classList.remove('is-muted');
        startListening();
      });

      callMuteBtn.addEventListener('click', function () {
        callMuted = !callMuted;
        callMuteBtn.classList.toggle('is-muted', callMuted);
        var isAr = typeof state === 'undefined' || state.lang !== 'en';
        if (callMuted) {
          stopListening();
          setCallState('muted', isAr ? 'الميكروفون مكتوم' : 'Microphone muted');
        } else {
          callBusy = false;
          startListening();
        }
      });

      callEndBtn.addEventListener('click', endVoiceCall);
      callBackBtn.addEventListener('click', endVoiceCall);
    }

    /* ── 4. Optional Per-User Google Drive (appDataFolder) Storage ── */
    var driveConnected = false;
    var buildDrivePayload = function (pruneServer) {
      var conversations = (typeof state !== 'undefined' && Array.isArray(state.conversations))
        ? state.conversations.filter(function (c) { return !c.isDemo; }).slice(0, 200)
        : [];
      var preferences = (typeof state !== 'undefined')
        ? { lang: state.lang, theme: state.theme, mode: state.defaultMode || state.mode }
        : {};
      return {
        conversations: conversations,
        preferences: preferences,
        prune_server_sessions: pruneServer !== false
      };
    };

    var syncToGoogleDrive = async function (silent) {
      if (!driveConnected) return false;
      var isAr = typeof state === 'undefined' || state.lang !== 'en';
      try {
        var res = await apiRequest('/api/drive/workspace', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(buildDrivePayload(true))
        });
        if (!silent && typeof showToast === 'function') {
          showToast(isAr ? 'تم حفظ محادثاتك في Google Drive الخاص بك وتخفيف الخادم.' : 'Saved to your Google Drive and pruned server copy.');
        }
        return !!res;
      } catch (err) {
        if (!silent && typeof showToast === 'function') {
          showToast(String(err && err.message ? err.message : err), 'error');
        }
        return false;
      }
    };

    var restoreFromGoogleDrive = async function () {
      var isAr = typeof state === 'undefined' || state.lang !== 'en';
      try {
        var res = await apiRequest('/api/drive/workspace');
        if (!res || !res.found || !res.workspace) {
          if (typeof showToast === 'function') showToast(isAr ? 'لا توجد نسخة محفوظة في Google Drive بعد.' : 'No backup found in Google Drive yet.');
          return;
        }
        var ws = res.workspace;
        if (typeof state !== 'undefined' && Array.isArray(ws.conversations)) {
          state.conversations = ws.conversations;
          state.activeChatId = state.conversations.length ? state.conversations[0].id : null;
          saveState();
          renderSidebar();
          renderMainView();
        }
        if (typeof showToast === 'function') showToast(isAr ? 'تمت استعادة محادثاتك من Google Drive.' : 'Restored conversations from Google Drive.');
      } catch (err) {
        if (typeof showToast === 'function') showToast(String(err && err.message ? err.message : err), 'error');
      }
    };

    var initGoogleDriveCard = function () {
      var container = document.querySelector('#settingsView .settings-container');
      if (!container || document.getElementById('yemenDriveCard')) return;
      var card = document.createElement('div');
      card.id = 'yemenDriveCard';
      card.className = 'settings-card';
      card.innerHTML =
        '<div class="settings-card-title" id="yemenDriveTitle">التخزين الشخصي عبر Google Drive</div>' +
        '<p id="yemenDriveStatus" class="setting-desc">جارٍ التحقق من حالة الربط...</p>' +
        '<div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:8px;">' +
          '<button id="yemenDriveSaveBtn" type="button" class="btn-secondary" disabled>حفظ في Google Drive</button>' +
          '<button id="yemenDriveRestoreBtn" type="button" class="btn-secondary" disabled>استعادة من Google Drive</button>' +
        '</div>';
      var brandCard = document.getElementById('yemenSettingsBrandCard');
      if (brandCard && brandCard.nextSibling) container.insertBefore(card, brandCard.nextSibling);
      else container.appendChild(card);

      var statusEl = document.getElementById('yemenDriveStatus');
      var saveBtn = document.getElementById('yemenDriveSaveBtn');
      var restoreBtn = document.getElementById('yemenDriveRestoreBtn');
      saveBtn.addEventListener('click', function () { syncToGoogleDrive(false); });
      restoreBtn.addEventListener('click', restoreFromGoogleDrive);

      apiRequest('/api/drive/status').then(function (data) {
        var isAr = typeof state === 'undefined' || state.lang !== 'en';
        if (!data || !data.enabled) {
          statusEl.textContent = isAr
            ? 'ميزة حفظ المحادثات على Google Drive جاهزة في النظام؛ لتفعيلها شغّل GOOGLE_DRIVE_SYNC_ENABLED في إعدادات الخادم بعد تفعيل Google Drive API.'
            : 'Google Drive sync is ready; enable GOOGLE_DRIVE_SYNC_ENABLED after activating Google Drive API.';
          return;
        }
        if (!data.connected) {
          statusEl.textContent = isAr
            ? 'سجّل الدخول بحساب Google لحفظ محادثاتك في مساحة التطبيق الخاصة بك داخل Google Drive دون إثقال قاعدة البيانات.'
            : 'Sign in with Google to store conversations in your own private Drive app folder.';
          return;
        }
        driveConnected = true;
        saveBtn.disabled = false;
        restoreBtn.disabled = false;
        statusEl.textContent = isAr
          ? 'متصل: تُحفظ محادثاتك في مجلد التطبيق الخاص داخل Google Drive التابع لك، وتُخفّف نسخة الخادم تلقائياً.'
          : 'Connected: conversations sync to your private Google Drive appDataFolder and prune server copies.';
      }).catch(function () {
        statusEl.textContent = 'سجّل الدخول بحساب Google لتفعيل التخزين الشخصي في Google Drive.';
      });
    };
    initGoogleDriveCard();
    var driveAutoSyncTimer = null;
    window.__yemenDriveAutoSync = function () {
      if (!driveConnected) return;
      if (driveAutoSyncTimer) clearTimeout(driveAutoSyncTimer);
      driveAutoSyncTimer = setTimeout(function () { syncToGoogleDrive(true); }, 3500);
    };

    /* ── 5. Safe inline rendering for allowlisted Wikimedia images & OSM maps ── */
    var enhanceRichMedia = function () {
      var contents = document.querySelectorAll('.msg-content');
      contents.forEach(function (container) {
        var text = container.textContent || '';
        if (
          text.indexOf('upload.wikimedia.org') === -1 &&
          text.indexOf('thumb.wikimedia.org') === -1 &&
          text.indexOf('openstreetmap.org/export/embed.html') === -1
        ) {
          return;
        }

        var walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT, null);
        var textNodes = [];
        var node;
        while ((node = walker.nextNode())) {
          var v = node.nodeValue || '';
          if (v.indexOf('![') !== -1 || v.indexOf('openstreetmap.org/export/embed.html') !== -1) {
            textNodes.push(node);
          }
        }
        textNodes.forEach(function (tn) {
          var val = tn.nodeValue || '';
          var imgMatch = val.match(/!\[([^\]]{0,160})\]\((https:\/\/(?:upload|thumb)\.wikimedia\.org\/[^\s)]+)\)/);
          if (imgMatch && tn.parentNode) {
            var wrap = document.createElement('div');
            wrap.style.cssText = 'margin:10px 0;border-radius:14px;overflow:hidden;border:1px solid var(--border);background:var(--surface);max-width:440px;';
            var a = document.createElement('a');
            a.href = imgMatch[2];
            a.target = '_blank';
            a.rel = 'noopener noreferrer';
            var img = document.createElement('img');
            img.src = imgMatch[2];
            img.alt = imgMatch[1] || 'Image';
            img.loading = 'lazy';
            img.referrerPolicy = 'no-referrer';
            img.style.cssText = 'width:100%;max-height:300px;object-fit:cover;display:block;';
            a.appendChild(img);
            wrap.appendChild(a);
            if (imgMatch[1]) {
              var cap = document.createElement('div');
              cap.textContent = imgMatch[1];
              cap.style.cssText = 'padding:6px 10px;font-size:12px;color:var(--muted);';
              wrap.appendChild(cap);
            }
            tn.parentNode.replaceChild(wrap, tn);
            return;
          }
          var mapMatch = val.match(/(https:\/\/www\.openstreetmap\.org\/export\/embed\.html\?[^\s)]+)/);
          if (mapMatch && tn.parentNode) {
            var frameWrap = document.createElement('div');
            frameWrap.style.cssText = 'margin:10px 0;border-radius:14px;overflow:hidden;border:1px solid var(--border);background:var(--surface);max-width:520px;';
            var iframe = document.createElement('iframe');
            iframe.src = mapMatch[1];
            iframe.title = 'Interactive Map';
            iframe.loading = 'lazy';
            iframe.referrerPolicy = 'no-referrer';
            iframe.setAttribute('sandbox', 'allow-scripts allow-same-origin');
            iframe.style.cssText = 'width:100%;height:260px;border:0;display:block;';
            frameWrap.appendChild(iframe);
            tn.parentNode.replaceChild(frameWrap, tn);
          }
        });

        // Also handle cases where markdown renderer turned the embed URL into an <a> link.
        container.querySelectorAll('a[href^="https://www.openstreetmap.org/export/embed.html"]').forEach(function (link) {
          if (link.dataset.yemenMapUpgraded === '1') return;
          link.dataset.yemenMapUpgraded = '1';
          var href = link.getAttribute('href') || '';
          var frameWrap = document.createElement('div');
          frameWrap.style.cssText = 'margin:10px 0;border-radius:14px;overflow:hidden;border:1px solid var(--border);background:var(--surface);max-width:520px;';
          var iframe = document.createElement('iframe');
          iframe.src = href;
          iframe.title = 'Interactive Map';
          iframe.loading = 'lazy';
          iframe.referrerPolicy = 'no-referrer';
          iframe.setAttribute('sandbox', 'allow-scripts allow-same-origin');
          iframe.style.cssText = 'width:100%;height:260px;border:0;display:block;';
          frameWrap.appendChild(iframe);
          link.parentNode.insertBefore(frameWrap, link.nextSibling);
        });

        // Also handle cases where markdown renderer turned ![title](url) into "!<a href=...>title</a>".
        container.querySelectorAll('a[href^="https://upload.wikimedia.org/"], a[href^="https://thumb.wikimedia.org/"]').forEach(function (link) {
          if (link.dataset.yemenImgUpgraded === '1') return;
          var prev = link.previousSibling;
          if (!prev || prev.nodeType !== 3 || !/!\s*$/.test(prev.nodeValue || '')) return;
          link.dataset.yemenImgUpgraded = '1';
          var href = link.getAttribute('href') || '';
          var altText = link.textContent || 'Image';
          var wrap = document.createElement('div');
          wrap.style.cssText = 'margin:10px 0;border-radius:14px;overflow:hidden;border:1px solid var(--border);background:var(--surface);max-width:440px;';
          var a = document.createElement('a');
          a.href = href;
          a.target = '_blank';
          a.rel = 'noopener noreferrer';
          var img = document.createElement('img');
          img.src = href;
          img.alt = altText;
          img.loading = 'lazy';
          img.referrerPolicy = 'no-referrer';
          img.style.cssText = 'width:100%;max-height:300px;object-fit:cover;display:block;';
          a.appendChild(img);
          wrap.appendChild(a);
          if (altText) {
            var cap = document.createElement('div');
            cap.textContent = altText;
            cap.style.cssText = 'padding:6px 10px;font-size:12px;color:var(--muted);';
            wrap.appendChild(cap);
          }
          prev.nodeValue = (prev.nodeValue || '').replace(/!\s*$/, '');
          link.parentNode.replaceChild(wrap, link);
        });
      });
    };
    if (typeof MutationObserver !== 'undefined' && document.body) {
      var mediaScheduled = false;
      var mediaObserver = new MutationObserver(function () {
        if (mediaScheduled) return;
        mediaScheduled = true;
        var run = function () { mediaScheduled = false; enhanceRichMedia(); };
        if (typeof requestAnimationFrame === 'function') requestAnimationFrame(run);
        else setTimeout(run, 24);
      });
      mediaObserver.observe(document.body, { childList: true, subtree: true });
      enhanceRichMedia();
    }
  }

  /* =====================================================================
   * Web App Auto-Update Button & Release Watcher
   * Checks /api/health build_id + Service Worker updates automatically,
   * highlights #yemenAppUpdateBtn, and safely refreshes caches & page
   * without touching cookies or conversation storage.
   * ===================================================================== */
  (function installYemenAppUpdater() {
    var updateBtn = document.getElementById('yemenAppUpdateBtn');
    if (!updateBtn) return;

    var baselineBuildId = null;
    var baselineVersion = null;
    var updateAvailable = false;
    var waitingWorker = null;
    var swRegistration = null;
    var checking = false;
    var reloadingForUpdate = false;
    var toastDismissed = false;
    var lastCheckAt = 0;
    var lastFocusBeforeToast = null;

    var isArLang = function () {
      return (typeof state !== 'undefined' && state.lang) ? state.lang === 'ar' : (document.documentElement.lang !== 'en');
    };

    var ensureToastUI = function () {
      var region = document.getElementById('yemenUpdateRegion');
      if (!region) {
        region = document.createElement('div');
        region.id = 'yemenUpdateRegion';
        region.setAttribute('role', 'region');
        region.setAttribute('aria-label', isArLang() ? 'تحديثات التطبيق' : 'App updates');
        document.body.appendChild(region);
      }
      var live = document.getElementById('yemenUpdateLive');
      if (!live) {
        live = document.createElement('div');
        live.id = 'yemenUpdateLive';
        live.className = 'yemen-update-sr';
        live.setAttribute('aria-live', 'polite');
        region.appendChild(live);
      }
      var toast = document.getElementById('yemenUpdateToast');
      if (!toast) {
        toast = document.createElement('div');
        toast.id = 'yemenUpdateToast';
        toast.className = 'yemen-update-toast';
        toast.setAttribute('popover', 'manual');
        toast.setAttribute('role', 'status');
        var body = document.createElement('div');
        body.className = 'yemen-update-toast-body';
        var title = document.createElement('div');
        title.id = 'yemenUpdateToastTitle';
        title.className = 'yemen-update-toast-title';
        var actions = document.createElement('div');
        actions.className = 'yemen-update-toast-actions';
        var applyBtn = document.createElement('button');
        applyBtn.type = 'button';
        applyBtn.id = 'yemenUpdateApplyBtn';
        applyBtn.className = 'yemen-update-primary';
        applyBtn.addEventListener('click', function () { applyWebAppUpdate(); });
        var closeBtn = document.createElement('button');
        closeBtn.type = 'button';
        closeBtn.id = 'yemenUpdateDismissBtn';
        closeBtn.className = 'yemen-update-dismiss';
        closeBtn.setAttribute('popovertarget', 'yemenUpdateToast');
        closeBtn.setAttribute('popovertargetaction', 'hide');
        closeBtn.addEventListener('click', function () {
          toastDismissed = true;
          var focusWasInside = toast.contains(document.activeElement);
          hideUpdateToast();
          if (focusWasInside) {
            var target = (lastFocusBeforeToast && document.contains(lastFocusBeforeToast)) ? lastFocusBeforeToast : updateBtn;
            try { target.focus(); } catch (_) {}
          }
        });
        actions.appendChild(applyBtn);
        actions.appendChild(closeBtn);
        body.appendChild(title);
        body.appendChild(actions);
        toast.appendChild(body);
        region.appendChild(toast);
      }
      return { region: region, live: live, toast: toast };
    };

    var announceUpdate = function (text, hasActions) {
      var fullText = hasActions ? (text + (isArLang() ? ' — توجد إجراءات متاحة' : ' — Actions available')) : text;
      if (typeof document.ariaNotify === 'function') {
        try { document.ariaNotify(fullText); return; } catch (_) {}
      }
      var ui = ensureToastUI();
      ui.live.textContent = '';
      setTimeout(function () { ui.live.textContent = fullText; }, 50);
    };

    var isModalOrCallOpen = function () {
      var voiceOverlay = document.getElementById('yemenVoiceCallOverlay');
      if (voiceOverlay && voiceOverlay.style.display && voiceOverlay.style.display !== 'none' && !voiceOverlay.hidden) return true;
      var modal = document.querySelector('dialog[open], .modal-backdrop.open, .modal.open, #authModal.open');
      return !!modal;
    };

    var showUpdateToast = function (msg) {
      if (toastDismissed || isModalOrCallOpen()) return;
      var ui = ensureToastUI();
      var titleEl = document.getElementById('yemenUpdateToastTitle');
      var applyBtn = document.getElementById('yemenUpdateApplyBtn');
      var closeBtn = document.getElementById('yemenUpdateDismissBtn');
      if (titleEl) titleEl.textContent = msg;
      if (applyBtn) applyBtn.textContent = isArLang() ? 'تحديث الآن' : 'Update now';
      if (closeBtn) closeBtn.textContent = isArLang() ? 'لاحقاً' : 'Later';
      lastFocusBeforeToast = document.activeElement;
      if (typeof ui.toast.showPopover === 'function' && Object.hasOwn(HTMLElement.prototype, 'popover')) {
        try {
          if (!ui.toast.matches(':popover-open')) ui.toast.showPopover();
        } catch (_) {
          ui.toast.classList.add('is-fallback-open');
        }
      } else {
        ui.toast.classList.add('is-fallback-open');
      }
      announceUpdate(msg, true);
    };

    var hideUpdateToast = function () {
      var toast = document.getElementById('yemenUpdateToast');
      if (!toast) return;
      if (typeof toast.hidePopover === 'function' && Object.hasOwn(HTMLElement.prototype, 'popover')) {
        try {
          if (toast.matches(':popover-open')) toast.hidePopover();
        } catch (_) {}
      }
      toast.classList.remove('is-fallback-open');
    };

    var syncButtonUI = function () {
      var ar = isArLang();
      var labelEl = updateBtn.querySelector('.update-label');
      if (checking) {
        updateBtn.classList.add('is-checking');
        updateBtn.setAttribute('aria-busy', 'true');
        if (labelEl) labelEl.textContent = ar ? 'جارٍ الفحص...' : 'Checking...';
        return;
      }
      updateBtn.classList.remove('is-checking');
      updateBtn.setAttribute('aria-busy', 'false');
      if (updateAvailable) {
        updateBtn.classList.add('has-update');
        updateBtn.title = ar ? 'يتوفر تحديث جديد — اضغط للتحديث الآن' : 'New update available — click to update now';
        updateBtn.setAttribute('aria-label', updateBtn.title);
        if (labelEl) labelEl.textContent = ar ? 'تحديث متاح' : 'Update ready';
      } else {
        updateBtn.classList.remove('has-update');
        updateBtn.title = ar ? 'التحقق من تحديثات التطبيق' : 'Check for app updates';
        updateBtn.setAttribute('aria-label', updateBtn.title);
        if (labelEl) labelEl.textContent = ar ? 'تحديث' : 'Update';
      }
    };

    var markUpdateAvailable = function (newVersion) {
      updateAvailable = true;
      syncButtonUI();
      var ar = isArLang();
      var msg = newVersion
        ? (ar ? ('يتوفر تحديث جديد لـ Yemen AI (إصدار ' + newVersion + ').') : ('A new Yemen AI update is ready (v' + newVersion + ').'))
        : (ar ? 'يتوفر تحديث جديد لـ Yemen AI.' : 'A new Yemen AI update is ready.');
      showUpdateToast(msg);
    };

    var clearAppCaches = async function () {
      try {
        if ('caches' in window && typeof caches.keys === 'function') {
          var keys = await caches.keys();
          await Promise.all(
            keys.filter(function (k) { return k.indexOf('yemen-ai-pwa-') === 0; }).map(function (k) { return caches.delete(k); })
          );
        }
      } catch (_) {}
    };

    var applyWebAppUpdate = async function () {
      if (reloadingForUpdate) return;
      reloadingForUpdate = true;
      checking = true;
      syncButtonUI();
      hideUpdateToast();
      if (typeof showToast === 'function') {
        showToast(isArLang() ? 'جارٍ تطبيق التحديث وإعادة التحميل...' : 'Applying update and reloading...');
      }
      await clearAppCaches();
      if (waitingWorker) {
        try { waitingWorker.postMessage({ type: 'SKIP_WAITING' }); } catch (_) {}
      } else if (swRegistration && swRegistration.active) {
        try { swRegistration.active.postMessage({ type: 'CLEAR_PWA_CACHES' }); } catch (_) {}
      }
      setTimeout(function () {
        var url = new URL(window.location.href);
        url.searchParams.set('_u', String(Date.now()));
        window.location.replace(url.toString());
      }, 350);
    };

    var cleanUpdateQueryParam = function () {
      try {
        var url = new URL(window.location.href);
        if (url.searchParams.has('_u')) {
          url.searchParams.delete('_u');
          window.history.replaceState(window.history.state, '', url.pathname + url.search + url.hash);
        }
      } catch (_) {}
    };

    var checkForUpdates = async function (manual) {
      if (checking) return false;
      var now = Date.now();
      if (!manual && now - lastCheckAt < 30000) return false;
      lastCheckAt = now;
      if (manual) {
        checking = true;
        syncButtonUI();
      }
      var foundUpdate = false;
      var detectedVersion = '';
      try {
        var resp = await fetch('/api/health?_=' + now, { cache: 'no-store', credentials: 'same-origin' });
        if (resp.ok) {
          var data = await resp.json();
          var serverBuild = String(data.build_id || '').trim();
          var serverVersion = String(data.version || '').trim();
          if (baselineBuildId === null && serverBuild) {
            baselineBuildId = serverBuild;
            baselineVersion = serverVersion;
          } else if ((serverBuild && serverBuild !== baselineBuildId) || (serverVersion && baselineVersion && serverVersion !== baselineVersion)) {
            foundUpdate = true;
            detectedVersion = serverVersion;
          }
        }
      } catch (_) {}

      if (swRegistration && typeof swRegistration.update === 'function') {
        try {
          await swRegistration.update();
          if (swRegistration.waiting && navigator.serviceWorker.controller) {
            waitingWorker = swRegistration.waiting;
            foundUpdate = true;
          }
        } catch (_) {}
      }

      checking = false;
      if (foundUpdate || updateAvailable) {
        markUpdateAvailable(detectedVersion);
        if (manual) {
          await applyWebAppUpdate();
        }
        return true;
      }
      syncButtonUI();
      if (manual && typeof showToast === 'function') {
        showToast(isArLang() ? 'أنت تعمل على أحدث إصدار من Yemen AI ✓' : 'You are on the latest version of Yemen AI ✓');
      }
      return false;
    };

    if ('serviceWorker' in navigator && window.isSecureContext) {
      navigator.serviceWorker.addEventListener('controllerchange', function () {
        if (updateAvailable && !reloadingForUpdate) {
          reloadingForUpdate = true;
          window.location.reload();
        }
      });
      navigator.serviceWorker.ready.then(function (reg) {
        swRegistration = reg;
        if (reg.waiting && navigator.serviceWorker.controller) {
          waitingWorker = reg.waiting;
          markUpdateAvailable('');
        }
        reg.addEventListener('updatefound', function () {
          var installing = reg.installing;
          if (!installing) return;
          installing.addEventListener('statechange', function () {
            if (installing.state === 'installed' && navigator.serviceWorker.controller) {
              waitingWorker = installing;
              markUpdateAvailable('');
            }
          });
        });
      }).catch(function () {});
    }

    updateBtn.addEventListener('click', function () {
      if (updateAvailable) {
        applyWebAppUpdate();
      } else {
        checkForUpdates(true);
      }
    });

    document.addEventListener('visibilitychange', function () {
      if (document.visibilityState === 'visible') {
        checkForUpdates(false);
      }
    });

    cleanUpdateQueryParam();
    syncButtonUI();
    setTimeout(function () { checkForUpdates(false); }, 1500);
    setInterval(function () {
      if (document.visibilityState === 'visible') checkForUpdates(false);
    }, 5 * 60 * 1000);
  })();

  // 4th Agent Option: Cybersecurity Lab Plan ($9.65 — Locked for non-subscribers)
  (function initCyberLabAgentOption() {
    var cyberStatus = {
      has_access: false,
      price_usd: 9.65,
      portal_url: '/cybersecurity',
      contact_email: 'm.gh.alaosimi@gmail.com'
    };

    function showCyberSubscribeModal() {
      var existing = document.getElementById('cyberLabSubModal');
      if (existing) { existing.remove(); }
      var isAr = typeof state === 'undefined' || state.lang !== 'en';
      var overlay = document.createElement('div');
      overlay.id = 'cyberLabSubModal';
      overlay.style.cssText = 'position:fixed;inset:0;z-index:9999;background:rgba(4,9,20,0.78);backdrop-filter:blur(6px);display:flex;align-items:center;justify-content:center;padding:16px;';
      overlay.innerHTML =
        '<div style="max-width:460px;width:100%;background:#0e1729;color:#e6eefb;border:1px solid rgba(34,211,238,0.3);border-radius:16px;padding:22px;box-shadow:0 20px 50px rgba(0,0,0,0.5);direction:' + (isAr ? 'rtl' : 'ltr') + ';font-family:inherit;">' +
          '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">' +
            '<strong style="font-size:1.08rem;color:#22d3ee;">🔒 ' + (isAr ? 'خطة المختبر — الأمن السيبراني' : 'Cyber Lab Plan — Cybersecurity') + '</strong>' +
            '<button type="button" id="closeCyberModalBtn" style="background:none;border:none;color:#93a7c6;font-size:1.25rem;cursor:pointer;">✕</button>' +
          '</div>' +
          '<div style="background:rgba(34,211,238,0.1);border:1px solid rgba(34,211,238,0.25);border-radius:12px;padding:12px 14px;margin-bottom:12px;">' +
            '<div style="font-size:1.35rem;font-weight:700;color:#10b981;">$9.65 <span style="font-size:0.85rem;color:#93a7c6;font-weight:400;">' + (isAr ? 'رسوم الاشتراك في خطة المختبر' : 'Lab Plan Subscription Fee') + '</span></div>' +
          '</div>' +
          '<p style="font-size:0.9rem;line-height:1.65;color:#cbd5e1;margin:0 0 12px;">' +
            (isAr
              ? 'هذا الوكيل المتخصص مقفل حالياً ومخصص لمشتركي تخصص الأمن السيبراني. يشمل: المرشد السيبراني بمصادر NVD CVE وMITRE ATT&CK وOWASP، مختبر العمليات الحقيقية (فحص الترويسات، تحليل السجلات، فحص JWT)، وتحديات CTF لتخريج متخصصين.'
              : 'This specialized Cybersecurity Lab agent is locked for subscribers. Includes: Cyber AI Mentor with NVD CVE / MITRE ATT&CK / OWASP, Real Security Workbench, and CTF Labs.') +
          '</p>' +
          '<div style="font-size:0.86rem;color:#93a7c6;margin-bottom:14px;">' +
            (isAr ? 'للاشتراك وتفعيل حسابك تواصل معنا عبر البريد:' : 'To subscribe and activate your account, contact:') +
            ' <strong style="color:#fff;">' + cyberStatus.contact_email + '</strong>' +
          '</div>' +
          '<div style="display:flex;gap:8px;flex-wrap:wrap;">' +
            '<a href="mailto:' + encodeURIComponent(cyberStatus.contact_email) + '?subject=' + encodeURIComponent('اشتراك خطة المختبر - الأمن السيبراني ($9.65)') + '" style="flex:1;text-align:center;background:linear-gradient(135deg,#0891b2,#0284c7);color:#fff;padding:10px 14px;border-radius:10px;text-decoration:none;font-weight:600;font-size:0.9rem;">' +
              (isAr ? 'تواصل للاشتراك الآن ↗' : 'Contact to Subscribe ↗') +
            '</a>' +
            '<button type="button" id="copyCyberEmailBtn" style="background:#132038;border:1px solid rgba(56,189,248,0.25);color:#e6eefb;padding:10px 14px;border-radius:10px;cursor:pointer;font-size:0.88rem;">' +
              (isAr ? 'نسخ البريد' : 'Copy Email') +
            '</button>' +
          '</div>' +
        '</div>';
      document.body.appendChild(overlay);
      overlay.addEventListener('click', function (ev) {
        if (ev.target === overlay || ev.target.id === 'closeCyberModalBtn') overlay.remove();
      });
      var copyBtn = document.getElementById('copyCyberEmailBtn');
      if (copyBtn) {
        copyBtn.addEventListener('click', function () {
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(cyberStatus.contact_email).then(function () {
              if (typeof showToast === 'function') showToast(isAr ? 'تم نسخ بريد التواصل' : 'Email copied', 'info');
            }).catch(function () {});
          }
        });
      }
    }

    function openCyberWorkspaceDrawer(tabKey) {
      var existing = document.getElementById('cyberWorkspaceDrawer');
      if (existing) existing.remove();
      var isAr = typeof state === 'undefined' || state.lang !== 'en';
      var base = cyberStatus.portal_url || '/cybersecurity';
      var targetUrl = tabKey ? (base + '#tab-' + encodeURIComponent(tabKey)) : base;
      var drawer = document.createElement('div');
      drawer.id = 'cyberWorkspaceDrawer';
      drawer.style.cssText = 'position:fixed;inset:0;z-index:9998;background:rgba(4,9,20,0.88);backdrop-filter:blur(8px);display:flex;flex-direction:column;padding:10px;gap:8px;direction:' + (isAr ? 'rtl' : 'ltr') + ';';
      var quickTabs = [
        { k: 'mentor', ar: '🤖 المرشد', en: '🤖 Mentor' },
        { k: 'workbench', ar: '🛠️ العمليات الحقيقية', en: '🛠️ Workbench' },
        { k: 'autonomous', ar: '🧠 الذكاء المستقل', en: '🧠 Autonomous' },
        { k: 'execution', ar: '⚙️ المختبرات المعزولة', en: '⚙️ Labs' },
        { k: 'academy', ar: '🎓 الأكاديمية', en: '🎓 Academy' },
        { k: 'settings', ar: '⚙️ الإعدادات', en: '⚙️ Settings' }
      ];
      drawer.innerHTML =
        '<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;background:#0e1729;border:1px solid rgba(34,211,238,0.28);border-radius:12px;padding:8px 12px;color:#e6eefb;">' +
          '<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">' +
            '<img src="/static/pwa/icons/yemen-ai-192.png" alt="Yemen AI" style="width:24px;height:24px;border-radius:6px;" onerror="this.style.display=\'none\'">' +
            '<strong style="color:#22d3ee;font-size:0.95rem;">🛡️ Yemen AI · Cyber Defense</strong>' +
            '<div style="display:flex;gap:4px;flex-wrap:wrap;">' +
              quickTabs.map(function (t) {
                return '<button type="button" data-drawer-tab="' + t.k + '" style="background:#132038;border:1px solid rgba(56,189,248,0.22);color:#e6eefb;padding:4px 9px;border-radius:999px;font-size:0.78rem;cursor:pointer;">' + (isAr ? t.ar : t.en) + '</button>';
              }).join('') +
            '</div>' +
          '</div>' +
          '<div style="display:flex;align-items:center;gap:8px;">' +
            '<a href="' + base + '" target="_blank" rel="noopener" style="background:#132038;border:1px solid rgba(56,189,248,0.28);color:#38bdf8;padding:5px 10px;border-radius:8px;text-decoration:none;font-size:0.8rem;">' + (isAr ? 'فتح مستقل ↗' : 'Open Full ↗') + '</a>' +
            '<button type="button" id="closeCyberDrawerBtn" style="background:rgba(244,63,94,0.18);border:1px solid rgba(244,63,94,0.45);color:#fda4af;padding:5px 11px;border-radius:8px;cursor:pointer;font-size:0.82rem;font-weight:600;">' + (isAr ? '✕ العودة للمحادثة' : '✕ Back to Chat') + '</button>' +
          '</div>' +
        '</div>' +
        '<iframe id="cyberWorkspaceFrame" src="' + targetUrl + '" title="Yemen AI Cyber Defense" style="flex:1;width:100%;border:1px solid rgba(34,211,238,0.25);border-radius:12px;background:#070d1a;"></iframe>';
      document.body.appendChild(drawer);
      drawer.querySelector('#closeCyberDrawerBtn').addEventListener('click', function () { drawer.remove(); });
      drawer.querySelectorAll('[data-drawer-tab]').forEach(function (b) {
        b.addEventListener('click', function () {
          var k = b.getAttribute('data-drawer-tab');
          var frame = document.getElementById('cyberWorkspaceFrame');
          if (frame) frame.src = base + '#tab-' + encodeURIComponent(k);
        });
      });
    }

    window.openYaiCyberWorkspace = openCyberWorkspaceDrawer;

    function renderCyberInlineBar() {
      var old = document.getElementById('yaiCyberInlineBar');
      if (old) old.remove();
      if (!window.__yaiCyberDefenseActive || !cyberStatus.has_access) return;
      var form = document.querySelector('.composer-shell') || document.querySelector('.composer-wrap') || document.getElementById('composerInput')?.closest('form');
      if (!form || !form.parentElement) return;
      var isAr = typeof state === 'undefined' || state.lang !== 'en';
      var bar = document.createElement('div');
      bar.id = 'yaiCyberInlineBar';
      bar.style.cssText = 'display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;padding:7px 12px;margin:0 auto 8px;max-width:860px;width:100%;background:rgba(14,23,41,0.92);border:1px solid rgba(34,211,238,0.35);border-radius:12px;color:#e6eefb;font-size:0.8rem;direction:' + (isAr ? 'rtl' : 'ltr') + ';';
      bar.innerHTML =
        '<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">' +
          '<strong style="color:#22d3ee;">🛡️ ' + (isAr ? 'وضع الدفاع السيبراني نشط' : 'Cyber Defense Active') + '</strong>' +
          '<select id="yaiCyberInlineAgent" style="background:#132038;color:#e6eefb;border:1px solid rgba(56,189,248,0.25);border-radius:8px;padding:3px 7px;font-size:0.78rem;">' +
            '<option value="auto">' + (isAr ? 'توجيه تلقائي (8 وكلاء)' : 'Auto Route (8 Agents)') + '</option>' +
            '<option value="soc_analyst">SOC Analyst</option>' +
            '<option value="appsec_sast">Code Security (SAST)</option>' +
            '<option value="forensics_ir">Digital Forensics</option>' +
            '<option value="threat_intel">Threat Intel (CVE/MITRE)</option>' +
            '<option value="network_security">Network Security</option>' +
            '<option value="cloud_security">Cloud Security</option>' +
            '<option value="incident_response">Incident Response</option>' +
            '<option value="lab_mentor">Cyber AI Mentor</option>' +
          '</select>' +
        '</div>' +
        '<div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">' +
          '<button type="button" data-open-cyber="workbench" style="background:linear-gradient(135deg,#0891b2,#0284c7);color:#fff;border:none;border-radius:8px;padding:4px 10px;cursor:pointer;font-size:0.78rem;font-weight:600;">🛠️ ' + (isAr ? 'الأدوات والمختبرات' : 'Tools & Labs') + '</button>' +
          '<button type="button" data-open-cyber="autonomous" style="background:#132038;color:#38bdf8;border:1px solid rgba(56,189,248,0.3);border-radius:8px;padding:4px 9px;cursor:pointer;font-size:0.78rem;">🧠 ' + (isAr ? 'الذكاء المستقل' : 'Autonomous') + '</button>' +
          '<button type="button" id="exitCyberInlineBtn" style="background:transparent;color:#93a7c6;border:1px solid rgba(148,163,184,0.25);border-radius:8px;padding:4px 8px;cursor:pointer;font-size:0.76rem;">✕</button>' +
        '</div>';
      form.parentElement.insertBefore(bar, form);
      var sel = bar.querySelector('#yaiCyberInlineAgent');
      if (sel) {
        sel.value = window.__yaiCyberAgentRole || 'auto';
        sel.addEventListener('change', function () { window.__yaiCyberAgentRole = sel.value; });
      }
      bar.querySelectorAll('[data-open-cyber]').forEach(function (btn) {
        btn.addEventListener('click', function () { openCyberWorkspaceDrawer(btn.getAttribute('data-open-cyber')); });
      });
      var exitBtn = bar.querySelector('#exitCyberInlineBtn');
      if (exitBtn) {
        exitBtn.addEventListener('click', function () { activateCyberChatMode(false); });
      }
    }

    function activateCyberChatMode(enabled) {
      window.__yaiCyberDefenseActive = Boolean(enabled);
      var badgeText = document.getElementById('topbarAgentText');
      if (badgeText) {
        badgeText.textContent = enabled ? '🛡️ Cyber Defense' : 'Yemen AI · Flash';
      }
      renderCyberInlineBar();
      if (typeof showToast === 'function' && enabled) {
        var isAr = typeof state === 'undefined' || state.lang !== 'en';
        showToast(isAr ? 'تم تفعيل وضع Yemen AI Cyber Defense داخل المحادثة' : 'Yemen AI Cyber Defense activated in chat', 'info');
      }
    }

    function appendCyberSidebarShortcut() {
      var topActions = document.querySelector('.sidebar-top-actions');
      if (!topActions) return;
      var old = document.getElementById('sidebarCyberLauncher');
      if (old) old.remove();
      if (!cyberStatus.has_access) return;
      var isAr = typeof state === 'undefined' || state.lang !== 'en';
      var btn = document.createElement('button');
      btn.id = 'sidebarCyberLauncher';
      btn.type = 'button';
      btn.className = 'new-chat-btn';
      btn.style.cssText = 'margin-top:6px;background:linear-gradient(135deg,rgba(8,145,178,0.22),rgba(2,132,199,0.16));border-color:rgba(34,211,238,0.4);color:#22d3ee;';
      btn.innerHTML = '<span>🛡️</span><span>' + (isAr ? 'مركز الدفاع السيبراني' : 'Cyber Defense Center') + '</span>';
      btn.addEventListener('click', function () { openCyberWorkspaceDrawer('workbench'); });
      var searchBox = topActions.querySelector('.search-box');
      if (searchBox) topActions.insertBefore(btn, searchBox);
      else topActions.appendChild(btn);
    }

    function appendCyberMenuOption() {
      var menu = document.getElementById('composerAgentMenu');
      if (!menu) return;
      var old = menu.querySelector('[data-cyber-lab="1"]');
      if (old) old.remove();
      var isAr = typeof state === 'undefined' || state.lang !== 'en';
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'dropdown-item';
      btn.setAttribute('data-cyber-lab', '1');
      if (cyberStatus.has_access) {
        btn.innerHTML =
          '<div><div>🛡️ Yemen AI · Cyber Defense</div>' +
          '<span class="dropdown-item-sub">' + (isAr ? 'تفعيل في المحادثة + فتح الواجهات الحقيقية' : 'Activate in chat + open live tools') + '</span></div>';
      } else {
        btn.innerHTML =
          '<div><div>🔒 Yemen AI · Cyber Lab</div>' +
          '<span class="dropdown-item-sub">' + (isAr ? 'خطة المختبر ($9.65) · مقفل — تواصل للاشتراك' : 'Lab Plan ($9.65) · Locked — Contact to subscribe') + '</span></div>';
      }
      menu.appendChild(btn);
    }

    var menuEl = document.getElementById('composerAgentMenu');
    if (menuEl) {
      menuEl.addEventListener('click', function (ev) {
        var cyberBtn = ev.target.closest('[data-cyber-lab="1"]');
        if (!cyberBtn) return;
        ev.preventDefault();
        ev.stopPropagation();
        menuEl.classList.remove('open');
        if (cyberStatus.has_access) {
          activateCyberChatMode(true);
        } else {
          showCyberSubscribeModal();
        }
      }, true);
    }

    if (typeof renderAgentLabels === 'function') {
      var origRenderAgentLabels = renderAgentLabels;
      renderAgentLabels = function () {
        origRenderAgentLabels.apply(this, arguments);
        appendCyberMenuOption();
        appendCyberSidebarShortcut();
      };
    }
    appendCyberMenuOption();
    appendCyberSidebarShortcut();

    apiRequest('/api/cyber/access-status').then(function (st) {
      if (st && typeof st.has_access === 'boolean') {
        cyberStatus = st;
        appendCyberMenuOption();
        appendCyberSidebarShortcut();
      }
    }).catch(function () {});
  })();

  // 5th Agent Option: Yemen AI Animation Studio (Available to all users)
  (function initAnimationStudioOption() {
    function openAnimationDrawer() {
      var existing = document.getElementById('animStudioDrawer');
      if (existing) existing.remove();
      var isAr = typeof state === 'undefined' || state.lang !== 'en';
      var drawer = document.createElement('div');
      drawer.id = 'animStudioDrawer';
      drawer.style.cssText = 'position:fixed;inset:0;z-index:9998;background:rgba(4,9,20,0.9);backdrop-filter:blur(8px);display:flex;flex-direction:column;padding:10px;gap:8px;direction:' + (isAr ? 'rtl' : 'ltr') + ';';
      drawer.innerHTML =
        '<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;background:#0e1729;border:1px solid rgba(168,85,247,0.35);border-radius:12px;padding:8px 12px;color:#e6eefb;">' +
          '<div style="display:flex;align-items:center;gap:8px;">' +
            '<img src="/static/pwa/icons/yemen-ai-192.png" alt="Yemen AI" style="width:24px;height:24px;border-radius:6px;" onerror="this.style.display=\'none\'">' +
            '<strong style="color:#c084fc;font-size:0.95rem;">🎬 Yemen AI · Animation Studio</strong>' +
          '</div>' +
          '<div style="display:flex;align-items:center;gap:8px;">' +
            '<a href="/animation" target="_blank" rel="noopener" style="background:#132038;border:1px solid rgba(168,85,247,0.35);color:#c084fc;padding:5px 10px;border-radius:8px;text-decoration:none;font-size:0.8rem;">' + (isAr ? 'فتح مستقل ↗' : 'Open Full ↗') + '</a>' +
            '<button type="button" id="closeAnimDrawerBtn" style="background:rgba(244,63,94,0.18);border:1px solid rgba(244,63,94,0.45);color:#fda4af;padding:5px 11px;border-radius:8px;cursor:pointer;font-size:0.82rem;font-weight:600;">' + (isAr ? '✕ العودة للمحادثة' : '✕ Back to Chat') + '</button>' +
          '</div>' +
        '</div>' +
        '<iframe src="/animation" title="Yemen AI Animation Studio" style="flex:1;width:100%;border:1px solid rgba(168,85,247,0.28);border-radius:12px;background:#070d1a;"></iframe>';
      document.body.appendChild(drawer);
      drawer.querySelector('#closeAnimDrawerBtn').addEventListener('click', function () { drawer.remove(); });
    }

    window.openYaiAnimationStudio = openAnimationDrawer;

    function renderAnimInlineBar() {
      var old = document.getElementById('yaiAnimInlineBar');
      if (old) old.remove();
      if (!window.__yaiAnimationActive) return;
      var form = document.querySelector('.composer-shell') || document.querySelector('.composer-wrap') || document.getElementById('composerInput')?.closest('form');
      if (!form || !form.parentElement) return;
      var isAr = typeof state === 'undefined' || state.lang !== 'en';
      var bar = document.createElement('div');
      bar.id = 'yaiAnimInlineBar';
      bar.style.cssText = 'display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;padding:7px 12px;margin:0 auto 8px;max-width:860px;width:100%;background:rgba(14,23,41,0.92);border:1px solid rgba(168,85,247,0.4);border-radius:12px;color:#e6eefb;font-size:0.8rem;direction:' + (isAr ? 'rtl' : 'ltr') + ';';
      bar.innerHTML =
        '<div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">' +
          '<strong style="color:#c084fc;">🎬 ' + (isAr ? 'استوديو الرسوم المتحركة' : 'Animation Studio') + '</strong>' +
          '<select id="yaiAnimInlineStyle" style="background:#132038;color:#e6eefb;border:1px solid rgba(168,85,247,0.3);border-radius:8px;padding:3px 7px;font-size:0.78rem;">' +
            '<option value="vibrant">' + (isAr ? 'أسلوب متوهج' : 'Vibrant') + '</option>' +
            '<option value="yemen_heritage">' + (isAr ? 'تراث يمني' : 'Yemen Heritage') + '</option>' +
            '<option value="tech">' + (isAr ? 'تقني' : 'Tech') + '</option>' +
            '<option value="cartoon">' + (isAr ? 'كرتوني' : 'Cartoon') + '</option>' +
          '</select>' +
          '<button type="button" data-anim-chip="صاروخ ينطلق نحو القمر ليلاً" style="background:#132038;color:#e6eefb;border:1px solid rgba(168,85,247,0.28);border-radius:999px;padding:3px 8px;cursor:pointer;font-size:0.74rem;">🚀 ' + (isAr ? 'صاروخ' : 'Rocket') + '</button>' +
          '<button type="button" data-anim-chip="تدفق حزم بيانات مشفرة عبر درع حماية" style="background:#132038;color:#e6eefb;border:1px solid rgba(168,85,247,0.28);border-radius:999px;padding:3px 8px;cursor:pointer;font-size:0.74rem;">🛡️ ' + (isAr ? 'حماية' : 'Cyber') + '</button>' +
          '<button type="button" data-anim-chip="شروق شمس دافئ خلف جبال اليمن التراثية" style="background:#132038;color:#e6eefb;border:1px solid rgba(168,85,247,0.28);border-radius:999px;padding:3px 8px;cursor:pointer;font-size:0.74rem;">🌅 ' + (isAr ? 'شروق تراثي' : 'Sunrise') + '</button>' +
        '</div>' +
        '<div style="display:flex;align-items:center;gap:6px;">' +
          '<button type="button" id="openFullAnimStudioBtn" style="background:linear-gradient(135deg,#7c3aed,#2563eb);color:#fff;border:none;border-radius:8px;padding:4px 10px;cursor:pointer;font-size:0.78rem;font-weight:600;">🎞️ ' + (isAr ? 'فتح الاستوديو والمهارات' : 'Open Studio & Skills') + '</button>' +
          '<button type="button" id="exitAnimInlineBtn" style="background:transparent;color:#93a7c6;border:1px solid rgba(148,163,184,0.25);border-radius:8px;padding:4px 8px;cursor:pointer;font-size:0.76rem;">✕</button>' +
        '</div>';
      form.parentElement.insertBefore(bar, form);
      var sel = bar.querySelector('#yaiAnimInlineStyle');
      if (sel) {
        sel.value = window.__yaiAnimStyle || 'vibrant';
        sel.addEventListener('change', function () { window.__yaiAnimStyle = sel.value; });
      }
      bar.querySelectorAll('[data-anim-chip]').forEach(function (chip) {
        chip.addEventListener('click', function () {
          var inp = document.getElementById('composerInput');
          var sendBtn = document.getElementById('sendBtn');
          if (inp) {
            inp.value = chip.getAttribute('data-anim-chip');
            inp.dispatchEvent(new Event('input', { bubbles: true }));
          }
          if (sendBtn) sendBtn.click();
        });
      });
      bar.querySelector('#openFullAnimStudioBtn').addEventListener('click', openAnimationDrawer);
      bar.querySelector('#exitAnimInlineBtn').addEventListener('click', function () { activateAnimationChatMode(false); });
    }

    function activateAnimationChatMode(enabled) {
      window.__yaiAnimationActive = Boolean(enabled);
      if (enabled) window.__yaiCyberDefenseActive = false;
      var badgeText = document.getElementById('topbarAgentText');
      if (badgeText) badgeText.textContent = enabled ? '🎬 Animation Studio' : 'Yemen AI · Flash';
      renderAnimInlineBar();
    }

    function appendAnimMenuOption() {
      var menu = document.getElementById('composerAgentMenu');
      if (!menu) return;
      var old = menu.querySelector('[data-anim-studio="1"]');
      if (old) old.remove();
      var isAr = typeof state === 'undefined' || state.lang !== 'en';
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'dropdown-item';
      btn.setAttribute('data-anim-studio', '1');
      btn.innerHTML =
        '<div><div>🎬 Yemen AI · Animation Studio</div>' +
        '<span class="dropdown-item-sub">' + (isAr ? 'إنشاء رسوم متحركة + 16 مهارة + 12 مصدر' : 'Create animations + 16 skills + 12 sources') + '</span></div>';
      menu.appendChild(btn);
    }

    function appendAnimSidebarShortcut() {
      var topActions = document.querySelector('.sidebar-top-actions');
      if (!topActions) return;
      var old = document.getElementById('sidebarAnimLauncher');
      if (old) old.remove();
      var isAr = typeof state === 'undefined' || state.lang !== 'en';
      var btn = document.createElement('button');
      btn.id = 'sidebarAnimLauncher';
      btn.type = 'button';
      btn.className = 'new-chat-btn';
      btn.style.cssText = 'margin-top:6px;background:linear-gradient(135deg,rgba(124,58,237,0.22),rgba(37,99,235,0.16));border-color:rgba(168,85,247,0.4);color:#c084fc;';
      btn.innerHTML = '<span>🎬</span><span>' + (isAr ? 'استوديو الرسوم المتحركة' : 'Animation Studio') + '</span>';
      btn.addEventListener('click', openAnimationDrawer);
      var searchBox = topActions.querySelector('.search-box');
      if (searchBox) topActions.insertBefore(btn, searchBox);
      else topActions.appendChild(btn);
    }

    var menuEl = document.getElementById('composerAgentMenu');
    if (menuEl) {
      menuEl.addEventListener('click', function (ev) {
        var animBtn = ev.target.closest('[data-anim-studio="1"]');
        if (!animBtn) return;
        ev.preventDefault();
        ev.stopPropagation();
        menuEl.classList.remove('open');
        activateAnimationChatMode(true);
      }, true);
    }

    if (typeof renderAgentLabels === 'function') {
      var prevRender = renderAgentLabels;
      renderAgentLabels = function () {
        prevRender.apply(this, arguments);
        appendAnimMenuOption();
        appendAnimSidebarShortcut();
      };
    }
    appendAnimMenuOption();
    appendAnimSidebarShortcut();
  })();

  // 6th Agent/Tool Option: GitHub Repository Connector & Development Workspace
  (function initGitHubWorkspaceOption() {
    function escHtml(s) {
      return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
        return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
      });
    }

    function openGitHubWorkspaceDrawer() {
      var existing = document.getElementById('githubWorkspaceDrawer');
      if (existing) existing.remove();
      if (!document.getElementById('yaiGhDrawerStyles')) {
        var stEl = document.createElement('style');
        stEl.id = 'yaiGhDrawerStyles';
        stEl.textContent =
          '#githubWorkspaceDrawer{position:fixed;inset:0;z-index:9998;background:rgba(4,9,20,0.95);backdrop-filter:blur(10px);display:flex;flex-direction:column;padding:max(10px,env(safe-area-inset-top)) 10px max(10px,env(safe-area-inset-bottom));gap:8px;color:#e6eefb;font-family:inherit;}' +
          '.gh-head{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;background:#0e1729;border:1px solid rgba(56,189,248,0.28);border-radius:12px;padding:10px 12px;}' +
          '.gh-mob-tabs{display:none;gap:6px;}' +
          '.gh-mob-tab{flex:1;background:#132038;color:#93a7c6;border:1px solid rgba(56,189,248,0.2);border-radius:10px;padding:8px 6px;font-size:0.8rem;font-weight:600;cursor:pointer;text-align:center;}' +
          '.gh-mob-tab.active{background:rgba(34,211,238,0.16);color:#22d3ee;border-color:#22d3ee;}' +
          '.gh-grid{display:grid;grid-template-columns:360px 1fr;gap:10px;flex:1;min-height:0;overflow:hidden;}' +
          '.gh-pane{background:#0e1729;border:1px solid rgba(56,189,248,0.22);border-radius:12px;padding:12px;display:flex;flex-direction:column;gap:8px;min-height:0;overflow-y:auto;}' +
          '.gh-input{width:100%;box-sizing:border-box;background:#132038;color:#e6eefb;border:1px solid rgba(56,189,248,0.25);border-radius:9px;padding:8px 10px;font-size:0.84rem;}' +
          '.gh-btn{background:#132038;color:#e6eefb;border:1px solid rgba(56,189,248,0.28);border-radius:9px;padding:7px 11px;cursor:pointer;font-size:0.8rem;font-weight:600;display:inline-flex;align-items:center;justify-content:center;gap:5px;}' +
          '.gh-btn-primary{background:linear-gradient(135deg,#0891b2,#0284c7);color:#fff;border:none;}' +
          '.gh-btn-emerald{background:linear-gradient(135deg,#059669,#0d9488);color:#fff;border:none;}' +
          '.gh-btn-violet{background:linear-gradient(135deg,#7c3aed,#2563eb);color:#fff;border:none;}' +
          '.gh-file-row{padding:7px 8px;border-radius:8px;cursor:pointer;direction:ltr;text-align:left;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;border-bottom:1px solid rgba(56,189,248,0.08);}' +
          '.gh-file-row:hover{background:rgba(34,211,238,0.12);}' +
          '@media(max-width:860px){' +
            '.gh-mob-tabs{display:flex;}' +
            '.gh-grid{grid-template-columns:1fr;overflow-y:auto;}' +
            '.gh-pane{display:none;}' +
            '.gh-pane.mob-active{display:flex;flex:1;min-height:0;}' +
          '}';
        document.head.appendChild(stEl);
      }
      var isAr = typeof state === 'undefined' || state.lang !== 'en';
      var drawer = document.createElement('div');
      drawer.id = 'githubWorkspaceDrawer';
      drawer.style.direction = isAr ? 'rtl' : 'ltr';
      drawer.innerHTML =
        '<div class="gh-head">' +
          '<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">' +
            '<strong style="color:#38bdf8;font-size:0.96rem;">🔗 ' + (isAr ? 'مستودع GitHub والتطوير' : 'GitHub Workspace') + '</strong>' +
            '<span id="ghConnBadge" style="font-size:0.75rem;padding:2px 9px;border-radius:999px;background:rgba(56,189,248,0.14);color:#38bdf8;border:1px solid rgba(56,189,248,0.3);">...</span>' +
            '<button type="button" id="ghToggleAuthBtn" class="gh-btn" style="padding:3px 9px;font-size:0.74rem;display:none;">⚙️ ' + (isAr ? 'الصلاحية' : 'Auth') + '</button>' +
          '</div>' +
          '<button type="button" id="closeGhDrawerBtn" class="gh-btn" style="background:rgba(244,63,94,0.18);border-color:rgba(244,63,94,0.45);color:#fda4af;">' + (isAr ? '✕ العودة' : '✕ Close') + '</button>' +
        '</div>' +
        '<div class="gh-mob-tabs">' +
          '<button type="button" class="gh-mob-tab active" data-gh-mob="left">📂 ' + (isAr ? 'المستودع والملفات' : 'Repos & Files') + '</button>' +
          '<button type="button" class="gh-mob-tab" data-gh-mob="right">📝 ' + (isAr ? 'المحرر والتطوير' : 'Editor & PRs') + '</button>' +
        '</div>' +
        '<div class="gh-grid">' +
          '<div id="ghLeftPane" class="gh-pane mob-active">' +
            '<div id="ghAuthCard" style="display:flex;flex-direction:column;gap:8px;background:#132038;border:1px solid rgba(56,189,248,0.2);border-radius:10px;padding:10px;">' +
              '<div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;">' +
                '<span style="font-weight:600;font-size:0.85rem;color:#22d3ee;">1. ' + (isAr ? 'منح الصلاحية والربط' : 'Grant Access & Connect') + '</span>' +
                '<a href="https://github.com/settings/tokens/new?scopes=repo,read:user&description=Yemen%20AI%20Workspace" target="_blank" rel="noopener" style="font-size:0.75rem;color:#34d399;text-decoration:none;border:1px solid rgba(16,185,129,0.4);padding:2px 8px;border-radius:999px;">🔑 ' + (isAr ? 'إنشاء توكن ↗' : 'Get Token ↗') + '</a>' +
              '</div>' +
              '<input id="ghTokenInput" class="gh-input" type="password" placeholder="GitHub Token (ghp_... / github_pat_...)" />' +
              '<label style="display:flex;align-items:center;gap:6px;font-size:0.79rem;color:#cbd5e1;cursor:pointer;"><input id="ghWriteCheck" type="checkbox" checked />' + (isAr ? 'تفعيل التطوير والرفع والدمج (Commit / PR / Merge)' : 'Enable write, push & merge') + '</label>' +
              '<div style="display:flex;gap:6px;">' +
                '<button type="button" id="ghConnectBtn" class="gh-btn gh-btn-primary" style="flex:1;">' + (isAr ? 'ربط وتفعيل الوصول' : 'Connect & Enable') + '</button>' +
                '<button type="button" id="ghDisconnectBtn" class="gh-btn" style="color:#fda4af;border-color:rgba(244,63,94,0.35);">' + (isAr ? 'فصل' : 'Disconnect') + '</button>' +
              '</div>' +
            '</div>' +
            '<div style="font-weight:600;font-size:0.85rem;color:#22d3ee;">🔍 ' + (isAr ? 'البحث في مشاريع GitHub' : 'Search GitHub Projects') + '</div>' +
            '<div style="display:flex;gap:6px;">' +
              '<input id="ghSearchInput" class="gh-input" placeholder="' + (isAr ? 'ابحث عن مشاريع (مثلاً fastapi)...' : 'Search GitHub projects...') + '" />' +
              '<button type="button" id="ghSearchBtn" class="gh-btn" style="color:#22d3ee;">🔍</button>' +
            '</div>' +
            '<div id="ghSearchResults" style="max-height:110px;overflow-y:auto;font-size:0.78rem;"></div>' +
            '<div style="font-weight:600;font-size:0.85rem;color:#22d3ee;">📂 ' + (isAr ? 'المستودع والفرع والملفات' : 'Repository, Branch & Files') + '</div>' +
            '<select id="ghReposSelect" class="gh-input"><option value="mghalaosimi-web/yemen-ai">mghalaosimi-web/yemen-ai</option></select>' +
            '<div style="display:flex;gap:6px;">' +
              '<input id="ghRepoManual" class="gh-input" value="mghalaosimi-web/yemen-ai" placeholder="owner/repo" style="flex:1;direction:ltr;" />' +
              '<select id="ghBranchSelect" class="gh-input" style="width:110px;direction:ltr;"><option value="main">main</option></select>' +
              '<button type="button" id="ghLoadTreeBtn" class="gh-btn" style="color:#38bdf8;">' + (isAr ? 'جلب' : 'Fetch') + '</button>' +
            '</div>' +
            '<div id="ghTreeBox" style="flex:1;overflow-y:auto;border:1px solid rgba(56,189,248,0.16);border-radius:9px;padding:6px;font-size:0.8rem;min-height:140px;"></div>' +
          '</div>' +
          '<div id="ghRightPane" class="gh-pane">' +
            '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">' +
              '<strong id="ghCurrentFileLabel" style="font-size:0.86rem;color:#38bdf8;direction:ltr;word-break:break-all;">README.md</strong>' +
              '<div style="display:flex;gap:6px;flex-wrap:wrap;">' +
                '<button type="button" id="ghAiDevBtn" class="gh-btn gh-btn-violet">🤖 ' + (isAr ? 'تطوير بالذكاء' : 'AI Develop') + '</button>' +
                '<button type="button" id="ghScanFileBtn" class="gh-btn" style="color:#10b981;border-color:rgba(16,185,129,0.4);">🔍 ' + (isAr ? 'فحص SAST' : 'SAST') + '</button>' +
                '<button type="button" id="ghListPrsBtn" class="gh-btn" style="color:#f59e0b;border-color:rgba(245,158,11,0.4);">🔀 PRs</button>' +
                '<button type="button" id="ghAskChatBtn" class="gh-btn" style="color:#c084fc;border-color:rgba(168,85,247,0.4);">💬 ' + (isAr ? 'للمحادثة' : 'Chat') + '</button>' +
              '</div>' +
            '</div>' +
            '<textarea id="ghFileEditor" style="flex:1;min-height:210px;width:100%;box-sizing:border-box;background:#070d1a;color:#e6eefb;border:1px solid rgba(56,189,248,0.22);border-radius:9px;padding:10px;font-family:ui-monospace,monospace;font-size:0.82rem;direction:ltr;text-align:left;"></textarea>' +
            '<div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;">' +
              '<input id="ghNewBranchInput" class="gh-input" placeholder="' + (isAr ? 'فرع جديد (feat/x)' : 'New branch') + '" style="flex:1;min-width:130px;" />' +
              '<button type="button" id="ghCreateBranchBtn" class="gh-btn" style="color:#38bdf8;">🌿 ' + (isAr ? 'إنشاء فرع' : 'Branch') + '</button>' +
            '</div>' +
            '<div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;">' +
              '<input id="ghCommitMsgInput" class="gh-input" placeholder="' + (isAr ? 'رسالة الـ Commit أو عنوان PR...' : 'Commit / PR title...') + '" style="flex:1;min-width:160px;" />' +
              '<button type="button" id="ghCommitBtn" class="gh-btn gh-btn-emerald">💾 Commit & Push</button>' +
              '<button type="button" id="ghPrBtn" class="gh-btn gh-btn-violet">🔀 Open PR</button>' +
            '</div>' +
            '<div id="ghActionResult" style="font-size:0.8rem;color:#cbd5e1;max-height:130px;overflow-y:auto;background:#070d1a;border:1px solid rgba(56,189,248,0.16);border-radius:9px;padding:8px;"></div>' +
          '</div>' +
        '</div>';
      document.body.appendChild(drawer);
      drawer.querySelector('#closeGhDrawerBtn').addEventListener('click', function () { drawer.remove(); });

      function switchMobPane(paneName) {
        drawer.querySelectorAll('[data-gh-mob]').forEach(function (b) {
          b.classList.toggle('active', b.getAttribute('data-gh-mob') === paneName);
        });
        drawer.querySelector('#ghLeftPane').classList.toggle('mob-active', paneName === 'left');
        drawer.querySelector('#ghRightPane').classList.toggle('mob-active', paneName === 'right');
      }
      drawer.querySelectorAll('[data-gh-mob]').forEach(function (b) {
        b.addEventListener('click', function () { switchMobPane(b.getAttribute('data-gh-mob')); });
      });
      drawer.querySelector('#ghToggleAuthBtn').addEventListener('click', function () {
        var card = drawer.querySelector('#ghAuthCard');
        if (card) card.style.display = card.style.display === 'none' ? 'flex' : 'none';
      });

      var currentFileSha = null;
      var currentFilePath = 'README.md';

      function getRepoParts() {
        var val = (drawer.querySelector('#ghRepoManual').value || 'mghalaosimi-web/yemen-ai').trim();
        var parts = val.split('/');
        return { owner: parts[0] || 'mghalaosimi-web', repo: parts[1] || 'yemen-ai' };
      }

      async function refreshStatus() {
        try {
          var st = await apiRequest('/api/github/status');
          var badge = drawer.querySelector('#ghConnBadge');
          var authCard = drawer.querySelector('#ghAuthCard');
          var toggleAuthBtn = drawer.querySelector('#ghToggleAuthBtn');
          if (st.connected) {
            badge.textContent = '✓ ' + st.login + (st.write_enabled ? (isAr ? ' (قراءة + تطوير)' : ' (Read + Write)') : (isAr ? ' (قراءة)' : ' (Read)'));
            if (authCard) authCard.style.display = 'none';
            if (toggleAuthBtn) toggleAuthBtn.style.display = 'inline-flex';
            try {
              var rp = await apiRequest('/api/github/repos');
              var sel = drawer.querySelector('#ghReposSelect');
              if (rp.repos && rp.repos.length) {
                sel.innerHTML = rp.repos.map(function (r) { return '<option value="' + escHtml(r.full_name) + '">' + escHtml(r.full_name) + '</option>'; }).join('');
                drawer.querySelector('#ghRepoManual').value = sel.value;
              }
            } catch (e) {}
          } else {
            badge.textContent = isAr ? 'وضع القراءة العام' : 'Public Read Mode';
            if (authCard) authCard.style.display = 'flex';
            if (toggleAuthBtn) toggleAuthBtn.style.display = 'none';
          }
        } catch (e) {}
      }

      async function loadRepoTree() {
        var p = getRepoParts();
        var ref = drawer.querySelector('#ghBranchSelect').value || 'main';
        var treeBox = drawer.querySelector('#ghTreeBox');
        treeBox.textContent = isAr ? 'جارٍ جلب الملفات...' : 'Loading tree...';
        try {
          var brRes = await apiRequest('/api/github/repos/' + encodeURIComponent(p.owner) + '/' + encodeURIComponent(p.repo) + '/branches');
          if (brRes.branches && brRes.branches.length) {
            var bSel = drawer.querySelector('#ghBranchSelect');
            var prev = bSel.value;
            bSel.innerHTML = brRes.branches.map(function (b) { return '<option value="' + escHtml(b.name) + '">' + escHtml(b.name) + '</option>'; }).join('');
            if (brRes.branches.some(function (b) { return b.name === prev; })) bSel.value = prev;
            ref = bSel.value;
          }
          var tr = await apiRequest('/api/github/repos/' + encodeURIComponent(p.owner) + '/' + encodeURIComponent(p.repo) + '/tree?ref=' + encodeURIComponent(ref));
          var files = (tr.tree || []).slice(0, 120);
          treeBox.innerHTML = files.map(function (f) {
            return '<div class="gh-file-row" data-gh-path="' + escHtml(f.path) + '">📄 ' + escHtml(f.path) + '</div>';
          }).join('');
          treeBox.querySelectorAll('[data-gh-path]').forEach(function (el) {
            el.addEventListener('click', function () {
              loadFile(el.getAttribute('data-gh-path'));
              switchMobPane('right');
            });
          });
          var firstReadme = files.find(function (f) { return /^readme\.md$/i.test(f.path); }) || files[0];
          if (firstReadme) await loadFile(firstReadme.path);
        } catch (err) {
          treeBox.textContent = err.message;
        }
      }

      async function loadFile(path) {
        var p = getRepoParts();
        var ref = drawer.querySelector('#ghBranchSelect').value || 'main';
        currentFilePath = path;
        drawer.querySelector('#ghCurrentFileLabel').textContent = p.owner + '/' + p.repo + '@' + ref + ' · ' + path;
        try {
          var f = await apiRequest('/api/github/repos/' + encodeURIComponent(p.owner) + '/' + encodeURIComponent(p.repo) + '/file?path=' + encodeURIComponent(path) + '&ref=' + encodeURIComponent(ref));
          currentFileSha = f.sha || null;
          drawer.querySelector('#ghFileEditor').value = f.content || '';
        } catch (err) {
          drawer.querySelector('#ghActionResult').textContent = err.message;
        }
      }

      drawer.querySelector('#ghReposSelect').addEventListener('change', function (ev) {
        drawer.querySelector('#ghRepoManual').value = ev.target.value;
        loadRepoTree();
      });
      drawer.querySelector('#ghLoadTreeBtn').addEventListener('click', loadRepoTree);
      drawer.querySelector('#ghConnectBtn').addEventListener('click', async function () {
        var tok = drawer.querySelector('#ghTokenInput').value.trim();
        var wr = drawer.querySelector('#ghWriteCheck').checked;
        try {
          await apiRequest('/api/github/connect', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ token: tok, write_enabled: wr, default_repo: drawer.querySelector('#ghRepoManual').value })
          });
          drawer.querySelector('#ghTokenInput').value = '';
          await refreshStatus();
          await loadRepoTree();
        } catch (err) {
          drawer.querySelector('#ghActionResult').textContent = err.message;
        }
      });
      drawer.querySelector('#ghDisconnectBtn').addEventListener('click', async function () {
        await apiRequest('/api/github/disconnect', { method: 'POST' });
        await refreshStatus();
      });
      drawer.querySelector('#ghScanFileBtn').addEventListener('click', async function () {
        var p = getRepoParts();
        var ref = drawer.querySelector('#ghBranchSelect').value || 'main';
        var resBox = drawer.querySelector('#ghActionResult');
        resBox.textContent = isAr ? 'جارٍ فحص الملف...' : 'Scanning...';
        try {
          var r = await apiRequest('/api/github/repos/' + encodeURIComponent(p.owner) + '/' + encodeURIComponent(p.repo) + '/scan', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path: currentFilePath, ref: ref })
          });
          var sc = r.scan || {};
          resBox.innerHTML = '<strong>🔍 SAST:</strong> ' + (sc.findings_count || 0) + ' findings — ' + (sc.findings || []).map(function (x) { return escHtml(x.rule_id + ' (L' + x.line + ')'); }).join(', ');
        } catch (err) {
          resBox.textContent = err.message;
        }
      });
      drawer.querySelector('#ghCreateBranchBtn').addEventListener('click', async function () {
        var p = getRepoParts();
        var nb = drawer.querySelector('#ghNewBranchInput').value.trim();
        var fb = drawer.querySelector('#ghBranchSelect').value || 'main';
        if (!nb || !window.confirm('إنشاء فرع جديد: ' + nb + ' من ' + fb + '؟')) return;
        try {
          var r = await apiRequest('/api/github/repos/' + encodeURIComponent(p.owner) + '/' + encodeURIComponent(p.repo) + '/branch', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ new_branch: nb, from_branch: fb, confirm: true })
          });
          drawer.querySelector('#ghActionResult').textContent = '✓ Branch created: ' + r.branch;
          await loadRepoTree();
          drawer.querySelector('#ghBranchSelect').value = nb;
        } catch (err) {
          drawer.querySelector('#ghActionResult').textContent = err.message;
        }
      });
      drawer.querySelector('#ghCommitBtn').addEventListener('click', async function () {
        var p = getRepoParts();
        var br = drawer.querySelector('#ghBranchSelect').value || 'main';
        var msg = drawer.querySelector('#ghCommitMsgInput').value.trim() || ('update ' + currentFilePath);
        if (!window.confirm('تأكيد تنفيذ Commit على ' + p.owner + '/' + p.repo + '@' + br + ' للملف ' + currentFilePath + '؟')) return;
        try {
          var r = await apiRequest('/api/github/repos/' + encodeURIComponent(p.owner) + '/' + encodeURIComponent(p.repo) + '/commit', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ branch: br, path: currentFilePath, content: drawer.querySelector('#ghFileEditor').value, message: msg, sha: currentFileSha, confirm: true })
          });
          drawer.querySelector('#ghActionResult').textContent = '✓ Committed: ' + (r.commit_sha || '');
        } catch (err) {
          drawer.querySelector('#ghActionResult').textContent = err.message;
        }
      });
      drawer.querySelector('#ghPrBtn').addEventListener('click', async function () {
        var p = getRepoParts();
        var head = drawer.querySelector('#ghBranchSelect').value || 'main';
        var title = drawer.querySelector('#ghCommitMsgInput').value.trim() || ('Yemen AI update on ' + head);
        if (!window.confirm('فتح Pull Request من ' + head + ' إلى main؟')) return;
        try {
          var r = await apiRequest('/api/github/repos/' + encodeURIComponent(p.owner) + '/' + encodeURIComponent(p.repo) + '/pr', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ title: title, head: head, base: 'main', body: 'Developed via Yemen AI GitHub Workspace.', confirm: true })
          });
          drawer.querySelector('#ghActionResult').innerHTML = '✓ PR #' + escHtml(r.number) + ': <a href="' + escHtml(r.html_url) + '" target="_blank" style="color:#38bdf8">' + escHtml(r.html_url) + '</a>';
        } catch (err) {
          drawer.querySelector('#ghActionResult').textContent = err.message;
        }
      });
      drawer.querySelector('#ghSearchBtn').addEventListener('click', async function () {
        var q = (drawer.querySelector('#ghSearchInput').value || '').trim();
        var sBox = drawer.querySelector('#ghSearchResults');
        if (!q) return;
        sBox.textContent = isAr ? 'جارٍ البحث...' : 'Searching...';
        try {
          var sRes = await apiRequest('/api/github/search?q=' + encodeURIComponent(q));
          var items = sRes.items || [];
          sBox.innerHTML = items.length ? items.map(function (it) {
            return '<div data-gh-pick="' + escHtml(it.full_name) + '" style="padding:4px 6px;border-bottom:1px solid rgba(56,189,248,0.12);cursor:pointer;direction:ltr;text-align:left;">⭐ ' + escHtml(it.stars) + ' · <strong>' + escHtml(it.full_name) + '</strong> <span style="color:#93a7c6;">(' + escHtml(it.language) + ')</span></div>';
          }).join('') : (isAr ? 'لا توجد نتائج.' : 'No results.');
          sBox.querySelectorAll('[data-gh-pick]').forEach(function (el) {
            el.addEventListener('click', function () {
              drawer.querySelector('#ghRepoManual').value = el.getAttribute('data-gh-pick');
              window.__yaiActiveRepo = el.getAttribute('data-gh-pick');
              loadRepoTree();
            });
          });
        } catch (err) {
          sBox.textContent = err.message;
        }
      });

      drawer.querySelector('#ghAiDevBtn').addEventListener('click', async function () {
        var p = getRepoParts();
        var ref = drawer.querySelector('#ghBranchSelect').value || 'main';
        var instr = window.prompt(isAr ? 'ماذا تريد أن يطوّر أو يصلح الذكاء في هذا الملف/المستودع؟' : 'What should AI develop or fix in this repo?', isAr ? 'راجع الكود واقترح تحسينات وإصلاحات أمنية وبرمجية' : 'Review and improve code');
        if (!instr) return;
        var resBox = drawer.querySelector('#ghActionResult');
        resBox.textContent = isAr ? '🤖 الذكاء يجلب ويحلل المستودع ويعد خطة التطوير...' : '🤖 AI is fetching and developing...';
        try {
          var r = await apiRequest('/api/github/repos/' + encodeURIComponent(p.owner) + '/' + encodeURIComponent(p.repo) + '/ai-develop', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ instruction: instr, path: currentFilePath, ref: ref })
          });
          resBox.innerHTML = '<div style="white-space:pre-wrap;line-height:1.55;">' + escHtml(r.reply || '') + '</div>';
        } catch (err) {
          resBox.textContent = err.message;
        }
      });

      drawer.querySelector('#ghListPrsBtn').addEventListener('click', async function () {
        var p = getRepoParts();
        var resBox = drawer.querySelector('#ghActionResult');
        resBox.textContent = isAr ? 'جارٍ جلب طلبات الدمج (PRs)...' : 'Loading Pull Requests...';
        try {
          var r = await apiRequest('/api/github/repos/' + encodeURIComponent(p.owner) + '/' + encodeURIComponent(p.repo) + '/pulls?state=open');
          var prs = r.pulls || [];
          if (!prs.length) {
            resBox.textContent = isAr ? 'لا توجد طلبات دمج مفتوحة حالياً.' : 'No open Pull Requests.';
            return;
          }
          resBox.innerHTML = prs.map(function (pr) {
            return '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:4px 0;border-bottom:1px solid rgba(56,189,248,0.12);">' +
              '<span><strong>#' + escHtml(pr.number) + '</strong> ' + escHtml(pr.title) + ' (<code>' + escHtml(pr.head) + ' → ' + escHtml(pr.base) + '</code>)</span>' +
              '<button type="button" data-merge-pr="' + escHtml(pr.number) + '" style="background:linear-gradient(135deg,#059669,#0d9488);color:#fff;border:none;border-radius:6px;padding:3px 9px;cursor:pointer;font-size:0.74rem;font-weight:600;">✅ ' + (isAr ? 'دمج Merge' : 'Merge') + '</button>' +
            '</div>';
          }).join('');
          resBox.querySelectorAll('[data-merge-pr]').forEach(function (btn) {
            btn.addEventListener('click', async function () {
              var num = Number(btn.getAttribute('data-merge-pr'));
              if (!window.confirm('تأكيد دمج Pull Request #' + num + '؟')) return;
              try {
                var m = await apiRequest('/api/github/repos/' + encodeURIComponent(p.owner) + '/' + encodeURIComponent(p.repo) + '/pulls/' + num + '/merge', {
                  method: 'POST',
                  headers: { 'Content-Type': 'application/json' },
                  body: JSON.stringify({ merge_method: 'squash', confirm: true })
                });
                resBox.textContent = '✅ Merged PR #' + num + ' (' + (m.sha || '') + ')';
              } catch (err) {
                resBox.textContent = err.message;
              }
            });
          });
        } catch (err) {
          resBox.textContent = err.message;
        }
      });

      drawer.querySelector('#ghAskChatBtn').addEventListener('click', function () {
        var p = getRepoParts();
        window.__yaiActiveRepo = p.owner + '/' + p.repo;
        window.__yaiActiveRepoFile = currentFilePath;
        window.__yaiActiveRepoBranch = drawer.querySelector('#ghBranchSelect').value || 'main';
        var inp = document.getElementById('composerInput');
        if (inp) {
          inp.value = 'راجع وطور هذا الملف من المستودع (' + currentFilePath + '):\n```\n' + drawer.querySelector('#ghFileEditor').value.slice(0, 2500) + '\n```';
          inp.dispatchEvent(new Event('input', { bubbles: true }));
        }
        drawer.remove();
      });

      refreshStatus().then(loadRepoTree);
    }

    function activateGithubChatMode(enabled) {
      window.__yaiGithubActive = Boolean(enabled);
      if (enabled) {
        window.__yaiCyberDefenseActive = false;
        window.__yaiAnimationActive = false;
      }
      var badgeText = document.getElementById('topbarAgentText');
      if (badgeText) badgeText.textContent = enabled ? '🔗 GitHub Developer' : 'Yemen AI · Flash';
      var old = document.getElementById('yaiGhInlineBar');
      if (old) old.remove();
      if (!enabled) return;
      var form = document.querySelector('.composer-shell') || document.querySelector('.composer-wrap') || document.getElementById('composerInput')?.closest('form');
      if (!form || !form.parentElement) return;
      var isAr = typeof state === 'undefined' || state.lang !== 'en';
      var bar = document.createElement('div');
      bar.id = 'yaiGhInlineBar';
      bar.style.cssText = 'display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;padding:7px 12px;margin:0 auto 8px;max-width:860px;width:100%;background:rgba(14,23,41,0.92);border:1px solid rgba(16,185,129,0.4);border-radius:12px;color:#e6eefb;font-size:0.8rem;direction:' + (isAr ? 'rtl' : 'ltr') + ';';
      bar.innerHTML =
        '<div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">' +
          '<strong style="color:#34d399;">🔗 ' + (isAr ? 'وضع مطور GitHub' : 'GitHub Developer') + '</strong>' +
          '<input id="yaiGhRepoInlineInput" value="' + escHtml(window.__yaiActiveRepo || 'mghalaosimi-web/yemen-ai') + '" style="background:#132038;color:#e6eefb;border:1px solid rgba(16,185,129,0.3);border-radius:8px;padding:3px 8px;font-size:0.78rem;width:190px;direction:ltr;" />' +
        '</div>' +
        '<div style="display:flex;align-items:center;gap:6px;">' +
          '<button type="button" id="openGhDrawerInlineBtn" style="background:linear-gradient(135deg,#059669,#0d9488);color:#fff;border:none;border-radius:8px;padding:4px 10px;cursor:pointer;font-size:0.78rem;font-weight:600;">📂 ' + (isAr ? 'فتح المستودع والرفع والدمج' : 'Open Repo & Merge') + '</button>' +
          '<button type="button" id="exitGhInlineBtn" style="background:transparent;color:#93a7c6;border:1px solid rgba(148,163,184,0.25);border-radius:8px;padding:4px 8px;cursor:pointer;font-size:0.76rem;">✕</button>' +
        '</div>';
      form.parentElement.insertBefore(bar, form);
      bar.querySelector('#yaiGhRepoInlineInput').addEventListener('change', function (ev) { window.__yaiActiveRepo = ev.target.value.trim(); });
      bar.querySelector('#openGhDrawerInlineBtn').addEventListener('click', openGitHubWorkspaceDrawer);
      bar.querySelector('#exitGhInlineBtn').addEventListener('click', function () { activateGithubChatMode(false); });
    }

    function appendGithubMenuOption() {
      var menu = document.getElementById('composerAgentMenu');
      if (!menu) return;
      var old = menu.querySelector('[data-gh-dev="1"]');
      if (old) old.remove();
      var isAr = typeof state === 'undefined' || state.lang !== 'en';
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'dropdown-item';
      btn.setAttribute('data-gh-dev', '1');
      btn.innerHTML =
        '<div><div>🔗 Yemen AI · GitHub Developer</div>' +
        '<span class="dropdown-item-sub">' + (isAr ? 'جلب المستودعات + بحث GitHub + تطوير + رفع ودمج PR' : 'Fetch repos + Search GitHub + Develop + Push & Merge') + '</span></div>';
      menu.appendChild(btn);
    }

    function appendGithubSidebarShortcut() {
      var topActions = document.querySelector('.sidebar-top-actions');
      if (!topActions) return;
      var old = document.getElementById('sidebarGithubLauncher');
      if (old) old.remove();
      var isAr = typeof state === 'undefined' || state.lang !== 'en';
      var btn = document.createElement('button');
      btn.id = 'sidebarGithubLauncher';
      btn.type = 'button';
      btn.className = 'new-chat-btn';
      btn.style.cssText = 'margin-top:6px;background:linear-gradient(135deg,rgba(16,185,129,0.2),rgba(14,165,233,0.16));border-color:rgba(16,185,129,0.42);color:#34d399;';
      btn.innerHTML = '<span>🔗</span><span>' + (isAr ? 'مستودع GitHub والتطوير' : 'GitHub Repo Workspace') + '</span>';
      btn.addEventListener('click', openGitHubWorkspaceDrawer);
      var searchBox = topActions.querySelector('.search-box');
      if (searchBox) topActions.insertBefore(btn, searchBox);
      else topActions.appendChild(btn);
    }

    var menuEl = document.getElementById('composerAgentMenu');
    if (menuEl) {
      menuEl.addEventListener('click', function (ev) {
        var ghBtn = ev.target.closest('[data-gh-dev="1"]');
        if (!ghBtn) return;
        ev.preventDefault();
        ev.stopPropagation();
        menuEl.classList.remove('open');
        activateGithubChatMode(true);
      }, true);
    }

    if (typeof renderAgentLabels === 'function') {
      var prevRenderGh = renderAgentLabels;
      renderAgentLabels = function () {
        prevRenderGh.apply(this, arguments);
        appendGithubMenuOption();
        appendGithubSidebarShortcut();
      };
    }
    appendGithubMenuOption();
    appendGithubSidebarShortcut();
  })();

  /* =====================================================================
     YEMEN AI CHATGPT-STYLE PROJECTS (ISOLATED CHATS) + PLUGINS & CONNECTORS HUB
     ===================================================================== */
  (function initChatGptProjectsAndPlugins() {
    if (typeof window === 'undefined' || window.__yaiProjectsPluginsInit) return;
    window.__yaiProjectsPluginsInit = true;

    var ACTIVE_PROJ_KEY = 'yai_active_project_v1';
    var LOCAL_PROJ_KEY = 'yai_local_projects_v1';
    var LOCAL_PCHATS_KEY = 'yai_local_project_chats_v1';

    var projState = {
      projects: [],
      activeProjectId: null,
      activeProjectChatId: null,
      projectChats: [],
      plugins: [],
      pluginFilter: 'all',
      pluginSearch: '',
      projectsCollapsed: false
    };

    try {
      projState.activeProjectId = localStorage.getItem(ACTIVE_PROJ_KEY) || null;
    } catch (_) {}

    function isArLang() {
      return typeof state === 'undefined' || state.lang !== 'en';
    }

    function esc(s) {
      return String(s == null ? '' : s)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
    }

    function notify(msg, kind) {
      if (typeof showToast === 'function') showToast(msg, kind || 'info');
    }

    function injectStyles() {
      if (document.getElementById('yaiProjectsPluginsStyles')) return;
      var st = document.createElement('style');
      st.id = 'yaiProjectsPluginsStyles';
      st.textContent = [
        '.yai-sb-pill{width:100%;display:flex;align-items:center;gap:9px;padding:9px 11px;border-radius:11px;border:1px solid var(--border);background:var(--surface-2,rgba(255,255,255,0.03));color:var(--text);cursor:pointer;text-align:start;font-family:inherit;font-size:13px;font-weight:600;transition:background .15s,border-color .15s,transform .12s;margin-top:6px;}',
        '.yai-sb-pill:hover{border-color:var(--navy);background:var(--navy-soft);transform:translateY(-1px);}',
        '.yai-sb-pill .yai-pill-sub{display:block;font-size:10.5px;font-weight:400;color:var(--muted);margin-top:1px;line-height:1.25;}',
        '.yai-sb-badge{margin-inline-start:auto;font-size:10.5px;font-weight:700;padding:2px 7px;border-radius:999px;background:var(--navy-soft);color:var(--navy);white-space:nowrap;}',
        '.yai-projects-box{padding:8px 10px 4px;border-bottom:1px solid var(--border);}',
        '.yai-projects-head{display:flex;align-items:center;justify-content:space-between;gap:6px;margin-bottom:6px;}',
        '.yai-projects-title-btn{display:flex;align-items:center;gap:6px;background:none;border:0;color:var(--muted);font-size:11.5px;font-weight:700;cursor:pointer;padding:3px 4px;border-radius:6px;}',
        '.yai-projects-title-btn:hover{color:var(--text);background:var(--navy-soft);}',
        '.yai-proj-add-btn{display:inline-flex;align-items:center;gap:4px;background:var(--navy-soft);color:var(--navy);border:1px solid color-mix(in srgb,var(--navy) 28%,transparent);border-radius:8px;padding:3px 8px;font-size:11px;font-weight:700;cursor:pointer;}',
        '.yai-proj-add-btn:hover{background:var(--navy);color:#fff;}',
        '.yai-proj-item{display:flex;align-items:center;gap:8px;padding:7px 9px;border-radius:9px;cursor:pointer;font-size:12.5px;color:var(--text);border:1px solid transparent;margin-bottom:3px;transition:background .14s,border-color .14s;}',
        '.yai-proj-item:hover{background:var(--navy-soft);}',
        '.yai-proj-item.active{background:var(--navy-soft);border-color:var(--navy);font-weight:700;}',
        '.yai-proj-dot{width:8px;height:8px;border-radius:50%;flex-shrink:0;}',
        '.yai-proj-del{opacity:0.55;background:none;border:0;color:var(--muted);cursor:pointer;padding:2px 5px;border-radius:5px;font-size:12px;}',
        '.yai-proj-del:hover{opacity:1;color:#ef4444;background:rgba(239,68,68,0.12);}',
        '.yai-pchat-wrap{padding:6px 10px;border-bottom:1px solid var(--border);background:color-mix(in srgb,var(--navy) 5%,transparent);}',
        '.yai-pchat-head{display:flex;align-items:center;justify-content:space-between;gap:6px;margin-bottom:6px;}',
        '.yai-proj-banner{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;padding:8px 14px;background:color-mix(in srgb,var(--navy) 10%,var(--surface));border-bottom:1px solid var(--border);font-size:12.5px;}',
        '.yai-proj-banner-actions{display:flex;align-items:center;gap:6px;flex-wrap:wrap;}',
        '.yai-mini-btn{padding:4px 10px;border-radius:8px;border:1px solid var(--border);background:var(--surface);color:var(--text);font-size:11.5px;font-weight:600;cursor:pointer;}',
        '.yai-mini-btn.primary{background:var(--navy);color:#fff;border-color:var(--navy);}',
        'dialog.yai-modal{border:1px solid var(--border);border-radius:18px;padding:0;background:var(--surface,#0f172a);color:var(--text,#f8fafc);max-width:860px;width:calc(100vw - 24px);max-height:88dvh;box-shadow:0 24px 60px rgba(0,0,0,0.45);overflow:hidden;}',
        'dialog.yai-modal::backdrop{background:rgba(2,6,23,0.68);backdrop-filter:blur(5px);}',
        '.yai-modal-head{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:16px 20px;border-bottom:1px solid var(--border);}',
        '.yai-modal-body{padding:16px 20px;overflow-y:auto;max-height:calc(88dvh - 70px);}',
        '.yai-tabs{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px;}',
        '.yai-tab{padding:6px 12px;border-radius:999px;border:1px solid var(--border);background:transparent;color:var(--muted);font-size:12px;font-weight:600;cursor:pointer;}',
        '.yai-tab.active{background:var(--navy);color:#fff;border-color:var(--navy);}',
        '.yai-plugins-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px;}',
        '.yai-plugin-card{border:1px solid var(--border);border-radius:14px;padding:14px;background:var(--surface-2,rgba(255,255,255,0.02));display:flex;flex-direction:column;gap:8px;transition:border-color .15s;}',
        '.yai-plugin-card:hover{border-color:var(--navy);}',
        '.yai-plugin-top{display:flex;align-items:flex-start;justify-content:space-between;gap:8px;}',
        '.yai-plugin-ico{width:34px;height:34px;border-radius:10px;display:grid;place-items:center;background:var(--navy-soft);color:var(--navy);flex-shrink:0;}',
        '.yai-status-pill{font-size:10.5px;font-weight:700;padding:2px 8px;border-radius:999px;}',
        '.yai-status-pill.on{background:rgba(16,185,129,0.15);color:#10b981;}',
        '.yai-status-pill.off{background:rgba(148,163,184,0.16);color:var(--muted);}',
        '.yai-field{width:100%;padding:8px 10px;border-radius:9px;border:1px solid var(--border);background:var(--bg);color:var(--text);font-family:inherit;font-size:12.5px;box-sizing:border-box;}'
      ].join('');
      document.head.appendChild(st);
    }

    function pluginIconSvg(id) {
      var map = {
        google_drive: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="12 2 2 19 7 19 17 2"/><polygon points="22 19 17 19 12 10.5 14.5 6"/><line x1="7" y1="19" x2="22" y2="19"/></svg>',
        github: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 19c-5 1.5-5-2.5-7-3m14 6v-3.87a3.37 3.37 0 0 0-.94-2.61c3.14-.35 6.44-1.54 6.44-7A5.44 5.44 0 0 0 20 4.77 5.07 5.07 0 0 0 19.91 1S18.73.65 16 2.48a13.38 13.38 0 0 0-7 0C6.27.65 5.09 1 5.09 1A5.07 5.07 0 0 0 5 4.77a5.44 5.44 0 0 0-1.5 3.78c0 5.42 3.3 6.61 6.44 7A3.37 3.37 0 0 0 9 18.13V22"/></svg>',
        vercel: '<svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><polygon points="12 3 22 20 2 20"/></svg>',
        render: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="6" rx="2"/><rect x="3" y="14" width="18" height="6" rx="2"/></svg>',
        cloudflare: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9Z"/></svg>',
        supabase: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/><path d="M3 12c0 1.66 4 3 9 3s9-1.34 9-3"/></svg>',
        cyber_defense: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z"/></svg>',
        animation_studio: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="4" width="20" height="16" rx="2"/><polygon points="10 9 16 12 10 15"/></svg>'
      };
      return map[id] || '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4"/></svg>';
    }

    function polishExistingButtons() {
      var isAr = isArLang();
      var tooltips = [
        ['#newChatBtn', isAr ? 'بدء محادثة جديدة مستقلة' : 'Start a new standalone chat'],
        ['#sidebarCyberLauncher', isAr ? 'فتح مركز الأمن السيبراني لفحص الثغرات والسجلات' : 'Open Cyber Defense Center'],
        ['#sidebarAnimLauncher', isAr ? 'فتح استوديو توليد الرسوم المتحركة SVG/Lottie' : 'Open Animation Studio'],
        ['#sidebarGithubLauncher', isAr ? 'ربط وتصفح مستودعات GitHub والتطوير والدمج' : 'Connect & develop GitHub repos'],
        ['#openSettingsBtn', isAr ? 'إعدادات الحساب والمظهر واللغة' : 'Account, theme & language settings'],
        ['#accountFooterBtn', isAr ? 'إدارة الحساب وتسجيل الدخول أو Google Drive' : 'Manage account & Google Drive sync']
      ];
      tooltips.forEach(function (pair) {
        var node = document.querySelector(pair[0]);
        if (node) {
          node.title = pair[1];
          node.setAttribute('aria-label', pair[1]);
        }
      });
    }

    async function loadPlugins() {
      try {
        var res = await fetch('/api/capabilities/plugins', { credentials: 'include' });
        if (res.ok) {
          var data = await res.json();
          projState.plugins = data.plugins || [];
          updatePluginsBadge();
        }
      } catch (_) {}
    }

    function updatePluginsBadge() {
      var badge = document.getElementById('yaiPluginsCountBadge');
      if (!badge) return;
      var connectedCount = projState.plugins.filter(function (p) { return p.connected; }).length;
      var isAr = isArLang();
      badge.textContent = connectedCount + (isAr ? ' متصل' : ' active');
    }

    function ensureSidebarPluginsButton() {
      var topActions = document.querySelector('.sidebar-top-actions');
      if (!topActions) return;
      var old = document.getElementById('sidebarPluginsLauncher');
      if (old) old.remove();
      var isAr = isArLang();
      var btn = document.createElement('button');
      btn.id = 'sidebarPluginsLauncher';
      btn.type = 'button';
      btn.className = 'yai-sb-pill';
      btn.title = isAr
        ? 'مركز المكونات الإضافية: ربط Google Drive، GitHub، Vercel، Render، Cloudflare، وأدوات الذكاء'
        : 'Plugins & Connectors Hub: Google Drive, GitHub, Vercel, Render, Cloudflare & AI Tools';
      btn.innerHTML =
        '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 22v-5"/><path d="M9 8V2"/><path d="M15 8V2"/><path d="M18 8v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V8Z"/></svg>' +
        '<div style="min-width:0;flex:1;">' +
          '<div>' + (isAr ? 'المكونات الإضافية' : 'Plugins & Connectors') + '</div>' +
          '<span class="yai-pill-sub">' + (isAr ? 'Drive · GitHub · Vercel · Render' : 'Drive · GitHub · Vercel · Render') + '</span>' +
        '</div>' +
        '<span id="yaiPluginsCountBadge" class="yai-sb-badge">...</span>';
      btn.addEventListener('click', openPluginsHubModal);
      var searchBox = topActions.querySelector('.search-box');
      if (searchBox) topActions.insertBefore(btn, searchBox);
      else topActions.appendChild(btn);
      updatePluginsBadge();
    }

    function openPluginsHubModal() {
      var existing = document.getElementById('yaiPluginsDialog');
      if (existing) existing.remove();
      var isAr = isArLang();
      var dlg = document.createElement('dialog');
      dlg.id = 'yaiPluginsDialog';
      dlg.className = 'yai-modal';
      dlg.dir = isAr ? 'rtl' : 'ltr';
      dlg.setAttribute('aria-label', isAr ? 'مركز المكونات الإضافية والربط' : 'Plugins & Connectors Hub');
      dlg.innerHTML =
        '<div class="yai-modal-head">' +
          '<div>' +
            '<strong style="font-size:16px;">🧩 ' + (isAr ? 'المكونات الإضافية والربط السحابي' : 'Plugins & Connectors Hub') + '</strong>' +
            '<div style="font-size:12px;color:var(--muted);margin-top:2px;">' + (isAr ? 'اربط حساباتك السحابية (Google Drive، GitHub، Vercel، Render، Cloudflare) واستخدم الأدوات المدمجة في مكان واحد.' : 'Connect Google Drive, GitHub, Vercel, Render, Cloudflare, and built-in tools in one place.') + '</div>' +
          '</div>' +
          '<button type="button" id="yaiPluginsCloseBtn" class="icon-btn" aria-label="إغلاق">✕</button>' +
        '</div>' +
        '<div class="yai-modal-body">' +
          '<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;justify-content:space-between;margin-bottom:12px;">' +
            '<div class="yai-tabs" id="yaiPluginsTabs" style="display:flex;flex-wrap:wrap;gap:6px;">' +
              '<button type="button" class="yai-tab active" data-pcat="all">' + (isAr ? 'الكل' : 'All') + '</button>' +
              '<button type="button" class="yai-tab" data-pcat="programming">' + (isAr ? 'البرمجة' : 'Programming') + '</button>' +
              '<button type="button" class="yai-tab" data-pcat="design">' + (isAr ? 'التصميم' : 'Design') + '</button>' +
              '<button type="button" class="yai-tab" data-pcat="ai">' + (isAr ? 'الذكاء الاصطناعي' : 'AI') + '</button>' +
              '<button type="button" class="yai-tab" data-pcat="storage">' + (isAr ? 'التخزين والبيانات' : 'Storage & DB') + '</button>' +
              '<button type="button" class="yai-tab" data-pcat="deploy">' + (isAr ? 'الاستضافة والنشر' : 'Hosting & Deploy') + '</button>' +
              '<button type="button" class="yai-tab" data-pcat="security">' + (isAr ? 'الأمن السيبراني' : 'Security') + '</button>' +
              '<button type="button" class="yai-tab" data-pcat="productivity">' + (isAr ? 'الإنتاجية والتجارة' : 'Productivity') + '</button>' +
              '<button type="button" class="yai-tab" data-pcat="analytics">' + (isAr ? 'التحليلات' : 'Analytics') + '</button>' +
              '<button type="button" class="yai-tab" data-pcat="builtin">' + (isAr ? 'أدوات المنصة' : 'Platform Tools') + '</button>' +
            '</div>' +
            '<input id="yaiPluginSearchInp" class="yai-field" style="max-width:230px;" type="search" placeholder="' + (isAr ? 'ابحث عن مكون إضافي...' : 'Search plugins...') + '" />' +
          '</div>' +
          '<div id="yaiPluginsGrid" class="yai-plugins-grid"></div>' +
        '</div>';
      document.body.appendChild(dlg);

      dlg.addEventListener('click', function (e) {
        if (e.target === dlg) dlg.close();
      });
      dlg.addEventListener('close', function () { dlg.remove(); });
      dlg.querySelector('#yaiPluginsCloseBtn').addEventListener('click', function () { dlg.close(); });
      dlg.querySelector('#yaiPluginSearchInp').addEventListener('input', function (e) {
        projState.pluginSearch = e.target.value || '';
        renderPluginsGrid();
      });
      dlg.querySelector('#yaiPluginsTabs').addEventListener('click', function (e) {
        var tab = e.target.closest('[data-pcat]');
        if (!tab) return;
        projState.pluginFilter = tab.getAttribute('data-pcat');
        dlg.querySelectorAll('#yaiPluginsTabs .yai-tab').forEach(function (t) {
          t.classList.toggle('active', t === tab);
        });
        renderPluginsGrid();
      });

      dlg.showModal();
      loadPlugins().then(renderPluginsGrid);
    }

    function renderPluginsGrid() {
      var grid = document.getElementById('yaiPluginsGrid');
      if (!grid) return;
      var isAr = isArLang();
      var q = (projState.pluginSearch || '').trim().toLowerCase();
      var cat = projState.pluginFilter || 'all';
      var list = projState.plugins.filter(function (p) {
        if (cat !== 'all' && p.category !== cat) return false;
        if (!q) return true;
        return (p.name_ar + ' ' + p.name_en + ' ' + p.desc_ar + ' ' + p.desc_en).toLowerCase().includes(q);
      });

      if (!list.length) {
        grid.innerHTML = '<p style="color:var(--muted);grid-column:1/-1;">' + (isAr ? 'لا توجد مكونات مطابقة.' : 'No matching plugins found.') + '</p>';
        return;
      }

      grid.innerHTML = list.map(function (p) {
        var name = isAr ? p.name_ar : p.name_en;
        var desc = isAr ? p.desc_ar : p.desc_en;
        var badge = p.connected
          ? '<span class="yai-status-pill on">' + (isAr ? 'متصل ✓' : 'Connected ✓') + '</span>'
          : '<span class="yai-status-pill off">' + (isAr ? 'غير متصل' : 'Not connected') + '</span>';

        var extraMeta = '';
        if (p.kind === 'token_form' && p.connected) {
          extraMeta = '<div style="font-size:11px;color:var(--muted);">' +
            (p.project_name ? ('<div>📁 ' + esc(p.project_name) + '</div>') : '') +
            (p.endpoint ? ('<div>🔗 ' + esc(p.endpoint) + '</div>') : '') +
            (p.token_masked ? ('<div>🔑 ' + esc(p.token_masked) + '</div>') : '') +
          '</div>';
        }

        var actionHtml = '';
        if (p.kind === 'oauth') {
          actionHtml = '<button type="button" class="yai-mini-btn primary" data-paction="oauth" data-pid="' + esc(p.id) + '">' + esc(isAr ? p.action_label_ar : p.action_label_en) + '</button>';
        } else if (p.kind === 'workspace' || p.kind === 'launcher') {
          actionHtml = '<button type="button" class="yai-mini-btn primary" data-paction="launch" data-pid="' + esc(p.id) + '">' + esc(isAr ? p.action_label_ar : p.action_label_en) + '</button>';
        } else if (p.kind === 'command') {
          actionHtml = '<button type="button" class="yai-mini-btn primary" data-paction="cmd" data-pid="' + esc(p.id) + '" data-cmd="' + esc(p.command || '') + '">' + esc(isAr ? p.action_label_ar : p.action_label_en) + '</button>';
        } else if (p.kind === 'token_form' || p.kind === 'oauth_or_token') {
          var authLink = p.auth_url
            ? '<a href="' + esc(p.auth_url) + '" target="_blank" rel="noopener noreferrer" class="yai-mini-btn" style="text-decoration:none;">' + (isAr ? '↗ توكن رسمي' : '↗ Official Token') + '</a>'
            : '';
          actionHtml =
            '<div style="display:flex;gap:6px;flex-wrap:wrap;">' +
              '<button type="button" class="yai-mini-btn primary" data-paction="toggle-form" data-pid="' + esc(p.id) + '">' + (p.connected ? (isAr ? 'تحديث الربط' : 'Update') : (isAr ? 'ربط الآن' : 'Connect')) + '</button>' +
              authLink +
              (p.connected ? '<button type="button" class="yai-mini-btn" data-paction="disconnect" data-pid="' + esc(p.id) + '">' + (isAr ? 'فصل' : 'Disconnect') + '</button>' : '') +
            '</div>' +
            '<form id="pform-' + esc(p.id) + '" data-pform="' + esc(p.id) + '" style="display:none;flex-direction:column;gap:6px;margin-top:6px;">' +
              '<input name="project_name" class="yai-field" placeholder="' + (isAr ? 'اسم المشروع / الخدمة' : 'Project / Service name') + '" value="' + esc(p.project_name || '') + '" />' +
              '<input name="endpoint" class="yai-field" placeholder="' + (isAr ? 'رابط المشروع أو الحساب (اختياري)' : 'Project URL or Account ID') + '" value="' + esc(p.endpoint || '') + '" />' +
              '<input name="token" type="password" class="yai-field" placeholder="' + (isAr ? 'API Token (يُحفظ مشفراً/مخفياً)' : 'API Token') + '" />' +
              '<button type="submit" class="yai-mini-btn primary">' + (isAr ? 'حفظ والربط' : 'Save & Connect') + '</button>' +
            '</form>';
        }

        var icoHtml = p.icon_url
          ? '<img src="' + esc(p.icon_url) + '" alt="' + esc(name) + '" width="22" height="22" loading="lazy" style="object-fit:contain;border-radius:4px;" onerror="this.style.display=\'none\'" />'
          : pluginIconSvg(p.id);
        var icoStyle = p.icon_url ? ' style="background:#ffffff;border:1px solid rgba(148,163,184,0.35);padding:4px;border-radius:8px;"' : '';
        var catTag = p.category_ar ? ('<span style="font-size:10.5px;color:var(--muted);margin-inline-start:4px;">· ' + esc(p.category_ar) + '</span>') : '';

        return (
          '<article class="yai-plugin-card">' +
            '<div class="yai-plugin-top">' +
              '<div style="display:flex;align-items:center;gap:9px;min-width:0;">' +
                '<div class="yai-plugin-ico"' + icoStyle + '>' + icoHtml + '</div>' +
                '<div style="min-width:0;"><strong style="font-size:13.5px;line-height:1.25;">' + esc(name) + '</strong>' + catTag + '</div>' +
              '</div>' +
              badge +
            '</div>' +
            '<p style="margin:0;font-size:12px;color:var(--muted);line-height:1.45;flex:1;">' + esc(desc) + '</p>' +
            extraMeta +
            actionHtml +
          '</article>'
        );
      }).join('');

      grid.onclick = async function (ev) {
        var btn = ev.target.closest('[data-paction]');
        if (!btn) return;
        var action = btn.getAttribute('data-paction');
        var pid = btn.getAttribute('data-pid');
        var dlg = document.getElementById('yaiPluginsDialog');

        if (action === 'oauth' && pid === 'google_drive') {
          var pObj = projState.plugins.find(function (x) { return x.id === 'google_drive'; });
          if (pObj && pObj.connected) {
            try {
              var wRes = await fetch('/api/drive/workspace', { credentials: 'include' });
              notify(wRes.ok ? (isAr ? 'تم التحقق من مزامنة Google Drive بنجاح.' : 'Google Drive sync verified.') : (isAr ? 'أعد ربط Google Drive.' : 'Reconnect Google Drive.'), wRes.ok ? 'success' : 'error');
            } catch (_) {}
          } else {
            window.location.href = '/api/auth/google/login?next=/assistant';
          }
          return;
        }
        if (action === 'launch') {
          if (dlg) dlg.close();
          if (pid === 'github' && typeof openGitHubWorkspaceDrawer === 'function') openGitHubWorkspaceDrawer();
          else if (pid === 'cyber_defense' && typeof openCyberWorkspaceDrawer === 'function') openCyberWorkspaceDrawer();
          else if (pid === 'animation_studio' && typeof openAnimStudioDrawer === 'function') openAnimStudioDrawer();
          else {
            var fallback = document.getElementById(pid === 'github' ? 'sidebarGithubLauncher' : pid === 'cyber_defense' ? 'sidebarCyberLauncher' : 'sidebarAnimLauncher');
            if (fallback) fallback.click();
          }
          return;
        }
        if (action === 'cmd') {
          if (dlg) dlg.close();
          var inp = document.getElementById('composerInput');
          if (inp) {
            inp.value = btn.getAttribute('data-cmd') || '';
            inp.focus();
            inp.dispatchEvent(new Event('input', { bubbles: true }));
          }
          return;
        }
        if (action === 'toggle-form') {
          var form = document.getElementById('pform-' + pid);
          if (form) form.style.display = form.style.display === 'none' ? 'flex' : 'none';
          return;
        }
        if (action === 'disconnect') {
          await fetch('/api/capabilities/plugins/disconnect', {
            method: 'POST',
            credentials: 'include',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ plugin_id: pid })
          });
          await loadPlugins();
          renderPluginsGrid();
          notify(isAr ? 'تم فصل المكون بنجاح.' : 'Plugin disconnected.', 'info');
        }
      };

      grid.onsubmit = async function (ev) {
        var form = ev.target.closest('[data-pform]');
        if (!form) return;
        ev.preventDefault();
        var pid = form.getAttribute('data-pform');
        var fd = new FormData(form);
        var res = await fetch('/api/capabilities/plugins/connect', {
          method: 'POST',
          credentials: 'include',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            plugin_id: pid,
            project_name: fd.get('project_name') || '',
            endpoint: fd.get('endpoint') || '',
            token: fd.get('token') || ''
          })
        });
        if (!res.ok) {
          var err = await res.json().catch(function () { return {}; });
          notify(err.detail || (isAr ? 'تعذر حفظ الربط.' : 'Could not save connection.'), 'error');
          return;
        }
        await loadPlugins();
        renderPluginsGrid();
        notify(isAr ? 'تم ربط المكون وحفظ الإعدادات بنجاح!' : 'Plugin connected!', 'success');
      };
    }

    /* ── Projects (with isolated chats) ─────────────────────────────── */

    function readLocalProjects() {
      try { return JSON.parse(localStorage.getItem(LOCAL_PROJ_KEY) || '[]'); } catch (_) { return []; }
    }
    function writeLocalProjects(arr) {
      try { localStorage.setItem(LOCAL_PROJ_KEY, JSON.stringify(arr)); } catch (_) {}
    }
    function readLocalProjectChats(pid) {
      try {
        var all = JSON.parse(localStorage.getItem(LOCAL_PCHATS_KEY) || '{}');
        return all[pid] || [];
      } catch (_) { return []; }
    }
    function writeLocalProjectChats(pid, chats) {
      try {
        var all = JSON.parse(localStorage.getItem(LOCAL_PCHATS_KEY) || '{}');
        all[pid] = chats;
        localStorage.setItem(LOCAL_PCHATS_KEY, JSON.stringify(all));
      } catch (_) {}
    }

    async function loadProjects() {
      try {
        var res = await fetch('/api/capabilities/projects', { credentials: 'include' });
        if (res.ok) {
          var data = await res.json();
          projState.projects = data.projects || [];
          writeLocalProjects(projState.projects);
        } else {
          projState.projects = readLocalProjects();
        }
      } catch (_) {
        projState.projects = readLocalProjects();
      }
      renderProjectsSidebar();
      if (projState.activeProjectId) {
        var exists = projState.projects.some(function (p) { return p.id === projState.activeProjectId; });
        if (exists) await selectProject(projState.activeProjectId, true);
        else exitProjectMode();
      }
    }

    function ensureProjectsContainer() {
      var sbList = document.getElementById('sidebarList');
      if (!sbList || !sbList.parentElement) return null;
      var box = document.getElementById('yaiProjectsBox');
      if (!box) {
        box = document.createElement('section');
        box.id = 'yaiProjectsBox';
        box.className = 'yai-projects-box';
        box.setAttribute('aria-label', isArLang() ? 'المشاريع' : 'Projects');
        sbList.parentElement.insertBefore(box, sbList);
      }
      var pchatBox = document.getElementById('yaiProjectChatsBox');
      if (!pchatBox) {
        pchatBox = document.createElement('section');
        pchatBox.id = 'yaiProjectChatsBox';
        pchatBox.className = 'yai-pchat-wrap';
        pchatBox.style.display = 'none';
        sbList.parentElement.insertBefore(pchatBox, sbList);
      }
      return box;
    }

    function renderProjectsSidebar() {
      var box = ensureProjectsContainer();
      if (!box) return;
      var isAr = isArLang();
      var listHtml = '';
      if (!projState.projectsCollapsed) {
        if (!projState.projects.length) {
          listHtml = '<div style="font-size:11.5px;color:var(--muted);padding:4px 6px;">' + (isAr ? 'أنشئ مشروعاً لعزل محادثاته وملفاته.' : 'Create a project for isolated chats.') + '</div>';
        } else {
          listHtml = projState.projects.map(function (p) {
            var active = projState.activeProjectId === p.id;
            return (
              '<div class="yai-proj-item ' + (active ? 'active' : '') + '" data-select-proj="' + esc(p.id) + '" title="' + esc(p.description || p.name) + '">' +
                '<span class="yai-proj-dot" style="background:' + esc(p.color || '#1E3A8A') + ';"></span>' +
                '<span style="flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">📁 ' + esc(p.name) + '</span>' +
                '<span style="font-size:10.5px;color:var(--muted);">' + (p.chat_count || 0) + '</span>' +
                '<button type="button" class="yai-proj-del" data-del-proj="' + esc(p.id) + '" title="' + (isAr ? 'حذف المشروع' : 'Delete project') + '">✕</button>' +
              '</div>'
            );
          }).join('');
        }
      }

      box.innerHTML =
        '<div class="yai-projects-head">' +
          '<button type="button" id="yaiToggleProjectsBtn" class="yai-projects-title-btn" title="' + (isAr ? 'إظهار/إخفاء المشاريع' : 'Toggle projects') + '">' +
            '<span>' + (projState.projectsCollapsed ? '▸' : '▾') + '</span>' +
            '<span>📁 ' + (isAr ? 'المشاريع' : 'Projects') + '</span>' +
          '</button>' +
          '<button type="button" id="yaiNewProjectBtn" class="yai-proj-add-btn" title="' + (isAr ? 'إنشاء مشروع جديد بمحادثات معزولة' : 'Create new isolated project') + '">＋ ' + (isAr ? 'مشروع' : 'New') + '</button>' +
        '</div>' +
        listHtml;

      box.querySelector('#yaiToggleProjectsBtn').addEventListener('click', function () {
        projState.projectsCollapsed = !projState.projectsCollapsed;
        renderProjectsSidebar();
      });
      box.querySelector('#yaiNewProjectBtn').addEventListener('click', openNewProjectModal);
      box.onclick = async function (ev) {
        var delBtn = ev.target.closest('[data-del-proj]');
        if (delBtn) {
          ev.stopPropagation();
          var delId = delBtn.getAttribute('data-del-proj');
          await fetch('/api/capabilities/projects/' + encodeURIComponent(delId), { method: 'DELETE', credentials: 'include' }).catch(function () {});
          projState.projects = projState.projects.filter(function (x) { return x.id !== delId; });
          writeLocalProjects(projState.projects);
          if (projState.activeProjectId === delId) exitProjectMode();
          renderProjectsSidebar();
          return;
        }
        var row = ev.target.closest('[data-select-proj]');
        if (row) {
          var pid = row.getAttribute('data-select-proj');
          if (projState.activeProjectId === pid) exitProjectMode();
          else await selectProject(pid, false);
        }
      };
    }

    function openNewProjectModal() {
      var old = document.getElementById('yaiNewProjDialog');
      if (old) old.remove();
      var isAr = isArLang();
      var dlg = document.createElement('dialog');
      dlg.id = 'yaiNewProjDialog';
      dlg.className = 'yai-modal';
      dlg.style.maxWidth = '480px';
      dlg.dir = isAr ? 'rtl' : 'ltr';
      dlg.innerHTML =
        '<div class="yai-modal-head">' +
          '<strong>📁 ' + (isAr ? 'إنشاء مشروع جديد (محادثات معزولة)' : 'Create New Project') + '</strong>' +
          '<button type="button" id="yaiCloseProjModal" class="icon-btn">✕</button>' +
        '</div>' +
        '<form id="yaiCreateProjForm" class="yai-modal-body" style="display:flex;flex-direction:column;gap:10px;">' +
          '<label style="font-size:12.5px;font-weight:600;">' + (isAr ? 'اسم المشروع' : 'Project Name') +
            '<input name="name" class="yai-field" required placeholder="' + (isAr ? 'مثال: تطبيق متجر Yemen AI' : 'e.g. Yemen AI Storefront') + '" />' +
          '</label>' +
          '<label style="font-size:12.5px;font-weight:600;">' + (isAr ? 'وصف مختصر' : 'Description') +
            '<input name="description" class="yai-field" placeholder="' + (isAr ? 'هدف المشروع ونطاقه...' : 'Project scope...') + '" />' +
          '</label>' +
          '<label style="font-size:12.5px;font-weight:600;">' + (isAr ? 'تعليمات المشروع الخاصة (System Prompt)' : 'Project Instructions') +
            '<textarea name="system_prompt" class="yai-field" rows="3" placeholder="' + (isAr ? 'مثال: التزم بـ FastAPI وReact واكتب ردوداً مختصرة...' : 'Custom instructions for all chats in this project...') + '"></textarea>' +
          '</label>' +
          '<label style="font-size:12.5px;font-weight:600;">' + (isAr ? 'مستودع GitHub مرتبط (اختياري)' : 'Linked GitHub Repo (optional)') +
            '<input name="linked_repo" class="yai-field" placeholder="owner/repo" />' +
          '</label>' +
          '<div style="display:flex;gap:8px;justify-content:flex-end;margin-top:4px;">' +
            '<button type="button" id="yaiCancelProjBtn" class="yai-mini-btn">' + (isAr ? 'إلغاء' : 'Cancel') + '</button>' +
            '<button type="submit" class="yai-mini-btn primary">' + (isAr ? 'إنشاء المشروع' : 'Create Project') + '</button>' +
          '</div>' +
        '</form>';
      document.body.appendChild(dlg);
      dlg.addEventListener('click', function (e) { if (e.target === dlg) dlg.close(); });
      dlg.addEventListener('close', function () { dlg.remove(); });
      dlg.querySelector('#yaiCloseProjModal').onclick = function () { dlg.close(); };
      dlg.querySelector('#yaiCancelProjBtn').onclick = function () { dlg.close(); };
      dlg.querySelector('#yaiCreateProjForm').onsubmit = async function (ev) {
        ev.preventDefault();
        var fd = new FormData(ev.target);
        var payload = {
          name: (fd.get('name') || '').trim(),
          description: (fd.get('description') || '').trim(),
          system_prompt: (fd.get('system_prompt') || '').trim(),
          linked_repo: (fd.get('linked_repo') || '').trim()
        };
        if (!payload.name) return;
        var created = null;
        try {
          var res = await fetch('/api/capabilities/projects', {
            method: 'POST',
            credentials: 'include',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
          });
          if (res.ok) created = (await res.json()).project;
        } catch (_) {}
        if (!created) {
          created = Object.assign({ id: 'proj-' + Date.now(), chat_count: 0, color: '#1E3A8A' }, payload);
        }
        projState.projects.unshift(created);
        writeLocalProjects(projState.projects);
        dlg.close();
        renderProjectsSidebar();
        await selectProject(created.id, false);
        notify(isAr ? 'تم إنشاء المشروع المعزول بنجاح!' : 'Isolated project created!', 'success');
      };
      dlg.showModal();
    }

    async function selectProject(projectId, keepChat) {
      projState.activeProjectId = projectId;
      try { localStorage.setItem(ACTIVE_PROJ_KEY, projectId); } catch (_) {}
      try {
        var res = await fetch('/api/capabilities/projects/' + encodeURIComponent(projectId) + '/chats', { credentials: 'include' });
        if (res.ok) {
          projState.projectChats = (await res.json()).chats || [];
          writeLocalProjectChats(projectId, projState.projectChats);
        } else {
          projState.projectChats = readLocalProjectChats(projectId);
        }
      } catch (_) {
        projState.projectChats = readLocalProjectChats(projectId);
      }
      if (!keepChat) {
        projState.activeProjectChatId = projState.projectChats[0] ? projState.projectChats[0].id : null;
      }
      renderProjectsSidebar();
      renderProjectWorkspaceUI();
    }

    function exitProjectMode() {
      projState.activeProjectId = null;
      projState.activeProjectChatId = null;
      projState.projectChats = [];
      try { localStorage.removeItem(ACTIVE_PROJ_KEY); } catch (_) {}
      var pchatBox = document.getElementById('yaiProjectChatsBox');
      if (pchatBox) pchatBox.style.display = 'none';
      var sbList = document.getElementById('sidebarList');
      if (sbList) sbList.style.display = '';
      var banner = document.getElementById('yaiActiveProjectBanner');
      if (banner) banner.remove();
      renderProjectsSidebar();
    }

    function renderProjectWorkspaceUI() {
      var proj = projState.projects.find(function (p) { return p.id === projState.activeProjectId; });
      if (!proj) { exitProjectMode(); return; }
      var isAr = isArLang();
      var sbList = document.getElementById('sidebarList');
      var pchatBox = document.getElementById('yaiProjectChatsBox');
      if (sbList) sbList.style.display = 'none';
      if (pchatBox) {
        pchatBox.style.display = 'block';
        pchatBox.innerHTML =
          '<div class="yai-pchat-head">' +
            '<strong style="font-size:11.5px;color:var(--navy);">📁 ' + esc(proj.name) + '</strong>' +
            '<div style="display:flex;gap:4px;">' +
              '<button type="button" id="yaiNewProjChatBtn" class="yai-proj-add-btn" title="' + (isAr ? 'محادثة معزولة جديدة داخل المشروع' : 'New isolated project chat') + '">＋</button>' +
              '<button type="button" id="yaiExitProjSbBtn" class="yai-mini-btn" style="padding:2px 6px;font-size:10.5px;" title="' + (isAr ? 'العودة للمحادثات العامة' : 'Back to all chats') + '">' + (isAr ? 'الكل' : 'All') + '</button>' +
            '</div>' +
          '</div>' +
          (projState.projectChats.length
            ? projState.projectChats.map(function (c) {
                var act = c.id === projState.activeProjectChatId;
                return '<div class="chat-item ' + (act ? 'active' : '') + '" data-open-pchat="' + esc(c.id) + '"><span class="chat-item-title">💬 ' + esc(c.title) + '</span></div>';
              }).join('')
            : '<div style="font-size:11.5px;color:var(--muted);padding:4px 2px;">' + (isAr ? 'لا توجد محادثات في هذا المشروع بعد.' : 'No chats in this project yet.') + '</div>');

        pchatBox.querySelector('#yaiNewProjChatBtn').onclick = startNewProjectChat;
        pchatBox.querySelector('#yaiExitProjSbBtn').onclick = exitProjectMode;
        pchatBox.onclick = function (ev) {
          var item = ev.target.closest('[data-open-pchat]');
          if (!item) return;
          projState.activeProjectChatId = item.getAttribute('data-open-pchat');
          renderProjectWorkspaceUI();
          var chat = projState.projectChats.find(function (x) { return x.id === projState.activeProjectChatId; });
          if (chat && typeof state !== 'undefined' && Array.isArray(chat.messages)) {
            if (typeof startFresh === 'function') startFresh();
            var wrap = document.getElementById('messagesWrap');
            var wel = document.getElementById('welcomeScreen');
            if (wel) wel.style.display = 'none';
            if (wrap) {
              wrap.style.display = 'block';
              wrap.innerHTML = chat.messages.map(function (m) {
                var isUser = m.role === 'user';
                return '<div class="msg-row ' + (isUser ? 'user' : 'assistant') + '"><div class="msg-bubble">' + esc(m.content || '') + '</div></div>';
              }).join('');
            }
          }
        };
      }

      var viewport = document.getElementById('chatViewport');
      if (viewport && viewport.parentElement) {
        var banner = document.getElementById('yaiActiveProjectBanner');
        if (!banner) {
          banner = document.createElement('div');
          banner.id = 'yaiActiveProjectBanner';
          banner.className = 'yai-proj-banner';
          viewport.parentElement.insertBefore(banner, viewport);
        }
        banner.innerHTML =
          '<div style="display:flex;align-items:center;gap:8px;min-width:0;">' +
            '<span>📁</span>' +
            '<strong>' + esc(proj.name) + '</strong>' +
            '<span style="font-size:11px;color:var(--muted);">' + (isAr ? 'بيئة مشروع معزولة' : 'Isolated project workspace') + '</span>' +
            (proj.linked_repo ? '<span class="yai-sb-badge">🔗 ' + esc(proj.linked_repo) + '</span>' : '') +
          '</div>' +
          '<div class="yai-proj-banner-actions">' +
            '<button type="button" id="yaiBannerNewChat" class="yai-mini-btn primary">＋ ' + (isAr ? 'محادثة جديدة بالمشروع' : 'New Project Chat') + '</button>' +
            '<button type="button" id="yaiBannerExit" class="yai-mini-btn">' + (isAr ? 'خروج من المشروع' : 'Exit Project') + '</button>' +
          '</div>';
        banner.querySelector('#yaiBannerNewChat').onclick = startNewProjectChat;
        banner.querySelector('#yaiBannerExit').onclick = exitProjectMode;
      }
    }

    function startNewProjectChat() {
      projState.activeProjectChatId = null;
      if (typeof startFresh === 'function') startFresh();
      renderProjectWorkspaceUI();
      var inp = document.getElementById('composerInput');
      if (inp) inp.focus();
    }

    window.__yaiGetActiveProjectContext = function () {
      if (!projState.activeProjectId) return null;
      return projState.projects.find(function (p) { return p.id === projState.activeProjectId; }) || null;
    };

    window.__yaiRecordProjectMessage = async function (userText, assistantText) {
      if (!projState.activeProjectId) return;
      var pid = projState.activeProjectId;
      var existing = projState.projectChats.find(function (c) { return c.id === projState.activeProjectChatId; });
      var msgs = existing ? (existing.messages || []).slice() : [];
      if (userText) msgs.push({ role: 'user', content: userText });
      if (assistantText) msgs.push({ role: 'assistant', content: assistantText });
      var title = (existing && existing.title) || (userText || 'محادثة مشروع').slice(0, 48);
      try {
        var res = await fetch('/api/capabilities/projects/' + encodeURIComponent(pid) + '/chats', {
          method: 'POST',
          credentials: 'include',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ chat_id: projState.activeProjectChatId, title: title, messages: msgs })
        });
        if (res.ok) {
          var saved = (await res.json()).chat;
          projState.activeProjectChatId = saved.id;
          var idx = projState.projectChats.findIndex(function (x) { return x.id === saved.id; });
          if (idx >= 0) projState.projectChats[idx] = saved;
          else projState.projectChats.unshift(saved);
          writeLocalProjectChats(pid, projState.projectChats);
          renderProjectWorkspaceUI();
        }
      } catch (_) {}
    };

    if (typeof renderAgentLabels === 'function') {
      var prevRenderPP = renderAgentLabels;
      renderAgentLabels = function () {
        prevRenderPP.apply(this, arguments);
        ensureSidebarPluginsButton();
        renderProjectsSidebar();
        polishExistingButtons();
      };
    }

    injectStyles();
    ensureSidebarPluginsButton();
    polishExistingButtons();
    loadPlugins();
    loadProjects();
  })();

  /* =====================================================================
     LIVE OPEN-SOURCE TOOLS RUNNER (URL, SEO, DNS/SSL, SAST, OSV, Nmap, IOC)
     ===================================================================== */
  (function initLiveToolsRunnerUI() {
    if (typeof window === 'undefined' || window.__yaiLiveToolsInit) return;
    window.__yaiLiveToolsInit = true;

    var toolsCatalog = [];
    var selectedToolId = 'web_security_scan';
    var lastReport = null;

    function isArLang() {
      return typeof state === 'undefined' || state.lang !== 'en';
    }
    function esc(s) {
      return String(s == null ? '' : s)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
    }

    function ensureLiveToolsStyles() {
      if (document.getElementById('yaiLiveToolsStyles')) return;
      var st = document.createElement('style');
      st.id = 'yaiLiveToolsStyles';
      st.textContent = [
        '.yai-tools-split{display:grid;grid-template-columns:250px 1fr;gap:14px;min-height:420px;}',
        '@media(max-width:760px){.yai-tools-split{grid-template-columns:1fr;}}',
        '.yai-tool-list{display:flex;flex-direction:column;gap:6px;}',
        '.yai-tool-btn{display:flex;flex-direction:column;gap:2px;padding:9px 11px;border-radius:11px;border:1px solid var(--border);background:var(--surface-2,rgba(255,255,255,0.02));color:var(--text);text-align:start;cursor:pointer;font-family:inherit;transition:border-color .15s,background .15s;}',
        '.yai-tool-btn:hover,.yai-tool-btn.active{border-color:var(--navy);background:var(--navy-soft);}',
        '.yai-wait-box{border:1px solid var(--border);border-radius:14px;padding:16px;background:color-mix(in srgb,var(--navy) 7%,var(--surface));display:flex;flex-direction:column;gap:10px;}',
        '.yai-progress-track{height:8px;border-radius:999px;background:rgba(148,163,184,0.2);overflow:hidden;}',
        '.yai-progress-bar{height:100%;width:35%;border-radius:999px;background:linear-gradient(90deg,var(--navy),#10b981);animation:yaiIndeterminate 1.4s ease-in-out infinite;}',
        '@keyframes yaiIndeterminate{0%{transform:translateX(-110%);}100%{transform:translateX(320%);}}',
        '.yai-step-row{display:flex;align-items:center;gap:8px;font-size:12px;color:var(--muted);}',
        '.yai-step-row.active{color:var(--text);font-weight:700;}',
        '.yai-step-row.done{color:#10b981;}',
        '.yai-report-head{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;padding:12px 14px;border-radius:12px;border:1px solid var(--border);background:var(--surface-2,rgba(255,255,255,0.03));}',
        '.yai-score-badge{font-size:18px;font-weight:800;padding:6px 14px;border-radius:12px;background:rgba(16,185,129,0.16);color:#10b981;}',
        '.yai-finding{border-inline-start:3px solid #64748b;border-radius:10px;padding:10px 12px;background:var(--surface-2,rgba(255,255,255,0.02));border-top:1px solid var(--border);border-bottom:1px solid var(--border);border-inline-end:1px solid var(--border);}',
        '.yai-finding.critical,.yai-finding.high{border-inline-start-color:#ef4444;}',
        '.yai-finding.medium{border-inline-start-color:#f59e0b;}',
        '.yai-finding.low{border-inline-start-color:#3b82f6;}'
      ].join('');
      document.head.appendChild(st);
    }

    function ensureSidebarLiveToolsButton() {
      var topActions = document.querySelector('.sidebar-top-actions');
      if (!topActions) return;
      var old = document.getElementById('sidebarLiveToolsLauncher');
      if (old) old.remove();
      var isAr = isArLang();
      var btn = document.createElement('button');
      btn.id = 'sidebarLiveToolsLauncher';
      btn.type = 'button';
      btn.className = 'yai-sb-pill';
      btn.title = isAr
        ? 'تشغيل أدوات الفحص المفتوحة المصدر مباشرة (أمن الويب، SEO، DNS، SAST، OSV، Nmap)'
        : 'Run live open-source tools directly (Web Security, SEO, DNS, SAST, OSV, Nmap)';
      btn.innerHTML =
        '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/></svg>' +
        '<div style="min-width:0;flex:1;">' +
          '<div>' + (isAr ? 'الأدوات المباشرة' : 'Live Tools Runner') + '</div>' +
          '<span class="yai-pill-sub">' + (isAr ? 'فحص المواقع · SAST · OSV · Nmap' : 'Web · SEO · SAST · OSV · Nmap') + '</span>' +
        '</div>' +
        '<span class="yai-sb-badge">7+</span>';
      btn.addEventListener('click', openLiveToolsModal);
      var pluginsBtn = document.getElementById('sidebarPluginsLauncher');
      if (pluginsBtn && pluginsBtn.nextSibling) topActions.insertBefore(btn, pluginsBtn.nextSibling);
      else topActions.appendChild(btn);
    }

    async function loadToolsCatalog() {
      try {
        var res = await fetch('/api/capabilities/tools/catalog', { credentials: 'include' });
        if (res.ok) toolsCatalog = (await res.json()).tools || [];
      } catch (_) {}
    }

    function openLiveToolsModal() {
      ensureLiveToolsStyles();
      var old = document.getElementById('yaiLiveToolsDialog');
      if (old) old.remove();
      var isAr = isArLang();
      var dlg = document.createElement('dialog');
      dlg.id = 'yaiLiveToolsDialog';
      dlg.className = 'yai-modal';
      dlg.style.maxWidth = '960px';
      dlg.dir = isAr ? 'rtl' : 'ltr';
      dlg.innerHTML =
        '<div class="yai-modal-head">' +
          '<div>' +
            '<strong style="font-size:16px;">🧰 ' + (isAr ? 'مركز الأدوات المفتوحة المصدر المباشرة' : 'Live Open-Source Tools Runner') + '</strong>' +
            '<div style="font-size:12px;color:var(--muted);margin-top:2px;">' + (isAr ? 'أدخل الرابط أو الدومين أو الكود، وستعمل الأداة فعلياً مع متابعة حالة الانتظار وعرض التقرير الكامل.' : 'Enter a URL, domain, or code to run the open-source tool live and view the report.') + '</div>' +
          '</div>' +
          '<button type="button" id="yaiCloseLiveToolsBtn" class="icon-btn" aria-label="إغلاق">✕</button>' +
        '</div>' +
        '<div class="yai-modal-body">' +
          '<div class="yai-tools-split">' +
            '<div id="yaiLiveToolsList" class="yai-tool-list"></div>' +
            '<div id="yaiLiveToolsWorkspace" style="display:flex;flex-direction:column;gap:12px;"></div>' +
          '</div>' +
        '</div>';
      document.body.appendChild(dlg);
      dlg.addEventListener('click', function (e) { if (e.target === dlg) dlg.close(); });
      dlg.addEventListener('close', function () { dlg.remove(); });
      dlg.querySelector('#yaiCloseLiveToolsBtn').onclick = function () { dlg.close(); };
      dlg.showModal();

      loadToolsCatalog().then(function () {
        renderToolList();
        renderToolWorkspace();
      });
    }

    function renderToolList() {
      var listEl = document.getElementById('yaiLiveToolsList');
      if (!listEl) return;
      var isAr = isArLang();
      listEl.innerHTML = toolsCatalog.map(function (t) {
        var active = t.id === selectedToolId;
        return (
          '<button type="button" class="yai-tool-btn ' + (active ? 'active' : '') + '" data-pick-tool="' + esc(t.id) + '">' +
            '<div style="display:flex;align-items:center;justify-content:space-between;gap:6px;">' +
              '<strong style="font-size:12.5px;">' + esc(isAr ? t.name_ar : t.name_en) + '</strong>' +
              '<span style="font-size:10px;color:' + (t.available ? '#10b981' : '#f59e0b') + ';">' + (t.available ? '●' : '○') + '</span>' +
            '</div>' +
            '<span style="font-size:11px;color:var(--muted);line-height:1.3;">' + esc(isAr ? t.desc_ar : t.desc_en) + '</span>' +
          '</button>'
        );
      }).join('');
      listEl.onclick = function (ev) {
        var b = ev.target.closest('[data-pick-tool]');
        if (!b) return;
        selectedToolId = b.getAttribute('data-pick-tool');
        lastReport = null;
        renderToolList();
        renderToolWorkspace();
      };
    }

    function renderToolWorkspace() {
      var ws = document.getElementById('yaiLiveToolsWorkspace');
      if (!ws) return;
      var isAr = isArLang();
      var tool = toolsCatalog.find(function (t) { return t.id === selectedToolId; }) || toolsCatalog[0];
      if (!tool) { ws.innerHTML = '<p style="color:var(--muted);">Loading tools...</p>'; return; }

      var inputHtml = tool.input_type === 'code'
        ? '<textarea id="yaiToolContentInp" class="yai-field" rows="5" placeholder="' + esc(tool.placeholder_ar || '') + '"></textarea>'
        : '<input id="yaiToolTargetInp" class="yai-field" type="text" placeholder="' + esc(tool.placeholder_ar || '') + '" />';

      var authHtml = tool.requires_auth_confirm
        ? '<label style="display:flex;align-items:center;gap:8px;font-size:12px;color:var(--muted);cursor:pointer;">' +
            '<input id="yaiToolAuthChk" type="checkbox" checked />' +
            '<span>' + (isAr ? 'أؤكد أنني أملك صلاحية فحص هذا الهدف المصرح به (حماية SSRF مفعّلة).' : 'I confirm authorization to scan this target.') + '</span>' +
          '</label>'
        : '';

      ws.innerHTML =
        '<div style="border:1px solid var(--border);border-radius:12px;padding:14px;display:flex;flex-direction:column;gap:10px;">' +
          '<strong style="font-size:14.5px;">' + esc(isAr ? tool.name_ar : tool.name_en) + '</strong>' +
          '<p style="margin:0;font-size:12px;color:var(--muted);">' + esc(isAr ? tool.desc_ar : tool.desc_en) + '</p>' +
          inputHtml +
          authHtml +
          '<div style="display:flex;gap:8px;align-items:center;">' +
            '<button type="button" id="yaiRunLiveToolBtn" class="yai-mini-btn primary">▶ ' + (isAr ? 'تشغيل الفحص الآن' : 'Run Scan Now') + '</button>' +
          '</div>' +
        '</div>' +
        '<div id="yaiToolStatusZone"></div>' +
        '<div id="yaiToolReportZone"></div>';

      ws.querySelector('#yaiRunLiveToolBtn').onclick = function () { runSelectedLiveTool(tool); };
    }

    async function runSelectedLiveTool(tool) {
      var isAr = isArLang();
      var targetEl = document.getElementById('yaiToolTargetInp');
      var contentEl = document.getElementById('yaiToolContentInp');
      var authEl = document.getElementById('yaiToolAuthChk');
      var statusZone = document.getElementById('yaiToolStatusZone');
      var reportZone = document.getElementById('yaiToolReportZone');
      var runBtn = document.getElementById('yaiRunLiveToolBtn');

      var target = targetEl ? targetEl.value.trim() : '';
      var content = contentEl ? contentEl.value.trim() : '';
      var authorized = authEl ? Boolean(authEl.checked) : true;

      if (!target && !content) {
        statusZone.innerHTML = '<div style="color:#ef4444;font-size:12.5px;">' + (isAr ? 'يرجى إدخال الرابط أو البيانات المطلوبة أولاً.' : 'Please enter a target or input first.') + '</div>';
        return;
      }

      runBtn.disabled = true;
      reportZone.innerHTML = '';
      var startTs = Date.now();
      statusZone.innerHTML =
        '<div class="yai-wait-box">' +
          '<div style="display:flex;justify-content:space-between;align-items:center;">' +
            '<strong>⏳ ' + (isAr ? 'جاري تشغيل الأداة المفتوحة المصدر...' : 'Running open-source tool...') + '</strong>' +
            '<span id="yaiWaitTimer" style="font-size:12px;color:var(--muted);">0.0s</span>' +
          '</div>' +
          '<div class="yai-progress-track"><div class="yai-progress-bar"></div></div>' +
          '<div id="yaiWaitSteps" style="display:flex;flex-direction:column;gap:4px;">' +
            '<div class="yai-step-row active" data-step="1">1. ' + (isAr ? 'التحقق الأمني من الهدف ومنع SSRF...' : 'Validating target & SSRF safety...') + '</div>' +
            '<div class="yai-step-row" data-step="2">2. ' + (isAr ? 'تنفيذ الفحص الفعلي وجمع الأدلة...' : 'Executing tool & collecting evidence...') + '</div>' +
            '<div class="yai-step-row" data-step="3">3. ' + (isAr ? 'تحليل النتائج وبناء التقرير المنظم...' : 'Analyzing findings & building report...') + '</div>' +
          '</div>' +
        '</div>';

      var timerId = setInterval(function () {
        var elapsed = ((Date.now() - startTs) / 1000).toFixed(1);
        var tNode = document.getElementById('yaiWaitTimer');
        if (tNode) tNode.textContent = elapsed + 's';
        var s1 = statusZone.querySelector('[data-step="1"]');
        var s2 = statusZone.querySelector('[data-step="2"]');
        if (Number(elapsed) > 0.6 && s1 && s2) {
          s1.className = 'yai-step-row done';
          s2.className = 'yai-step-row active';
        }
      }, 150);

      try {
        var res = await fetch('/api/capabilities/tools/run', {
          method: 'POST',
          credentials: 'include',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ tool_id: tool.id, target: target, content: content, authorized: authorized })
        });
        var data = await res.json();
        clearInterval(timerId);
        runBtn.disabled = false;
        if (!res.ok) {
          statusZone.innerHTML = '<div class="yai-wait-box" style="border-color:#ef4444;color:#ef4444;">❌ ' + esc(data.detail || 'Tool error') + '</div>';
          return;
        }
        statusZone.innerHTML = '<div style="color:#10b981;font-size:12.5px;font-weight:700;">✅ ' + (isAr ? 'اكتمل الفحص بنجاح خلال ' : 'Completed in ') + (data.duration_ms || 0) + ' ms</div>';
        lastReport = data;
        renderToolReport(data, tool);
      } catch (err) {
        clearInterval(timerId);
        runBtn.disabled = false;
        statusZone.innerHTML = '<div class="yai-wait-box" style="border-color:#ef4444;color:#ef4444;">❌ ' + esc(err && err.message ? err.message : 'Network error') + '</div>';
      }
    }

    function renderToolReport(data, tool) {
      var reportZone = document.getElementById('yaiToolReportZone');
      if (!reportZone) return;
      var isAr = isArLang();
      var findings = data.findings || [];
      var findingsHtml = findings.length
        ? findings.map(function (f) {
            var sev = String(f.severity || 'info').toLowerCase();
            return (
              '<div class="yai-finding ' + esc(sev) + '">' +
                '<div style="display:flex;justify-content:space-between;gap:8px;align-items:center;">' +
                  '<strong style="font-size:13px;">' + esc(f.title) + '</strong>' +
                  '<span style="font-size:10.5px;text-transform:uppercase;font-weight:700;">' + esc(sev) + '</span>' +
                '</div>' +
                '<div style="font-size:11.5px;color:var(--muted);margin-top:3px;word-break:break-word;"><code>' + esc(f.evidence) + '</code></div>' +
                '<div style="font-size:12px;margin-top:5px;">💡 ' + esc(f.remediation) + '</div>' +
              '</div>'
            );
          }).join('')
        : '<div style="padding:12px;border-radius:10px;background:rgba(16,185,129,0.12);color:#10b981;font-size:12.5px;">✅ ' + (isAr ? 'لم يتم رصد أي مشاكل في هذا الفحص.' : 'No issues detected.') + '</div>';

      reportZone.innerHTML =
        '<div style="display:flex;flex-direction:column;gap:10px;">' +
          '<div class="yai-report-head">' +
            '<div style="min-width:0;flex:1;">' +
              '<strong style="font-size:13.5px;">📊 ' + esc(data.summary || '') + '</strong>' +
            '</div>' +
            '<div class="yai-score-badge">' + esc(data.score) + '/100 · ' + esc(data.grade) + '</div>' +
          '</div>' +
          findingsHtml +
          '<details style="font-size:12px;">' +
            '<summary style="cursor:pointer;color:var(--muted);">' + (isAr ? 'عرض المخرجات الخام (Raw Output)' : 'View Raw Output') + '</summary>' +
            '<pre style="max-height:180px;overflow:auto;background:rgba(0,0,0,0.28);padding:10px;border-radius:9px;margin-top:6px;">' + esc(data.raw_output || '') + '</pre>' +
          '</details>' +
          '<div style="display:flex;gap:8px;flex-wrap:wrap;">' +
            '<button type="button" id="yaiSendReportToChatBtn" class="yai-mini-btn primary">💬 ' + (isAr ? 'إرسال التقرير للمحادثة' : 'Send Report to Chat') + '</button>' +
          '</div>' +
        '</div>';

      reportZone.querySelector('#yaiSendReportToChatBtn').onclick = function () {
        var inp = document.getElementById('composerInput');
        var dlg = document.getElementById('yaiLiveToolsDialog');
        if (dlg) dlg.close();
        if (inp && lastReport) {
          var md = 'اشرح لي نتائج هذا الفحص واقترح خطة الإصلاح:\n' +
            '- الأداة: ' + (isAr ? tool.name_ar : tool.name_en) + '\n' +
            '- النتيجة: ' + lastReport.score + '/100 (' + lastReport.grade + ')\n' +
            '- الملخص: ' + lastReport.summary + '\n' +
            '- الملاحظات: ' + (lastReport.findings || []).map(function (x) { return '[' + x.severity + '] ' + x.title; }).join(' | ');
          inp.value = md;
          inp.focus();
          inp.dispatchEvent(new Event('input', { bubbles: true }));
        }
      };
    }

    function ensureSidebarAccountButtons() {
      var sidebar = document.querySelector('.sidebar-footer, .sidebar, aside');
      if (!sidebar) return;
      var old = document.getElementById('yaiSidebarAccountActions');
      if (old) old.remove();
      var isAr = isArLang();
      var wrap = document.createElement('div');
      wrap.id = 'yaiSidebarAccountActions';
      wrap.style.cssText = 'display:flex;gap:6px;padding:8px 10px;border-top:1px solid var(--border,rgba(255,255,255,0.08));margin-top:6px;';

      async function performSessionExit(switchAccount) {
        try {
          await fetch('/api/auth/logout', { method: 'POST', credentials: 'include' });
        } catch (_) {}
        try {
          localStorage.removeItem('yemen_ai_token');
          localStorage.removeItem('yai_token');
          localStorage.removeItem('token');
          localStorage.removeItem('yai_session');
        } catch (_) {}
        window.location.href = switchAccount ? '/login?switch=1' : '/login';
      }

      var switchBtn = document.createElement('button');
      switchBtn.id = 'sidebarSwitchAccountBtn';
      switchBtn.type = 'button';
      switchBtn.className = 'yai-mini-btn';
      switchBtn.style.cssText = 'flex:1;justify-content:center;';
      switchBtn.textContent = isAr ? '🔄 تبديل الحساب' : '🔄 Switch Account';
      switchBtn.addEventListener('click', function () { performSessionExit(true); });

      var logoutBtn = document.createElement('button');
      logoutBtn.id = 'sidebarLogoutActionBtn';
      logoutBtn.type = 'button';
      logoutBtn.className = 'yai-mini-btn';
      logoutBtn.style.cssText = 'flex:1;justify-content:center;color:#f87171;border-color:rgba(239,68,68,0.35);';
      logoutBtn.textContent = isAr ? '↪ تسجيل الخروج' : '↪ Sign Out';
      logoutBtn.addEventListener('click', function () { performSessionExit(false); });

      wrap.appendChild(switchBtn);
      wrap.appendChild(logoutBtn);
      sidebar.appendChild(wrap);
    }

    if (typeof renderAgentLabels === 'function') {
      var prevRenderLT = renderAgentLabels;
      renderAgentLabels = function () {
        prevRenderLT.apply(this, arguments);
        ensureSidebarLiveToolsButton();
        ensureSidebarAccountButtons();
      };
    }
    ensureSidebarLiveToolsButton();
    ensureSidebarAccountButtons();
  })();
})();


