/* Yemen AI Unified Production Runtime — wires the approved ChatGPT-style UI to real FastAPI endpoints. */
(function () {
  "use strict";
  var B = window.__YAI_BRIDGE;
  if (!B) return;

  var state = B.state;
  var $ = B.$;
  var esc = B.escapeHtml;
  var toast = B.toast;

  async function api(url, opts) {
    var o = Object.assign({ credentials: "include" }, opts || {});
    var res = await fetch(url, o);
    if (res.status === 401 && !url.includes("/api/auth/")) {
      await fetch("/api/auth/guest", { method: "POST", credentials: "include" }).catch(function () {});
      res = await fetch(url, o);
    }
    var data = await res.json().catch(function () { return {}; });
    if (!res.ok) {
      throw new Error(data.detail || data.message || ("HTTP " + res.status));
    }
    return data;
  }

  function renderViewAsBanner(mode, page) {
    var existing = document.getElementById("yaiViewAsBanner");
    if (existing) existing.remove();
    var bar = document.createElement("div");
    bar.id = "yaiViewAsBanner";
    bar.dir = "rtl";
    bar.style.cssText = "position:fixed;top:0;left:0;right:0;z-index:99999;background:#f59e0b;color:#0f172a;padding:6px 12px;font-size:12px;font-weight:700;display:flex;align-items:center;justify-content:center;gap:8px;flex-wrap:wrap;box-shadow:0 2px 10px rgba(0,0,0,.35);";
    var label = mode === "user_sub" ? "مشترك مفعل" : "مستخدم عادي (مجاني)";
    bar.innerHTML =
      "<span>👁️ وضع المعاينة (أدمن): تشاهد الواجهة الآن كـ <u>" + label + "</u></span>" +
      "<button type='button' data-va='user_free' style='background:#0f172a;color:#fff;border:0;border-radius:6px;padding:3px 8px;cursor:pointer;font-size:11px;font-weight:700;" + (mode === "user_free" ? "outline:2px solid #fff;" : "") + "'>مجاني</button>" +
      "<button type='button' data-va='user_sub' style='background:#0f172a;color:#fff;border:0;border-radius:6px;padding:3px 8px;cursor:pointer;font-size:11px;font-weight:700;" + (mode === "user_sub" ? "outline:2px solid #fff;" : "") + "'>مشترك</button>" +
      (page !== "cyber" ? "<a href='/cybersecurity?view_as=" + mode + "' style='background:#1e3a8a;color:#fff;text-decoration:none;border-radius:6px;padding:3px 8px;font-size:11px;font-weight:700;'>الأمن السيبراني</a>" : "<a href='/assistant?view_as=" + mode + "' style='background:#1e3a8a;color:#fff;text-decoration:none;border-radius:6px;padding:3px 8px;font-size:11px;font-weight:700;'>الرئيسية</a>") +
      "<button type='button' id='yaiExitViewAs' style='background:#dc2626;color:#fff;border:0;border-radius:6px;padding:3px 10px;cursor:pointer;font-size:11px;font-weight:700;'>✕ العودة للإدارة</button>";
    document.body.appendChild(bar);
    var shell = document.querySelector(".app-shell");
    if (shell) {
      shell.style.top = (bar.offsetHeight || 36) + "px";
      shell.style.height = "auto";
    } else {
      document.body.style.paddingTop = (bar.offsetHeight || 36) + "px";
    }
    bar.querySelectorAll("[data-va]").forEach(function (b) {
      b.addEventListener("click", function () {
        var next = b.getAttribute("data-va");
        try { sessionStorage.setItem("yai_view_as_user", next); } catch (_) {}
        var u = new URL(window.location.href);
        u.searchParams.set("view_as", next);
        window.location.href = u.toString();
      });
    });
    var exitBtn = document.getElementById("yaiExitViewAs");
    if (exitBtn) {
      exitBtn.addEventListener("click", function () {
        try { sessionStorage.removeItem("yai_view_as_user"); } catch (_) {}
        window.location.href = "/administration";
      });
    }
  }

  /* ── 1. Hydrate Real Auth, Drive, Plugins & Projects ───────────────── */
  async function hydrateSession() {
    var realIsAdmin = false;
    try {
      var me = await fetch("/api/auth/me", { credentials: "include" });
      if (me.status === 401) {
        await fetch("/api/auth/guest", { method: "POST", credentials: "include" }).catch(function () {});
        me = await fetch("/api/auth/me", { credentials: "include" });
      }
      if (me.ok) {
        var u = await me.json();
        if (u && u.username) {
          state.profile.name = u.display_name || u.username;
          state.profile.handle = "@" + u.username;
          realIsAdmin = u.role === "admin";
          if (u.role === "admin" || u.role === "developer") state.role = u.role;
          else if (u.role === "user") state.role = "user_sub";
        }
      }
    } catch (_) {}

    // Safe UI-only View-as-User preview: honored ONLY for server-verified admins
    try {
      var params = new URLSearchParams(window.location.search);
      var qMode = params.get("view_as");
      var savedMode = sessionStorage.getItem("yai_view_as_user");
      if (realIsAdmin && (qMode === "user_free" || qMode === "user_sub" || savedMode === "user_free" || savedMode === "user_sub")) {
        var previewMode = (qMode === "user_free" || qMode === "user_sub") ? qMode : savedMode;
        sessionStorage.setItem("yai_view_as_user", previewMode);
        state.role = previewMode;
        renderViewAsBanner(previewMode, "home");
      } else if (!realIsAdmin && savedMode) {
        sessionStorage.removeItem("yai_view_as_user");
      }
    } catch (_) {}

    try {
      var drv = await fetch("/api/drive/status", { credentials: "include" });
      if (drv.ok) {
        var d = await drv.json();
        state.googleLinked = Boolean(d.connected);
        var gExt = state.extensions.find(function (e) { return e.id === "gdrive"; });
        if (gExt) gExt.linked = Boolean(d.connected);
      }
    } catch (_) {}

    try {
      var ghRes = await fetch("/api/github/status", { credentials: "include" });
      if (ghRes.ok) {
        var ghData = await ghRes.json();
        var ghExt = state.extensions.find(function (e) { return e.id === "github"; });
        if (ghExt) ghExt.linked = Boolean(ghData.connected);
      }
    } catch (_) {}

    var BRAND_ICON_URLS = {
      github: "https://cdn.simpleicons.org/github/ffffff",
      gdrive: "https://cdn.simpleicons.org/googledrive/4285F4",
      vercel: "https://cdn.simpleicons.org/vercel/ffffff",
      render: "https://cdn.simpleicons.org/render/46E3B7",
      cloudflare: "https://cdn.simpleicons.org/cloudflare/F38020",
      supabase: "https://cdn.simpleicons.org/supabase/3ECF8E",
      neon: "https://cdn.simpleicons.org/neon/00E599",
      turso: "https://cdn.simpleicons.org/turso/4FF8D2",
      firebase: "https://cdn.simpleicons.org/firebase/FFCA28",
      railway: "https://cdn.simpleicons.org/railway/ffffff",
      flyio: "https://cdn.simpleicons.org/flydotio/8B5CF6",
      aws: "https://cdn.simpleicons.org/amazonaws/FF9900",
      gcp: "https://cdn.simpleicons.org/googlecloud/4285F4",
      azure: "https://cdn.simpleicons.org/microsoftazure/0078D4",
      digitalocean: "https://cdn.simpleicons.org/digitalocean/0080FF",
      huggingface: "https://cdn.simpleicons.org/huggingface/FFD21E",
      openrouter: "https://cdn.simpleicons.org/openrouter/6467F2",
      openai: "https://cdn.simpleicons.org/openai/ffffff",
      anthropic: "https://cdn.simpleicons.org/anthropic/D97757",
      groq: "https://cdn.simpleicons.org/meta/0467DF",
      mistral: "https://cdn.simpleicons.org/mistralai/FA520F",
      slack: "https://cdn.simpleicons.org/slack/4A154B",
      discord: "https://cdn.simpleicons.org/discord/5865F2",
      telegram: "https://cdn.simpleicons.org/telegram/26A5E4",
      notion: "https://cdn.simpleicons.org/notion/ffffff",
      linear: "https://cdn.simpleicons.org/linear/5E6AD2",
      jira: "https://cdn.simpleicons.org/jira/0052CC",
      trello: "https://cdn.simpleicons.org/trello/0052CC",
      figma: "https://cdn.simpleicons.org/figma/F24E1E",
      canva: "https://cdn.simpleicons.org/canva/00C4CC",
      stripe: "https://cdn.simpleicons.org/stripe/635BFF",
      sentry: "https://cdn.simpleicons.org/sentry/ffffff",
      datadog: "https://cdn.simpleicons.org/datadog/632CA6",
      posthog: "https://cdn.simpleicons.org/posthog/F9BD2B",
      postman: "https://cdn.simpleicons.org/postman/FF6C37",
      dockerhub: "https://cdn.simpleicons.org/docker/2496ED",
      gitlab: "https://cdn.simpleicons.org/gitlab/FC6D26",
      bitbucket: "https://cdn.simpleicons.org/bitbucket/0052CC",
      dropbox: "https://cdn.simpleicons.org/dropbox/0061FF",
      custom_webhook: "https://cdn.simpleicons.org/webhooks/38BDF8",
      perplexity: "https://cdn.simpleicons.org/perplexity/20B8CD",
      replicate: "https://cdn.simpleicons.org/replicate/ffffff",
      ollama: "https://cdn.simpleicons.org/ollama/ffffff",
      langchain: "https://cdn.simpleicons.org/langchain/1C3C3C",
      wandb: "https://cdn.simpleicons.org/weightsandbiases/FFBE00",
      elevenlabs: "https://cdn.simpleicons.org/elevenlabs/ffffff",
      framer: "https://cdn.simpleicons.org/framer/0055FF",
      webflow: "https://cdn.simpleicons.org/webflow/4353FF",
      unsplash: "https://cdn.simpleicons.org/unsplash/ffffff",
      sketch: "https://cdn.simpleicons.org/sketch/F7B500",
      asana: "https://cdn.simpleicons.org/asana/F06A6A",
      clickup: "https://cdn.simpleicons.org/clickup/7B68EE",
      airtable: "https://cdn.simpleicons.org/airtable/18BFFF",
      coda: "https://cdn.simpleicons.org/coda/F46A54",
      confluence: "https://cdn.simpleicons.org/confluence/172B4D",
      paypal: "https://cdn.simpleicons.org/paypal/00457C",
      shopify: "https://cdn.simpleicons.org/shopify/7AB55C",
      grafana: "https://cdn.simpleicons.org/grafana/F46800",
      prometheus: "https://cdn.simpleicons.org/prometheus/E6522C",
      mixpanel: "https://cdn.simpleicons.org/mixpanel/7856FF",
      googleanalytics: "https://cdn.simpleicons.org/googleanalytics/E37400",
      newrelic: "https://cdn.simpleicons.org/newrelic/1CE783",
      nvidia: "https://cdn.simpleicons.org/nvidia/76B900",
      kaggle: "https://cdn.simpleicons.org/kaggle/20BEFF",
      auth0: "https://cdn.simpleicons.org/auth0/EB5424",
      okta: "https://cdn.simpleicons.org/okta/007DC1",
      vault: "https://cdn.simpleicons.org/vault/FFEC6E",
      "1password": "https://cdn.simpleicons.org/1password/0094F5",
      snyk: "https://cdn.simpleicons.org/snyk/4C4A73",
      virustotal: "https://cdn.simpleicons.org/virustotal/394EFF",
      shodan: "https://cdn.simpleicons.org/shodan/D9381E",
      owasp: "https://cdn.simpleicons.org/owasp/ffffff"
    };
    var BUILTIN_EMOJIS = {
      code_sandbox: "🐍",
      data_explorer: "📊",
      mini_app_builder: "🏗️",
      deep_research: "🔎",
      cyber_headers: "🛡️",
      cyber_tls: "🔒",
      cyber_dns: "🌐",
      cyber_sast: "🧪",
      cyber_osv: "📦",
      cyber_logs: "📋",
      cyber_ioc: "🎯",
      cyber_jwt: "🔑",
      cyber_password: "🔐",
      cyber_iac: "☁️",
      doc_ocr: "📄",
      math_calc: "🧮",
      json_tool: "🧾",
      regex_tool: "🧩",
      encoder_tool: "🔁",
      seo_tool: "📈",
      watcher_tool: "👁️",
      animation_studio: "🎬",
      cyber_defense: "🛡️"
    };

    try {
      var pl = await fetch("/api/capabilities/plugins", { credentials: "include" });
      if (pl.ok) {
        var pData = await pl.json();
        (pData.plugins || []).forEach(function (srv) {
          var mappedId = srv.id === "google_drive" ? "gdrive" : srv.id;
          var local = state.extensions.find(function (e) { return e.id === mappedId; });
          if (local) {
            local.linked = Boolean(srv.connected);
            if (srv.auth_url) local.authUrl = srv.auth_url;
            if (srv.command) local.command = srv.command;
            if (srv.kind) local.kind = srv.kind;
            if (BRAND_ICON_URLS[mappedId] || srv.icon_url) local.iconUrl = BRAND_ICON_URLS[mappedId] || srv.icon_url;
            if (BUILTIN_EMOJIS[mappedId]) local.emoji = BUILTIN_EMOJIS[mappedId];
          } else {
            state.extensions.push({
              id: mappedId,
              name: srv.name_ar || srv.name_en || mappedId,
              icon: srv.category === "builtin" ? "ico-ops" : "ico-knowledge",
              iconUrl: BRAND_ICON_URLS[mappedId] || srv.icon_url || "",
              emoji: BUILTIN_EMOJIS[mappedId] || "",
              desc: srv.desc_ar || srv.desc_en || "",
              linked: Boolean(srv.connected),
              cat: srv.category === "builtin" ? "native" : "core",
              minLevel: 1,
              authUrl: srv.auth_url || "",
              command: srv.command || "",
              kind: srv.kind || (srv.category === "builtin" ? "command" : "oauth_or_token")
            });
          }
        });
      }
    } catch (_) {}

    try {
      var pr = await fetch("/api/capabilities/projects", { credentials: "include" });
      if (pr.ok) {
        var prData = await pr.json();
        state.projects = (prData.projects || []).map(function (p) {
          return {
            id: p.id,
            name: p.name,
            date: (p.created_at || "").slice(0, 10) || "اليوم",
            icon: "📁",
            bg: "rgba(59,130,246,0.16)",
            color: p.color || "#60a5fa",
            pinned: false,
            shared: false,
            desc: p.description || "",
            instructions: p.system_prompt || "",
            linked_repo: p.linked_repo || "",
            files: p.linked_repo ? [p.linked_repo] : []
          };
        });
        for (var i = 0; i < state.projects.length; i++) {
          var proj = state.projects[i];
          var pcRes = await fetch("/api/capabilities/projects/" + encodeURIComponent(proj.id) + "/chats", { credentials: "include" });
          if (pcRes.ok) {
            var pcData = await pcRes.json();
            (pcData.chats || []).forEach(function (c) {
              if (!state.chats.some(function (x) { return x.id === c.id; })) {
                state.chats.push({
                  id: c.id,
                  title: c.title,
                  projectId: proj.id,
                  messages: (c.messages || []).map(function (m) {
                    return { role: m.role === "user" ? "user" : "ai", text: m.content || m.text || "" };
                  })
                });
              }
            });
          }
        }
      }
    } catch (_) {}

    try {
      var docs = await fetch("/api/chat/documents", { credentials: "include" });
      if (docs.ok) {
        var dList = await docs.json();
        var items = Array.isArray(dList) ? dList : (dList.documents || []);
        state.library = items.map(function (doc) {
          return {
            id: doc.id || doc.document_id,
            title: doc.filename || doc.title || "مستند",
            type: "docs",
            meta: (doc.chunks_count ? doc.chunks_count + " مقطع" : "مستند مرفوع")
          };
        });
      }
    } catch (_) {}

    // Restore user's persistent server-side conversations (survives logout/login/device switch)
    try {
      var convRes = await fetch("/api/conversations", { credentials: "include" });
      if (convRes.ok) {
        var convData = await convRes.json();
        var convList = Array.isArray(convData) ? convData : (convData.conversations || []);
        convList.forEach(function (c) {
          if (!c || !c.id) return;
          if (!state.chats.some(function (x) { return x.id === c.id; })) {
            state.chats.push({
              id: c.id,
              title: c.title || "محادثة جديدة",
              projectId: null,
              messages: [],
              _fromServer: true
            });
          }
        });
        // Preload messages for the 12 most recent conversations in parallel
        var toLoad = convList.slice(0, 12).filter(function (c) { return c && c.id && String(c.id).indexOf(":") === -1; });
        await Promise.allSettled(toLoad.map(async function (c) {
          var hRes = await fetch("/api/conversations/" + encodeURIComponent(c.id), { credentials: "include" });
          if (!hRes.ok) return;
          var hList = await hRes.json();
          if (!Array.isArray(hList)) return;
          var target = state.chats.find(function (x) { return x.id === c.id; });
          if (target) {
            target.messages = hList.map(function (m) {
              return { role: m.role === "user" ? "user" : "ai", text: m.content || m.text || "" };
            });
          }
        }));
      }
    } catch (_) {}

    try {
      var mem = await fetch("/api/capabilities/memory-snapshot", { credentials: "include" });
      if (mem.ok) {
        var mData = await mem.json();
        if (Array.isArray(mData.notes)) state.memories = mData.notes;
      }
    } catch (_) {}

    try {
      var wat = await fetch("/api/capabilities/watchers", { credentials: "include" });
      if (wat.ok) {
        var wData = await wat.json();
        state.tasks = (wData.watchers || []).map(function (w) {
          return {
            id: w.id,
            title: (w.kind || "watcher") + ": " + (w.target || ""),
            schedule: w.last_status || "مفعّل",
            active: true
          };
        });
      }
    } catch (_) {}

    if (typeof B.persistState === "function") B.persistState();
    B.renderSidebar();
    B.renderChat();
    if (state.activeView === "projects") B.renderProjectsView();
    if (state.activeView === "extensions") B.renderExtensions();
  }

  /* ── 2. Real Chat + Slash Capabilities + Project Isolation ─────────── */
  window.__YAI_SEND_OVERRIDE = async function (override) {
    var inp = $("message");
    var text = (override !== undefined ? override : inp.value).trim();
    if (!text) return;

    var chat = B.getActiveChat();
    if (!chat.messages.length) {
      chat.title = text.length > 32 ? text.slice(0, 32) + "…" : text;
    }
    chat.messages.push({ role: "user", text: text });
    if (override === undefined) {
      inp.value = "";
      inp.style.height = "auto";
    }
    state.attachedChips = [];
    B.renderChips();
    B.renderChat();
    B.renderSidebar();

    var typingMsg = { role: "ai", typing: true, mode: state.aiMode };
    chat.messages.push(typingMsg);
    B.renderChat();

    var modeMap = { FLASH: "fast", DEEP: "deep", AGENT: "agent" };
    var reply = "";
    try {
      if (/^\/run\b/i.test(text)) {
        var code = text.replace(/^\/run\s*/i, "").trim() || "print('Yemen AI Sandbox OK')";
        var rRun = await api("/api/capabilities/run-code", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ code: code })
        });
        reply = "**نتيجة التنفيذ المعزول** (`exit " + rRun.exit_code + "`):\n```text\n" + (rRun.stdout || rRun.stderr || "(no output)") + "\n```";
      } else if (/^\/data\b/i.test(text)) {
        var rawCsv = text.replace(/^\/data\s*/i, "").trim();
        var rDat = await api("/api/capabilities/analyze-data", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ raw_text: rawCsv, title: "تحليل البيانات" })
        });
        reply = "**تحليل البيانات** (`" + rDat.format + "` — " + rDat.rows_count + " صفوف):\n```json\n" + JSON.stringify(rDat.numeric_stats, null, 2) + "\n```";
      } else if (/^\/build\b/i.test(text)) {
        var appPrompt = text.replace(/^\/build\s*/i, "").trim() || "صفحة Yemen AI";
        var rBld = await api("/api/capabilities/build-app", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ prompt: appPrompt, template: "landing" })
        });
        reply = "**تم بناء الصفحة:** `" + rBld.title + "` (" + rBld.size_bytes + " bytes)\n```html\n" + rBld.html_code.slice(0, 1800) + "\n```";
      } else if (/^\/(research|بحث)\b/i.test(text)) {
        var q = text.replace(/^\/(research|بحث)\s*/i, "").trim() || text;
        var rRes = await api("/api/capabilities/deep-research", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ query: q, include_security: true })
        });
        reply = rRes.summary || JSON.stringify(rRes, null, 2);
      } else {
        // If user asks to connect/link an external plugin that is not yet connected, open its real auth modal directly!
        var low = text.toLowerCase();
        var wantsConnect = /(اربط|ربط|وصل|توصيل|تفويض|connect|link|authorize|@)/.test(low);
        if (wantsConnect && typeof window.__YAI_EXT_TOGGLE === "function") {
          var matchedExt = state.extensions.find(function (e) {
            if (!e || e.cat === "native" || e.linked) return false;
            var idLow = String(e.id || "").toLowerCase();
            return idLow.length >= 3 && idLow !== "render" ? low.indexOf(idLow) !== -1 : (low.indexOf("@" + idLow) !== -1 || low.indexOf("رندر") !== -1);
          });
          if (matchedExt) {
            setTimeout(function () { window.__YAI_EXT_TOGGLE(matchedExt.id); }, 200);
          }
        }
        var proj = chat.projectId ? state.projects.find(function (p) { return p.id === chat.projectId; }) : null;
        var prefix = proj && proj.instructions ? ("[تعليمات المشروع: " + proj.name + "]\n" + proj.instructions + "\n\n") : "";
        var sid = (chat.projectId ? ("proj-" + chat.projectId + "-") : "") + String(chat.id);
        var res = await api("/api/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            message: prefix + text,
            session_id: sid.replace(/[^A-Za-z0-9_.-]/g, "-").slice(0, 120),
            document_id: state.activeDocumentId || null,
            retrieval_mode: state.general.retrievalMode || "automatic",
            ai_mode: modeMap[state.aiMode] || "fast"
          })
        });
        reply = res.reply || "لم يتم استلام رد من الخادم.";
      }
    } catch (err) {
      reply = "⚠️ تعذر إتمام الطلب: " + (err && err.message ? err.message : "خطأ غير متوقع");
    }

    var idx = chat.messages.indexOf(typingMsg);
    if (idx !== -1) chat.messages[idx] = { role: "ai", text: reply, mode: state.aiMode };
    B.persistState();
    B.renderChat();
  };

  // Ensure normal text chat never auto-speaks every reply (Live Voice Call handles speech)
  state.general.autoSpeak = false;
  var topRefBtn = $("topbarRefreshBtn");
  if (topRefBtn) {
    topRefBtn.addEventListener("click", async function () {
      topRefBtn.style.opacity = "0.5";
      try {
        await hydrateSession();
        toast("تم تحديث المحادثات والجلسة ✓");
      } catch (_) {
        toast("تعذر التحديث حالياً");
      } finally {
        topRefBtn.style.opacity = "1";
      }
    });
  }

  /* ── 3. Real Native Modules (Cyber + Live OSS Tools, Studio, Memory, Tasks, Dev) ─ */
  window.__YAI_MODULE_OVERRIDE = function (mod) {
    if (mod === "student") {
      window.location.href = "/training";
      return true;
    }

    if (mod === "cyber") {
      B.switchView("module");
      B.closeMobileSidebar();
      $("moduleTitle").textContent = "الأمن السيبراني والأدوات المباشرة";
      var host = $("moduleContent");
      host.innerHTML = "<div class='grouped-card' style='padding:16px;'>جارٍ تحميل الأدوات المفتوحة المصدر...</div>";

      api("/api/capabilities/tools/catalog").then(function (data) {
        var tools = data.tools || [];
        var cur = tools[0];
        if (!cur) return;

        function renderCyberTool() {
          var isCode = cur.input_type === "code";
          host.innerHTML =
            "<div class='grouped-card' style='padding:12px 16px;margin-bottom:12px;display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;'>" +
              "<span class='g-row-sub' style='margin:0;'>تستخدم الأدوات المباشرة هنا من داخل المحادثة، أو انتقل إلى منصة عمليات الأمن السيبراني والمختبرات الكاملة.</span>" +
              "<a class='btn-primary' href='/cybersecurity' style='text-decoration:none;white-space:nowrap;'>🛡️ الانتقال إلى البوابة (/cybersecurity)</a>" +
            "</div>" +
            "<div class='pill-tabs' id='cyTabs'>" +
              tools.map(function (t) {
                return "<button class='pill-tab " + (t.id === cur.id ? "active" : "") + "' data-ct='" + esc(t.id) + "'>" + esc(t.name_ar) + "</button>";
              }).join("") +
            "</div>" +
            "<div class='grouped-card' style='padding:16px;display:flex;flex-direction:column;gap:12px;'>" +
              "<div class='g-row-sub'>" + esc(cur.desc_ar) + "</div>" +
              (isCode
                ? "<textarea class='field-textarea' id='cyInp' dir='ltr' placeholder='" + esc(cur.placeholder_ar || "") + "'></textarea>"
                : "<input class='field-input' id='cyInp' dir='ltr' placeholder='" + esc(cur.placeholder_ar || "https://example.com") + "' />") +
              (cur.requires_auth_confirm
                ? "<label style='display:flex;align-items:center;gap:8px;font-size:12.5px;color:var(--muted);'><input type='checkbox' id='cyAuthChk' checked /> أؤكد أنني أملك صلاحية فحص هذا الهدف المصرح به (حماية SSRF مفعّلة)</label>"
                : "") +
              "<div style='display:flex;justify-content:flex-end;gap:8px;'>" +
                "<button class='btn-primary' id='cyRun'>▶ تشغيل الفحص الآن</button>" +
              "</div>" +
              "<div id='cyWait' style='display:none;padding:12px;border-radius:10px;border:1px solid var(--border);background:var(--bg);'>" +
                "<div style='display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:6px;'><strong>⏳ جاري تشغيل الأداة المفتوحة المصدر...</strong><span id='cyTimer'>0.0s</span></div>" +
                "<div class='prog-track'><div class='prog-fill' id='cyProg' style='width:35%;transition:width .25s;'></div></div>" +
                "<div class='g-row-sub' id='cyStepText' style='margin-top:6px;'>1. التحقق الأمني من الهدف ومنع SSRF...</div>" +
              "</div>" +
              "<div id='cyOut' style='display:none;'></div>" +
            "</div>";

          host.querySelectorAll("[data-ct]").forEach(function (b) {
            b.addEventListener("click", function () {
              cur = tools.find(function (x) { return x.id === b.dataset.ct; }) || tools[0];
              renderCyberTool();
            });
          });

          host.querySelector("#cyRun").addEventListener("click", async function () {
            var val = (host.querySelector("#cyInp").value || "").trim();
            var authChk = host.querySelector("#cyAuthChk");
            var authorized = authChk ? Boolean(authChk.checked) : true;
            if (!val) { toast("يرجى إدخال الرابط أو البيانات أولاً"); return; }

            var waitBox = host.querySelector("#cyWait");
            var outBox = host.querySelector("#cyOut");
            var btn = host.querySelector("#cyRun");
            btn.disabled = true;
            outBox.style.display = "none";
            waitBox.style.display = "block";

            var t0 = Date.now();
            var timer = setInterval(function () {
              var sec = ((Date.now() - t0) / 1000).toFixed(1);
              var tm = host.querySelector("#cyTimer");
              var pg = host.querySelector("#cyProg");
              var st = host.querySelector("#cyStepText");
              if (tm) tm.textContent = sec + "s";
              if (Number(sec) > 0.5 && pg && st) {
                pg.style.width = "72%";
                st.textContent = "2. تنفيذ الفحص الفعلي وجمع الأدلة وبناء التقرير...";
              }
            }, 150);

            try {
              var rep = await api("/api/capabilities/tools/run", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                  tool_id: cur.id,
                  target: isCode ? "" : val,
                  content: isCode ? val : "",
                  authorized: authorized
                })
              });
              clearInterval(timer);
              btn.disabled = false;
              waitBox.style.display = "none";
              outBox.style.display = "block";
              var findingsHtml = (rep.findings || []).map(function (f) {
                return "<div style='padding:10px;border:1px solid var(--border);border-radius:10px;margin-top:8px;'>" +
                  "<div style='display:flex;justify-content:space-between;'><strong>" + esc(f.title) + "</strong><span class='badge'>" + esc(f.severity) + "</span></div>" +
                  "<div class='g-row-sub' style='margin-top:4px;'><code>" + esc(f.evidence) + "</code></div>" +
                  "<div style='font-size:12.5px;margin-top:4px;'>💡 " + esc(f.remediation) + "</div>" +
                "</div>";
              }).join("") || "<div class='g-row-sub' style='margin-top:8px;'>✅ لم يتم رصد مشاكل أمنية.</div>";

              outBox.innerHTML =
                "<div style='display:flex;justify-content:space-between;align-items:center;padding:10px;border-radius:10px;background:var(--navy-soft);'>" +
                  "<strong>" + esc(rep.summary) + "</strong>" +
                  "<span class='badge'>" + esc(rep.score) + "/100 · " + esc(rep.grade) + " (" + esc(rep.duration_ms) + "ms)</span>" +
                "</div>" +
                findingsHtml +
                "<details style='margin-top:10px;'><summary class='g-row-sub' style='cursor:pointer;'>عرض المخرجات الخام</summary><pre class='code-panel'>" + esc(rep.raw_output || "") + "</pre></details>";
              toast("اكتمل الفحص بنجاح ✓");
            } catch (err) {
              clearInterval(timer);
              btn.disabled = false;
              waitBox.style.display = "none";
              outBox.style.display = "block";
              outBox.innerHTML = "<div style='color:#ef4444;padding:10px;'>❌ " + esc(err.message) + "</div>";
            }
          });
        }

        renderCyberTool();
      }).catch(function (err) {
        host.innerHTML = "<div class='grouped-card' style='padding:16px;color:#ef4444;'>❌ " + esc(err.message) + "</div>";
      });
      return true;
    }

    if (mod === "studio") {
      B.switchView("module");
      B.closeMobileSidebar();
      $("moduleTitle").textContent = "استوديو الرسوم المتحركة";
      var hostS = $("moduleContent");
      hostS.innerHTML =
        "<div class='grouped-card' style='padding:12px 16px;margin-bottom:12px;display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;'>" +
          "<span class='g-row-sub' style='margin:0;'>توليد سريع للمشاهد المتحركة هنا، أو افتح استوديو الرسوم المتحركة الكامل.</span>" +
          "<a class='btn-primary' href='/static/animation.html' style='text-decoration:none;white-space:nowrap;'>🎬 الانتقال إلى الاستوديو الكامل</a>" +
        "</div>" +
        "<div class='grouped-card' style='padding:16px;display:flex;flex-direction:column;gap:12px;'>" +
          "<div class='g-row-sub'>توليد مشاهد SVG/Lottie متحركة عبر /api/animation/generate مجاناً</div>" +
          "<input class='field-input' id='stPromptInp' value='مشهد صنعاء ليلاً مع إضاءة ذكية' placeholder='صف المشهد المتحرك...' />" +
          "<div style='display:flex;gap:8px;justify-content:flex-end;'>" +
            "<button class='btn-primary' id='stGenBtn'>✨ توليد المشهد المتحرك</button>" +
            "<button class='btn-ghost' id='stDlBtn' disabled>⬇ تنزيل SVG</button>" +
          "</div>" +
          "<div id='stStage' style='min-height:220px;border:1px solid var(--border);border-radius:12px;display:grid;place-items:center;padding:10px;'>جاهز للتوليد...</div>" +
        "</div>";
      var lastSvg = "";
      hostS.querySelector("#stGenBtn").addEventListener("click", async function () {
        var promptVal = (hostS.querySelector("#stPromptInp").value || "").trim() || "مشهد متحرك";
        hostS.querySelector("#stStage").innerHTML = "⏳ جاري توليد الرسوم المتحركة...";
        try {
          var res = await api("/api/animation/generate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ prompt: promptVal, style: "modern" })
          });
          lastSvg = res.svg_markup || res.svg || "";
          hostS.querySelector("#stStage").innerHTML = lastSvg || "<pre>" + esc(JSON.stringify(res, null, 2)) + "</pre>";
          hostS.querySelector("#stDlBtn").disabled = !lastSvg;
          toast("تم توليد المشهد المتحرك ✓");
        } catch (err) {
          hostS.querySelector("#stStage").textContent = "❌ " + err.message;
        }
      });
      hostS.querySelector("#stDlBtn").addEventListener("click", function () {
        if (lastSvg) B.downloadFile("yemen-ai-scene.svg", lastSvg, "image/svg+xml");
      });
      return true;
    }

    return false;
  };

  /* ── 4. Real File Upload & Export & Google Auth Modal Hook ─────────── */
  var fileInp = $("hiddenFileInput");
  if (fileInp) {
    fileInp.addEventListener("change", async function (e) {
      var f = e.target.files && e.target.files[0];
      if (!f) return;
      var fd = new FormData();
      fd.append("file", f);
      try {
        toast("جاري رفع وتحليل المستند...");
        var res = await fetch("/api/chat/documents/upload", { method: "POST", credentials: "include", body: fd });
        var data = await res.json();
        if (res.ok && data.document_id) {
          state.activeDocumentId = data.document_id;
          toast("تم رفع المستند بنجاح ✓");
        }
      } catch (_) {}
    });
  }

  window.__YAI_EXPORT_CHAT = function () {
    var c = B.getActiveChat();
    var md = "# " + (c.title || "Yemen AI Chat") + "\n\n" + (c.messages || []).map(function (m) {
      return "### " + (m.role === "user" ? "المستخدم" : "Yemen AI") + "\n" + (m.text || "");
    }).join("\n\n");
    B.downloadFile("yemen-ai-chat.md", md, "text/markdown;charset=utf-8");
    toast("تم تصدير المحادثة بصيغة Markdown ✓");
  };

  window.__YAI_SAVE_PROJECT = async function () {
    var nameInp = $("newProjName");
    var descInp = $("newProjDesc");
    var name = nameInp ? nameInp.value.trim() : "";
    if (!name) return;
    try {
      var created = await api("/api/capabilities/projects", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: name,
          description: descInp ? descInp.value.trim() : "",
          system_prompt: ""
        })
      });
      if (nameInp) nameInp.value = "";
      if (descInp) descInp.value = "";
      if ($("projectModal")) $("projectModal").classList.remove("open");
      if (created && created.project) {
        await hydrateSession();
        if (state.activeView === "projects") B.renderProjectsView();
        toast("تم إنشاء المشروع المعزول وحفظه في قاعدة البيانات ✓");
      }
    } catch (err) {
      toast("تعذر حفظ المشروع: " + err.message);
    }
  };

  window.__YAI_EXT_ACTION = async function (extId) {
    if (extId === "student") {
      window.location.href = "/training";
      return;
    }
    if (extId === "cyber") {
      window.location.href = "/cybersecurity";
      return;
    }
    if (extId === "anim" || extId === "studio") {
      B.openModule("studio");
      return;
    }
    var PROVIDER_AUTH_URLS = {
      github: {
        title: "تفويض GitHub Workspace بالتوكن الرسمي",
        authUrl: "https://github.com/settings/tokens/new?scopes=repo,read:user&description=Yemen%20AI%20Workspace",
        authLabel: "↗ فتح GitHub لإنشاء توكن الصلاحية (repo)",
        fineUrl: "https://github.com/settings/personal-access-tokens/new",
        fineLabel: "↗ أو اختيار مستودعات محددة (Fine-grained)",
        placeholder: "ghp_... أو github_pat_...",
        endpointPlaceholder: ""
      },
      vercel: {
        title: "تفويض Vercel بالتوكن الرسمي",
        authUrl: "https://vercel.com/account/tokens",
        authLabel: "↗ فتح Vercel لإنشاء API Token",
        placeholder: "أدخل توكن Vercel الحقيقي...",
        endpointPlaceholder: "اسم المشروع أو رابط النشر (اختياري)"
      },
      render: {
        title: "تفويض Render بالتوكن الرسمي",
        authUrl: "https://dashboard.render.com/u/settings#api-keys",
        authLabel: "↗ فتح Render لإنشاء API Key",
        placeholder: "rnd_...",
        endpointPlaceholder: "اسم الخدمة أو رابطها (اختياري)"
      },
      cloudflare: {
        title: "تفويض Cloudflare بالتوكن الرسمي",
        authUrl: "https://dash.cloudflare.com/profile/api-tokens",
        authLabel: "↗ فتح Cloudflare لإنشاء API Token",
        placeholder: "أدخل Cloudflare API Token...",
        endpointPlaceholder: "اسم النطاق أو المشروع (اختياري)"
      },
      supabase: {
        title: "تفويض Supabase بالتوكن الرسمي",
        authUrl: "https://supabase.com/dashboard/account/tokens",
        authLabel: "↗ فتح Supabase لإنشاء Access Token",
        placeholder: "sbp_...",
        endpointPlaceholder: "رابط مشروع Supabase (اختياري)"
      }
    };

    function openRealAuthModal(extId, currentInfo) {
      var cfg = PROVIDER_AUTH_URLS[extId];
      if (!cfg) return;
      var old = document.getElementById("yaiRealAuthModal");
      if (old) old.remove();
      var connected = Boolean(currentInfo && currentInfo.connected);
      var ov = document.createElement("div");
      ov.id = "yaiRealAuthModal";
      ov.dir = "rtl";
      ov.style.cssText = "position:fixed;inset:0;z-index:99999;background:rgba(0,0,0,.72);display:flex;align-items:center;justify-content:center;padding:16px;";
      ov.innerHTML =
        "<div style='width:100%;max-width:440px;background:#1c1c1e;color:#fff;border:1px solid #2c2c2e;border-radius:18px;padding:18px;display:flex;flex-direction:column;gap:12px;box-shadow:0 20px 50px rgba(0,0,0,.6);'>" +
          "<div style='display:flex;align-items:center;justify-content:space-between;gap:8px;'>" +
            "<strong style='font-size:15px;'>" + esc(cfg.title) + "</strong>" +
            "<button type='button' id='yaiAuthClose' style='background:#2c2c2e;color:#fff;border:0;border-radius:8px;width:30px;height:30px;cursor:pointer;'>✕</button>" +
          "</div>" +
          (connected
            ? "<div style='background:rgba(52,199,89,.14);border:1px solid rgba(52,199,89,.35);color:#86efac;padding:10px;border-radius:12px;font-size:12.5px;'>متصل فعلياً ✓ " + esc(currentInfo.repo || currentInfo.login || currentInfo.project_name || extId) + "</div>" +
              (extId === "github"
                ? "<a href='/github' style='background:#16a34a;color:#fff;text-decoration:none;text-align:center;border-radius:10px;padding:10px;font-weight:800;font-size:13px;'>💻 فتح بيئة تطوير GitHub الكاملة (/github)</a>" +
                  "<div id='yaiGhReposBox' style='max-height:180px;overflow:auto;display:flex;flex-direction:column;gap:6px;font-size:12px;'></div>" +
                  "<button type='button' id='yaiGhUseBtn' style='background:#2563eb;color:#fff;border:0;border-radius:10px;padding:10px;font-weight:700;cursor:pointer;'>استخدام @GitHub Workspace في المحادثة</button>"
                : "") +
              "<button type='button' id='yaiAuthDisconnect' style='background:#dc2626;color:#fff;border:0;border-radius:10px;padding:10px;font-weight:700;cursor:pointer;'>فصل الربط وحذف التوكن</button>"
            : "<div style='font-size:12.5px;color:#d1d1d6;line-height:1.6;'>اضغط الرابط المباشر لإنشاء توكن الصلاحية من الموقع الرسمي، ثم الصقه هنا ليتم التحقق منه فعلياً عبر الخادم (لن يُعرض «مربوط» إلا بعد نجاح التحقق).</div>" +
              "<a href='" + cfg.authUrl + "' target='_blank' rel='noopener noreferrer' style='background:#2563eb;color:#fff;text-decoration:none;text-align:center;border-radius:10px;padding:10px;font-size:12.5px;font-weight:700;'>" + esc(cfg.authLabel) + "</a>" +
              (cfg.fineUrl ? "<a href='" + cfg.fineUrl + "' target='_blank' rel='noopener noreferrer' style='background:#2c2c2e;color:#fff;text-decoration:none;text-align:center;border-radius:10px;padding:8px;font-size:12px;font-weight:600;'>" + esc(cfg.fineLabel) + "</a>" : "") +
              "<input id='yaiAuthTokenInp' type='password' autocomplete='off' placeholder='" + esc(cfg.placeholder) + "' style='width:100%;background:#111;color:#fff;border:1px solid #3a3a3c;border-radius:10px;padding:10px;font-size:13px;direction:ltr;' />" +
              (cfg.endpointPlaceholder ? "<input id='yaiAuthProjInp' type='text' placeholder='" + esc(cfg.endpointPlaceholder) + "' style='width:100%;background:#111;color:#fff;border:1px solid #3a3a3c;border-radius:10px;padding:10px;font-size:13px;' />" : "") +
              (extId === "github" ? "<label style='display:flex;align-items:center;gap:8px;font-size:12px;color:#d1d1d6;'><input type='checkbox' id='yaiGhWriteChk' /> تفعيل صلاحية الكتابة والتطوير (Branches / Commits / PRs)</label>" : "") +
              "<div id='yaiAuthErr' style='color:#ff6961;font-size:12px;min-height:16px;'></div>" +
              "<button type='button' id='yaiAuthSubmit' style='background:#34c759;color:#052e16;border:0;border-radius:10px;padding:10px;font-weight:800;cursor:pointer;'>تحقق واربط الآن</button>"
          ) +
        "</div>";
      document.body.appendChild(ov);
      ov.addEventListener("click", function (e) { if (e.target === ov) ov.remove(); });
      ov.querySelector("#yaiAuthClose").addEventListener("click", function () { ov.remove(); });

      if (connected) {
        if (extId === "github") {
          api("/api/github/repos").then(function (r) {
            var box = ov.querySelector("#yaiGhReposBox");
            if (!box) return;
            var list = (r && r.repos) || [];
            if (!list.length) { box.textContent = "لا توجد مستودعات ظاهرة لهذا التوكن."; return; }
            box.innerHTML = list.slice(0, 12).map(function (repo) {
              var fn = repo.full_name || repo.name || "";
              return "<button type='button' data-repo='" + esc(fn) + "' style='text-align:right;background:#2c2c2e;color:#fff;border:0;border-radius:8px;padding:7px 10px;cursor:pointer;direction:ltr;'>" + esc(fn) + "</button>";
            }).join("");
            box.querySelectorAll("[data-repo]").forEach(function (rb) {
              rb.addEventListener("click", function () {
                var full = rb.getAttribute("data-repo");
                state.attachedChips.push({ label: "@GitHub:" + full, icon: "ico-github" });
                B.renderChips();
                ov.remove();
                B.switchView("chat");
                toast("تم إرفاق المستودع " + full + " ✓");
              });
            });
          }).catch(function () {});
          var useBtn = ov.querySelector("#yaiGhUseBtn");
          if (useBtn) useBtn.addEventListener("click", function () {
            state.attachedChips.push({ label: "@GitHub Workspace", icon: "ico-github" });
            B.renderChips();
            ov.remove();
            B.switchView("chat");
          });
        }
        ov.querySelector("#yaiAuthDisconnect").addEventListener("click", async function () {
          try {
            if (extId === "github") await api("/api/github/disconnect", { method: "POST" });
            else await api("/api/capabilities/plugins/disconnect", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ plugin_id: extId }) });
            await hydrateSession();
            B.renderExtensions();
            ov.remove();
            toast("تم فصل الربط وحذف التوكن ✓");
          } catch (err) {
            toast("تعذر الفصل: " + err.message);
          }
        });
      } else {
        ov.querySelector("#yaiAuthSubmit").addEventListener("click", async function () {
          var tok = (ov.querySelector("#yaiAuthTokenInp").value || "").trim();
          var errBox = ov.querySelector("#yaiAuthErr");
          var submitBtn = ov.querySelector("#yaiAuthSubmit");
          errBox.textContent = "";
          if (tok.length < 10) {
            errBox.textContent = "يرجى لصق توكن حقيقي لا يقل عن 10 أحرف.";
            return;
          }
          submitBtn.disabled = true;
          submitBtn.textContent = "⏳ جاري التحقق من التوكن...";
          try {
            if (extId === "github") {
              var writeOn = Boolean(ov.querySelector("#yaiGhWriteChk").checked);
              await api("/api/github/connect", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ token: tok, write_enabled: writeOn })
              });
            } else {
              var projEl = ov.querySelector("#yaiAuthProjInp");
              await api("/api/capabilities/plugins/connect", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                  plugin_id: extId,
                  token: tok,
                  project_name: projEl ? (projEl.value || "").trim() : ""
                })
              });
            }
            await hydrateSession();
            B.renderExtensions();
            ov.remove();
            toast("تم التفويض والربط الفعلي بالتوكن ✓");
          } catch (err) {
            var msg = String(err && err.message || "");
            if (/authentication required|401/i.test(msg)) {
              errBox.innerHTML =
                "يجب تسجيل الدخول إلى حسابك في <strong>Yemen AI</strong> أولاً لحفظ التوكن باسم حسابك بأمان.<br/>" +
                "<div style='display:flex;gap:8px;margin-top:8px;flex-wrap:wrap;'>" +
                  "<a href='/api/auth/google/login?next=/assistant' style='background:#2563eb;color:#fff;text-decoration:none;border-radius:8px;padding:6px 10px;font-size:12px;font-weight:700;'>↗ الدخول بـ Google</a>" +
                  "<a href='/login' style='background:#2c2c2e;color:#fff;text-decoration:none;border-radius:8px;padding:6px 10px;font-size:12px;font-weight:700;'>↗ صفحة الدخول</a>" +
                "</div>";
            } else {
              errBox.textContent = "فشل التحقق: " + (msg || "توكن غير صالح");
            }
            submitBtn.disabled = false;
            submitBtn.textContent = "تحقق واربط الآن";
          }
        });
      }
    }

    if (extId === "gdrive") {
      try {
        var st = await api("/api/drive/status");
        if (st.connected) {
          await api("/api/drive/workspace");
          toast("تم التحقق من مزامنة Google Drive بنجاح ✓");
        } else {
          toast("يرجى تفويض Google Drive أولاً — جارٍ التحويل...");
          window.location.href = "/api/auth/google/login?next=/assistant";
        }
      } catch (_) {
        window.location.href = "/api/auth/google/login?next=/assistant";
      }
      return;
    }
    if (extId === "github") {
      var ghInfo = { connected: false };
      try { ghInfo = await api("/api/github/status"); } catch (_) {}
      openRealAuthModal("github", ghInfo);
      return;
    }
    var extObj = state.extensions.find(function (x) { return x.id === extId; });
    if (extObj && extObj.kind === "command" && extObj.command) {
      B.switchView("chat");
      if (extObj.command === "/cyber") B.openModule("cyber");
      else if (typeof window.__YAI_SEND_OVERRIDE === "function") window.__YAI_SEND_OVERRIDE(extObj.command);
      return;
    }
    if (extObj && extObj.cat !== "native" && extId !== "gdrive" && extId !== "github") {
      if (!PROVIDER_AUTH_URLS[extId]) {
        PROVIDER_AUTH_URLS[extId] = {
          title: "تفويض " + (extObj.name || extId) + " بالتوكن الرسمي",
          authUrl: extObj.authUrl || "https://github.com/settings/tokens",
          authLabel: "↗ فتح صفحة إنشاء API Token لـ " + (extObj.name || extId),
          placeholder: "أدخل توكن الصلاحية الحقيقي...",
          endpointPlaceholder: "اسم المشروع أو رابط الخدمة (اختياري)"
        };
      }
      openRealAuthModal(extId, { connected: Boolean(extObj.linked), project_name: extObj.name || extId });
      return;
    }
    toast("هذا المكون يتطلب تفويضاً وربطاً بالتوكن الرسمي قبل تشغيله.");
  };

  var gAuthBtn = $("accGoogleBtn");
  if (gAuthBtn) {
    gAuthBtn.addEventListener("click", function () {
      window.location.href = "/api/auth/google/login?next=/assistant";
    });
  }

  function normalizeVoiceWords(value) {
    return String(value || "").trim().split(/\s+/).filter(Boolean);
  }

  function mergeVoiceTranscriptSegments(segments) {
    var out = [];
    for (var idx = 0; idx < (segments || []).length; idx++) {
      var words = normalizeVoiceWords(segments[idx]);
      if (!words.length) continue;
      if (!out.length) {
        out = words.slice();
        continue;
      }
      var joinedOut = out.join(" ");
      var joinedNew = words.join(" ");
      if (joinedOut === joinedNew || joinedOut.indexOf(joinedNew) !== -1) continue;
      if (joinedNew.indexOf(joinedOut) === 0) {
        out = words.slice();
        continue;
      }
      var maxOverlap = Math.min(out.length, words.length);
      var overlap = 0;
      for (var k = maxOverlap; k >= 1; k--) {
        var tail = out.slice(out.length - k).join(" ");
        var head = words.slice(0, k).join(" ");
        if (tail === head) {
          overlap = k;
          break;
        }
      }
      out = out.concat(words.slice(overlap));
    }
    return out.join(" ");
  }

  function startVoiceRecording() {
    var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) return null;
    var rec = new SR();
    rec.lang = state.lang === "en" ? "en-US" : "ar-SA";
    rec.continuous = true;
    rec.interimResults = true;
    rec.onresult = function (ev) {
      var segments = [];
      for (let i = 0; i < ev.results.length; i++) {
        segments.push(ev.results[i][0].transcript);
      }
      var merged = mergeVoiceTranscriptSegments(segments);
      var inp = $("message");
      if (inp && merged) inp.value = merged;
    };
    return rec;
  }

  /* ── 5. Security/RBAC Lock + Real Message Feedback ─────────────────── */
  function lockClientRoleEscalation() {
    var roleSel = $("accRoleSelect");
    if (roleSel) {
      roleSel.disabled = true;
      roleSel.title = "الدور يُحدَّد من الخادم فقط ولا يمكن تغييره محلياً";
    }
  }

  var msgsWrap = $("messagesWrap");
  if (msgsWrap) {
    msgsWrap.addEventListener("click", async function (ev) {
      var likeBtn = ev.target.closest("[data-like]");
      if (!likeBtn) return;
      var chat = B.getActiveChat();
      var idx = Number(likeBtn.getAttribute("data-like"));
      var m = chat && chat.messages ? chat.messages[idx] : null;
      if (!m) return;
      try {
        await api("/api/chat/feedback", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            session_id: String(chat.id),
            message: "",
            answer: String(m.text || "").slice(0, 1000),
            rating: 1,
            notes: "user_like"
          })
        });
        toast("تم حفظ تقييمك في الخادم ✓");
      } catch (_) {}
    });
  }

  lockClientRoleEscalation();
  hydrateSession();

  /* ── Smooth Mobile Swipe Gesture for Sidebar Drawer (Passive = zero scroll lag) ── */
  (function initSwipeDrawer() {
    var startX = 0, startY = 0, tracking = false;
    function getEls() {
      return { sb: $("sidebar"), bd: $("sbBackdrop") };
    }
    document.addEventListener("touchstart", function (e) {
      if (window.innerWidth > 860 || !e.touches || e.touches.length !== 1) return;
      var t = e.target;
      if (t && (t.closest("pre") || t.closest("code") || t.closest("input") || t.closest("textarea"))) {
        tracking = false;
        return;
      }
      startX = e.touches[0].clientX;
      startY = e.touches[0].clientY;
      tracking = true;
    }, { passive: true });
    document.addEventListener("touchend", function (e) {
      if (!tracking || window.innerWidth > 860 || !e.changedTouches || !e.changedTouches.length) return;
      tracking = false;
      var dx = e.changedTouches[0].clientX - startX;
      var dy = e.changedTouches[0].clientY - startY;
      if (Math.abs(dx) < 52 || Math.abs(dx) < Math.abs(dy) * 1.45) return;
      var els = getEls();
      if (!els.sb || !els.bd) return;
      var isRtl = document.documentElement.dir !== "ltr";
      var open = els.sb.classList.contains("mobile-open");
      if (!open) {
        if ((isRtl && dx < -52) || (!isRtl && dx > 52)) {
          els.sb.classList.add("mobile-open");
          els.bd.classList.add("open");
        }
      } else {
        if ((isRtl && dx > 52) || (!isRtl && dx < -52)) {
          els.sb.classList.remove("mobile-open");
          els.bd.classList.remove("open");
        }
      }
    }, { passive: true });
  })();

  /* ── Direct Live Voice Call (Real back-and-forth voice conversation) ── */
  function getSavedVoiceRate() {
    var v = Number(localStorage.getItem("yai_voice_rate") || state.voiceSpeed || "1.15");
    return isFinite(v) && v >= 0.7 && v <= 2.0 ? v : 1.15;
  }

  function pickPreferredVoice(langCode) {
    if (!window.speechSynthesis) return null;
    var voices = window.speechSynthesis.getVoices() || [];
    var savedUri = localStorage.getItem("yai_voice_uri") || "";
    if (savedUri) {
      var found = voices.find(function (v) { return v.voiceURI === savedUri || v.name === savedUri; });
      if (found) return found;
    }
    var prefix = (langCode || "ar").slice(0, 2).toLowerCase();
    return voices.find(function (v) { return String(v.lang || "").toLowerCase().indexOf(prefix) === 0; }) || voices[0] || null;
  }

  function stripForSpeech(text) {
    return String(text || "")
      .replace(/```[\s\S]*?```/g, " يوجد كود برمجي في المحادثة. ")
      .replace(/`([^`]+)`/g, "$1")
      .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
      .replace(/[#*_~>|]/g, " ")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, 900);
  }

  function openLiveVoiceCall() {
    var old = document.getElementById("yaiVoiceCallOverlay");
    if (old) old.remove();

    var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    var callActive = true;
    var muted = false;
    var busy = false;
    var recog = null;
    var callLang = localStorage.getItem("yai_call_lang") || "ar-SA";

    var ov = document.createElement("div");
    ov.id = "yaiVoiceCallOverlay";
    ov.dir = "rtl";
    ov.style.cssText = "position:fixed;inset:0;z-index:99998;background:#050811;color:#fff;display:flex;flex-direction:column;align-items:center;justify-content:space-between;padding:calc(20px + env(safe-area-inset-top,0px)) 20px calc(24px + env(safe-area-inset-bottom,0px));";
    ov.innerHTML =
      "<style>@keyframes yaiOrbPulse{0%,100%{transform:scale(1);box-shadow:0 0 40px rgba(59,130,246,.35)}50%{transform:scale(1.09);box-shadow:0 0 70px rgba(52,199,89,.55)}}</style>" +
      "<div style='width:100%;max-width:480px;display:flex;align-items:center;justify-content:space-between;gap:10px;'>" +
        "<div style='display:flex;align-items:center;gap:8px;'><span style='width:10px;height:10px;border-radius:50%;background:#34c759;display:inline-block;'></span><strong style='font-size:15px;'>اتصال صوتي مباشر · Yemen AI</strong></div>" +
        "<button type='button' id='vcSettingsToggle' style='background:#1c1c1e;color:#fff;border:1px solid #2c2c2e;border-radius:999px;padding:6px 12px;font-size:12px;font-weight:700;cursor:pointer;'>⚙️ الصوت</button>" +
      "</div>" +
      "<div id='vcSettingsPanel' style='display:none;width:100%;max-width:480px;background:#141824;border:1px solid #263048;border-radius:16px;padding:12px;flex-direction:column;gap:10px;'>" +
        "<label style='font-size:12px;color:#cbd5e1;display:flex;flex-direction:column;gap:4px;'>اختيار الصوت" +
          "<select id='vcVoiceSel' style='background:#0b1220;color:#fff;border:1px solid #334155;border-radius:10px;padding:8px;font-size:13px;'></select>" +
        "</label>" +
        "<div style='display:flex;gap:8px;'>" +
          "<label style='flex:1;font-size:12px;color:#cbd5e1;display:flex;flex-direction:column;gap:4px;'>السرعة" +
            "<select id='vcSpeedSel' style='background:#0b1220;color:#fff;border:1px solid #334155;border-radius:10px;padding:8px;font-size:13px;'>" +
              "<option value='0.95'>هادئ (0.95x)</option>" +
              "<option value='1.05'>طبيعي (1.05x)</option>" +
              "<option value='1.15'>سريع (1.15x)</option>" +
              "<option value='1.3'>سريع جداً (1.3x)</option>" +
              "<option value='1.45'>خاطف (1.45x)</option>" +
            "</select>" +
          "</label>" +
          "<label style='flex:1;font-size:12px;color:#cbd5e1;display:flex;flex-direction:column;gap:4px;'>لغة الاستماع" +
            "<select id='vcLangSel' style='background:#0b1220;color:#fff;border:1px solid #334155;border-radius:10px;padding:8px;font-size:13px;'>" +
              "<option value='ar-SA'>العربية</option>" +
              "<option value='ar-YE'>العربية (اليمن)</option>" +
              "<option value='en-US'>English</option>" +
            "</select>" +
          "</label>" +
        "</div>" +
      "</div>" +
      "<div style='display:flex;flex-direction:column;align-items:center;gap:18px;text-align:center;max-width:440px;width:100%;'>" +
        "<button type='button' id='vcOrb' title='اضغط للمقاطعة والتحدث' style='width:156px;height:156px;border-radius:50%;border:0;cursor:pointer;background:radial-gradient(circle at 35% 30%,#60a5fa,#1d4ed8 55%,#0b1220);animation:yaiOrbPulse 2s ease-in-out infinite;display:flex;align-items:center;justify-content:center;font-size:44px;color:#fff;'>🎙️</button>" +
        "<div id='vcStatus' style='font-size:18px;font-weight:800;'>جاري الاتصال...</div>" +
        "<div id='vcTranscript' style='min-height:48px;max-height:130px;overflow-y:auto;font-size:14px;color:#cbd5e1;line-height:1.6;padding:0 8px;'>ابدأ بالكلام مباشرة — سأستمع لك وأرد عليك فوراً كالمكالمة الحقيقية.</div>" +
      "</div>" +
      "<div style='width:100%;max-width:420px;display:flex;align-items:center;justify-content:space-around;gap:12px;'>" +
        "<button type='button' id='vcMuteBtn' style='min-width:64px;height:56px;padding:0 16px;border-radius:999px;border:1px solid #334155;background:#1e293b;color:#fff;font-size:13px;font-weight:700;cursor:pointer;'>🎤 كتم</button>" +
        "<button type='button' id='vcInterruptBtn' style='min-width:64px;height:56px;padding:0 16px;border-radius:999px;border:1px solid #3b82f6;background:rgba(59,130,246,.2);color:#93c5fd;font-size:13px;font-weight:700;cursor:pointer;'>✋ قاطع</button>" +
        "<button type='button' id='vcEndBtn' style='min-width:74px;height:56px;padding:0 20px;border-radius:999px;border:0;background:#dc2626;color:#fff;font-size:14px;font-weight:800;cursor:pointer;'>إنهاء</button>" +
      "</div>";
    document.body.appendChild(ov);

    var statusEl = ov.querySelector("#vcStatus");
    var trEl = ov.querySelector("#vcTranscript");
    var orbEl = ov.querySelector("#vcOrb");
    var voiceSel = ov.querySelector("#vcVoiceSel");
    var speedSel = ov.querySelector("#vcSpeedSel");
    var langSel = ov.querySelector("#vcLangSel");
    var settingsPanel = ov.querySelector("#vcSettingsPanel");

    speedSel.value = String(getSavedVoiceRate());
    if (!speedSel.value) speedSel.value = "1.15";
    langSel.value = callLang;

    function fillVoices() {
      if (!window.speechSynthesis) {
        voiceSel.innerHTML = "<option value=''>المتصفح لا يدعم النطق الصوتي</option>";
        return;
      }
      var voices = window.speechSynthesis.getVoices() || [];
      var sorted = voices.slice().sort(function (a, b) {
        var aAr = String(a.lang || "").toLowerCase().indexOf("ar") === 0 ? 0 : 1;
        var bAr = String(b.lang || "").toLowerCase().indexOf("ar") === 0 ? 0 : 1;
        return aAr - bAr;
      });
      var saved = localStorage.getItem("yai_voice_uri") || "";
      voiceSel.innerHTML = sorted.length
        ? sorted.map(function (v) {
            var sel = (v.voiceURI === saved || v.name === saved) ? " selected" : "";
            return "<option value='" + esc(v.voiceURI) + "'" + sel + ">" + esc(v.name) + " (" + esc(v.lang) + ")</option>";
          }).join("")
        : "<option value=''>الصوت الافتراضي للجهاز</option>";
    }
    fillVoices();
    if (window.speechSynthesis && "onvoiceschanged" in window.speechSynthesis) {
      window.speechSynthesis.onvoiceschanged = fillVoices;
    }

    voiceSel.addEventListener("change", function () {
      try { localStorage.setItem("yai_voice_uri", voiceSel.value); } catch (_) {}
      speakReply("تم اختيار هذا الصوت بنجاح.", false);
    });
    speedSel.addEventListener("change", function () {
      try {
        localStorage.setItem("yai_voice_rate", speedSel.value);
        state.voiceSpeed = speedSel.value;
      } catch (_) {}
    });
    langSel.addEventListener("change", function () {
      callLang = langSel.value;
      try { localStorage.setItem("yai_call_lang", callLang); } catch (_) {}
      stopListening();
      if (!busy && !muted) startListening();
    });
    ov.querySelector("#vcSettingsToggle").addEventListener("click", function () {
      settingsPanel.style.display = settingsPanel.style.display === "flex" ? "none" : "flex";
    });

    function setVisual(mode, text) {
      statusEl.textContent = text;
      if (mode === "listen") {
        orbEl.style.background = "radial-gradient(circle at 35% 30%,#4ade80,#15803d 55%,#052e16)";
        orbEl.textContent = "🎙️";
      } else if (mode === "think") {
        orbEl.style.background = "radial-gradient(circle at 35% 30%,#fbbf24,#b45309 55%,#1c1917)";
        orbEl.textContent = "⏳";
      } else if (mode === "speak") {
        orbEl.style.background = "radial-gradient(circle at 35% 30%,#60a5fa,#1d4ed8 55%,#0b1220)";
        orbEl.textContent = "🔊";
      } else {
        orbEl.style.background = "radial-gradient(circle at 35% 30%,#64748b,#334155 55%,#0f172a)";
        orbEl.textContent = "🔇";
      }
    }

    function stopListening() {
      if (recog) {
        try { recog.onend = null; recog.stop(); } catch (_) {}
        recog = null;
      }
    }

    function speakReply(text, resumeListenAfter) {
      if (!callActive) return;
      var clean = stripForSpeech(text);
      if (!clean || !window.speechSynthesis) {
        busy = false;
        if (resumeListenAfter && callActive && !muted) startListening();
        return;
      }
      try { window.speechSynthesis.cancel(); } catch (_) {}
      var u = new SpeechSynthesisUtterance(clean);
      u.lang = callLang.indexOf("en") === 0 ? "en-US" : "ar-SA";
      u.rate = getSavedVoiceRate();
      var chosen = pickPreferredVoice(u.lang);
      if (chosen) u.voice = chosen;
      setVisual("speak", "يتحدث الآن...");
      u.onend = function () {
        busy = false;
        if (callActive && resumeListenAfter && !muted) startListening();
      };
      u.onerror = function () {
        busy = false;
        if (callActive && resumeListenAfter && !muted) startListening();
      };
      try {
        window.speechSynthesis.speak(u);
      } catch (_) {
        busy = false;
        if (callActive && resumeListenAfter && !muted) startListening();
      }
    }

    async function handleUserTurn(transcript) {
      if (!callActive || !transcript || busy) return;
      busy = true;
      stopListening();
      trEl.textContent = "أنت: " + transcript;
      setVisual("think", "جاري التفكير...");
      try {
        var chat = B.getActiveChat();
        var sid = String(chat.id || "voice").replace(/[^A-Za-z0-9_.:-]/g, "-").slice(0, 120);
        chat.messages.push({ role: "user", text: transcript });
        var data = await api("/api/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            session_id: sid,
            message: "[مكالمة صوتية مباشرة — أجب بإيجاز وبطريقة طبيعية ومحاوِرة كالمكالمة]\n" + transcript,
            mode: "fast"
          })
        });
        var reply = (data && (data.reply || data.answer)) || "لم أتمكن من الرد الآن.";
        chat.messages.push({ role: "ai", text: reply, mode: "voice" });
        B.renderChat();
        trEl.textContent = reply;
        speakReply(reply, true);
      } catch (err) {
        trEl.textContent = "تعذر الاتصال بالخادم: " + (err.message || "");
        busy = false;
        if (callActive && !muted) setTimeout(startListening, 900);
      }
    }

    function startListening() {
      if (!callActive || muted || busy) return;
      if (!SR) {
        setVisual("muted", "المتصفح لا يدعم المايك");
        trEl.textContent = "هذا المتصفح لا يدعم التعرف المباشر على الصوت (جرّب Chrome على الجوال).";
        return;
      }
      stopListening();
      try {
        recog = new SR();
        recog.lang = callLang;
        recog.continuous = false;
        recog.interimResults = true;
        var finalText = "";
        setVisual("listen", "أستمع لك الآن...");
        recog.onresult = function (e) {
          var interim = "";
          for (var i = e.resultIndex; i < e.results.length; i++) {
            var res = e.results[i];
            if (res.isFinal) finalText += " " + res[0].transcript;
            else interim += res[0].transcript;
          }
          var shown = (finalText + " " + interim).trim();
          if (shown) trEl.textContent = "أنت: " + shown;
        };
        recog.onerror = function () {
          if (callActive && !muted && !busy) {
            setTimeout(startListening, 600);
          }
        };
        recog.onend = function () {
          var spoken = finalText.trim();
          if (spoken) {
            handleUserTurn(spoken);
          } else if (callActive && !muted && !busy) {
            setTimeout(startListening, 350);
          }
        };
        recog.start();
      } catch (_) {
        setVisual("muted", "اسمح باستخدام الميكروفون");
      }
    }

    function interruptAndListen() {
      try { window.speechSynthesis && window.speechSynthesis.cancel(); } catch (_) {}
      busy = false;
      muted = false;
      ov.querySelector("#vcMuteBtn").textContent = "🎤 كتم";
      startListening();
    }

    function endCall() {
      callActive = false;
      stopListening();
      try { window.speechSynthesis && window.speechSynthesis.cancel(); } catch (_) {}
      ov.remove();
    }

    orbEl.addEventListener("click", interruptAndListen);
    ov.querySelector("#vcInterruptBtn").addEventListener("click", interruptAndListen);
    ov.querySelector("#vcMuteBtn").addEventListener("click", function (ev) {
      muted = !muted;
      ev.currentTarget.textContent = muted ? "🔇 تشغيل" : "🎤 كتم";
      if (muted) {
        stopListening();
        setVisual("muted", "الميكروفون مكتوم");
      } else {
        startListening();
      }
    });
    ov.querySelector("#vcEndBtn").addEventListener("click", endCall);

    startListening();
  }

  var liveCallBtn = $("liveVoiceCallBtn");
  if (liveCallBtn) {
    liveCallBtn.addEventListener("click", openLiveVoiceCall);
  }
  window.__YAI_OPEN_LIVE_CALL = openLiveVoiceCall;

  /* ── Mobile/Browser Back Button stays inside the app -> returns to main chat ── */
  (function initBackToHomeGuard() {
    var origSwitch = B.switchView;
    var handlingPop = false;
    try {
      if (!window.history.state || !window.history.state.yaiRoot) {
        window.history.replaceState({ yaiRoot: true, yaiView: "chat" }, "");
        window.history.pushState({ yaiView: "chat", yaiGuard: true }, "");
      }
    } catch (_) {}
    if (typeof origSwitch === "function") {
      B.switchView = function (v) {
        var r = origSwitch.apply(this, arguments);
        if (!handlingPop && v && v !== "chat") {
          try { window.history.pushState({ yaiView: v }, ""); } catch (_) {}
        }
        return r;
      };
    }
    window.addEventListener("popstate", function () {
      var openModal = document.querySelector(".modal-backdrop.open, #yaiRealAuthModal");
      if (openModal) {
        if (openModal.id === "yaiRealAuthModal") openModal.remove();
        else openModal.classList.remove("open");
        try { window.history.pushState({ yaiView: state.activeView || "chat", yaiGuard: true }, ""); } catch (_) {}
        return;
      }
      var sb = $("sidebar");
      var bd = $("sbBackdrop");
      if (sb && sb.classList.contains("mobile-open")) {
        sb.classList.remove("mobile-open");
        if (bd) bd.classList.remove("open");
        try { window.history.pushState({ yaiView: state.activeView || "chat", yaiGuard: true }, ""); } catch (_) {}
        return;
      }
      if (state.activeView && state.activeView !== "chat") {
        handlingPop = true;
        try { origSwitch("chat"); } finally { handlingPop = false; }
        try { window.history.pushState({ yaiView: "chat", yaiGuard: true }, ""); } catch (_) {}
        return;
      }
      // On home chat screen, re-push guard so accidental Back doesn't exit immediately
      try { window.history.pushState({ yaiView: "chat", yaiGuard: true }, ""); } catch (_) {}
    });
  })();

  /* ── Live Voice Recording Waveform + Instant Transcribe & Send ─────── */
  (function initInstantVoiceRecorder() {
    var recBtn = $("voiceRecordButton");
    var sendBtn = $("sendMessage");
    if (!recBtn) return;

    var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    var activeRec = null;
    var isRecording = false;
    var recSegments = [];
    var recInterim = "";
    var barEl = null;

    function injectEqCss() {
      if (document.getElementById("yaiEqStyles")) return;
      var st = document.createElement("style");
      st.id = "yaiEqStyles";
      st.textContent =
        "@keyframes yaiEqBounce{0%,100%{height:6px;opacity:.55}50%{height:22px;opacity:1}}" +
        "#yaiRecBar{display:flex;align-items:center;gap:10px;padding:8px 12px;margin-bottom:8px;border-radius:16px;background:rgba(239,68,68,.14);border:1px solid rgba(239,68,68,.42);color:#fff;}" +
        "#yaiRecBar .yai-eq{display:inline-flex;align-items:center;gap:3px;height:24px;flex-shrink:0;}" +
        "#yaiRecBar .yai-eq span{width:3.5px;border-radius:99px;background:#ef4444;animation:yaiEqBounce .85s ease-in-out infinite;}" +
        "#yaiRecBar .yai-eq span:nth-child(2){animation-delay:.12s}" +
        "#yaiRecBar .yai-eq span:nth-child(3){animation-delay:.24s}" +
        "#yaiRecBar .yai-eq span:nth-child(4){animation-delay:.36s}" +
        "#yaiRecBar .yai-eq span:nth-child(5){animation-delay:.18s}";
      document.head.appendChild(st);
    }

    function cleanupUI() {
      isRecording = false;
      recBtn.style.background = "";
      recBtn.style.color = "";
      recBtn.setAttribute("aria-pressed", "false");
      recBtn.setAttribute("aria-label", "تسجيل صوتي");
      if (barEl) { barEl.remove(); barEl = null; }
    }

    function currentText() {
      var merged = mergeVoiceTranscriptSegments(recSegments);
      return (merged + (recInterim ? " " + recInterim : "")).trim();
    }

    function stopAndSend(shouldSend) {
      var text = currentText();
      var r = activeRec;
      activeRec = null;
      if (r) {
        try { r.onend = null; r.onerror = null; r.stop(); } catch (_) {}
      }
      cleanupUI();
      if (shouldSend && text) {
        var inp = $("message");
        if (inp) inp.value = "";
        if (typeof window.__YAI_SEND_OVERRIDE === "function") {
          window.__YAI_SEND_OVERRIDE(text);
        }
      } else if (!shouldSend) {
        toast("تم إلغاء التسجيل الصوتي");
      } else {
        toast("لم يُلتقط أي كلام — حاول مرة أخرى");
      }
    }

    function startRecording() {
      if (!SR) {
        toast("متصفحك لا يدعم التفريغ الصوتي المباشر (جرّب Chrome)");
        return;
      }
      injectEqCss();
      recSegments = [];
      recInterim = "";
      isRecording = true;
      recBtn.setAttribute("aria-pressed", "true");
      recBtn.setAttribute("aria-label", "إيقاف التسجيل الصوتي");

      recBtn.style.background = "#dc2626";
      recBtn.style.color = "#fff";

      var wrap = document.querySelector(".composer-wrap");
      if (wrap) {
        barEl = document.createElement("div");
        barEl.id = "yaiRecBar";
        barEl.dir = "rtl";
        barEl.innerHTML =
          "<div class='yai-eq' aria-hidden='true'><span></span><span></span><span></span><span></span><span></span></div>" +
          "<div id='yaiRecLiveText' style='flex:1;min-width:0;font-size:13px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;'>جارٍ الاستماع... تكلّم الآن</div>" +
          "<button type='button' id='yaiRecCancel' style='background:#2c2c2e;color:#fff;border:0;border-radius:999px;padding:5px 10px;font-size:12px;font-weight:700;cursor:pointer;'>✕</button>" +
          "<button type='button' id='yaiRecSend' style='background:#22c55e;color:#052e16;border:0;border-radius:999px;padding:5px 12px;font-size:12px;font-weight:800;cursor:pointer;'>إرسال ↗</button>";
        wrap.insertBefore(barEl, wrap.firstChild);
        barEl.querySelector("#yaiRecCancel").addEventListener("click", function () { stopAndSend(false); });
        barEl.querySelector("#yaiRecSend").addEventListener("click", function () { stopAndSend(true); });
      }

      try {
        activeRec = new SR();
        activeRec.lang = localStorage.getItem("yai_call_lang") || "ar-SA";
        activeRec.continuous = true;
        activeRec.interimResults = true;
        activeRec.onresult = function (e) {
          recInterim = "";
          for (var i = e.resultIndex; i < e.results.length; i++) {
            var res = e.results[i];
            if (res.isFinal) recSegments.push(res[0].transcript);
            else recInterim += res[0].transcript;
          }
          var txt = currentText();
          var liveEl = document.getElementById("yaiRecLiveText");
          if (liveEl) liveEl.textContent = txt || "جارٍ الاستماع... تكلّم الآن";
          var inp = $("message");
          if (inp && txt) inp.value = txt;
        };
        activeRec.onerror = function (event) {
          var errorName = event && event.error;
          if (errorName === "not-allowed" || errorName === "service-not-allowed" || errorName === "audio-capture") {
            activeRec = null;
            cleanupUI();
            toast(errorName === "audio-capture" ? "تعذر الوصول إلى الميكروفون" : "تم رفض إذن استخدام الميكروفون");
            return;
          }
          if (isRecording) toast("تحقق من إذن الميكروفون");
        };
        activeRec.onend = function () {
          if (isRecording && activeRec) {
            try {
              activeRec.start();
            } catch (_) {
              activeRec = null;
              cleanupUI();
              toast("تعذر استئناف التسجيل الصوتي");
            }
          }
        };
        activeRec.start();
      } catch (_) {
        cleanupUI();
        toast("تعذر تشغيل الميكروفون");
      }
    }

    recBtn.addEventListener("click", function (ev) {
      ev.preventDefault();
      ev.stopImmediatePropagation();
      if (isRecording) stopAndSend(true);
      else startRecording();
    }, true);

    if (sendBtn) {
      sendBtn.addEventListener("click", function (ev) {
        if (!isRecording) return;
        ev.preventDefault();
        ev.stopImmediatePropagation();
        stopAndSend(true);
      }, true);
    }
  })();
})();
