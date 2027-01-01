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

  /* ── 1. Hydrate Real Auth, Drive, Plugins & Projects ───────────────── */
  async function hydrateSession() {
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
          if (u.role === "admin" || u.role === "developer") state.role = u.role;
          else if (u.role === "user") state.role = "user_sub";
        }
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
      var pl = await fetch("/api/capabilities/plugins", { credentials: "include" });
      if (pl.ok) {
        var pData = await pl.json();
        (pData.plugins || []).forEach(function (srv) {
          var local = state.extensions.find(function (e) { return e.id === srv.id || (srv.id === "google_drive" && e.id === "gdrive"); });
          if (local) local.linked = Boolean(srv.connected);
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

    try {
      var mem = await fetch("/api/capabilities/memory/snapshot", { credentials: "include" });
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
        var proj = chat.projectId ? state.projects.find(function (p) { return p.id === chat.projectId; }) : null;
        var prefix = proj && proj.instructions ? ("[تعليمات المشروع: " + proj.name + "]\n" + proj.instructions + "\n\n") : "";
        var sid = (chat.projectId ? ("proj-" + chat.projectId + "-") : "") + String(chat.id);
        var res = await api("/api/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            message: prefix + text,
            session_id: sid.replace(/[^A-Za-z0-9_.:-]/g, "-").slice(0, 120),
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
    if (state.general.autoSpeak) B.speakText(reply);
  };

  /* ── 3. Real Native Modules (Cyber + Live OSS Tools, Studio, Memory, Tasks, Dev) ─ */
  window.__YAI_MODULE_OVERRIDE = function (mod) {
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

  var expBtn = $("actExportChat");
  if (expBtn) {
    expBtn.addEventListener("click", function () {
      var c = B.getActiveChat();
      var md = "# " + (c.title || "Yemen AI Chat") + "\n\n" + (c.messages || []).map(function (m) {
        return "### " + (m.role === "user" ? "المستخدم" : "Yemen AI") + "\n" + (m.text || "");
      }).join("\n\n");
      B.downloadFile("yemen-ai-chat.md", md, "text/markdown;charset=utf-8");
    });
  }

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

  /* ── 5. Security/RBAC Lock + Real Button Wiring for All Controls ──── */
  function lockClientRoleEscalation() {
    var roleSel = $("accRoleSelect");
    if (roleSel) {
      roleSel.disabled = true;
      roleSel.title = "الدور يُحدَّد من الخادم فقط ولا يمكن تغييره محلياً";
    }
  }

  // Real Project Creation -> SQLite (/api/capabilities/projects)
  var saveProjBtn = $("saveProjectBtn");
  if (saveProjBtn) {
    saveProjBtn.addEventListener("click", async function () {
      var nameInp = $("projNameInput");
      var name = nameInp ? nameInp.value.trim() : "";
      if (!name) return;
      try {
        var created = await api("/api/capabilities/projects", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name: name,
            description: ($("projDescInput") && $("projDescInput").value.trim()) || "",
            system_prompt: ($("projInstrInput") && $("projInstrInput").value.trim()) || ""
          })
        });
        if (created && created.project) {
          await hydrateSession();
          toast("تم حفظ المشروع المعزول في قاعدة البيانات ✓");
        }
      } catch (err) {
        toast("تعذر حفظ المشروع: " + err.message);
      }
    });
  }

  // Real Composer Tools (#toolDataBtn, #toolOcrBtn, #toolStudyBtn, #actLinkDrive, #actLinkGithub)
  var toolDataBtn = $("toolDataBtn");
  if (toolDataBtn) {
    toolDataBtn.addEventListener("click", function () {
      var inp = $("message");
      if (inp) {
        inp.value = "/data name,score\nAli,95\nSara,88";
        inp.focus();
      }
    });
  }
  var toolOcrBtn = $("toolOcrBtn");
  if (toolOcrBtn) {
    toolOcrBtn.addEventListener("click", function () {
      var fi = $("hiddenFileInput");
      if (fi) fi.click();
    });
  }
  var toolStudyBtn = $("toolStudyBtn");
  if (toolStudyBtn) {
    toolStudyBtn.addEventListener("click", function () {
      window.location.href = "/training";
    });
  }
  var actLinkDrive = $("actLinkDrive");
  if (actLinkDrive) {
    actLinkDrive.addEventListener("click", async function () {
      try {
        var st = await api("/api/drive/status");
        if (!st.connected) {
          window.location.href = "/api/auth/google/login?next=/assistant";
        } else {
          await api("/api/drive/workspace");
          toast("تم التحقق من مزامنة Google Drive ✓");
        }
      } catch (_) {
        window.location.href = "/api/auth/google/login?next=/assistant";
      }
    });
  }
  var actLinkGithub = $("actLinkGithub");
  if (actLinkGithub) {
    actLinkGithub.addEventListener("click", async function () {
      try {
        var gh = await api("/api/github/status");
        toast(gh.connected ? ("GitHub متصل: " + (gh.repo || "جاهز")) : "افتح المكونات الإضافية لربط مستودع GitHub");
      } catch (_) {
        toast("تحقق من ربط GitHub في المكونات الإضافية");
      }
    });
  }

  // Real Message Feedback ([data-like]) -> POST /api/chat/feedback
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

  // Real Extensions Toggle (#extensionsContent) -> OAuth / Plugins Connect API
  var extHost = $("extensionsContent");
  if (extHost) {
    extHost.addEventListener("click", async function (ev) {
      var btn = ev.target.closest("[data-toggle-ext]");
      if (!btn) return;
      var extId = btn.getAttribute("data-toggle-ext");
      if (extId === "gdrive") {
        window.location.href = "/api/auth/google/login?next=/assistant";
        return;
      }
      if (["vercel", "render", "cloudflare", "supabase"].indexOf(extId) !== -1) {
        var ext = state.extensions.find(function (x) { return x.id === extId; });
        if (ext && ext.linked) {
          await api("/api/capabilities/plugins/disconnect", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ plugin_id: extId })
          }).catch(function () {});
          await hydrateSession();
          toast("تم فصل المكون ✓");
        } else {
          var projName = window.prompt("أدخل اسم المشروع أو رابط الخدمة لـ " + extId + ":", "");
          if (projName) {
            await api("/api/capabilities/plugins/connect", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ plugin_id: extId, project_name: projName })
            }).catch(function () {});
            await hydrateSession();
            toast("تم ربط " + extId + " بنجاح ✓");
          }
        }
      }
    }, true);
  }

  lockClientRoleEscalation();
  hydrateSession();
})();
