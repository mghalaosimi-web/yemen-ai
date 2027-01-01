/* Yemen AI Cybersecurity Platform Runtime — replaces all mock data with real FastAPI endpoints. */
(function () {
  "use strict";
  var B = window.__CYBER_BRIDGE;
  if (!B) return;

  var state = B.state;
  var toast = B.toast;

  async function api(url, opts) {
    var res = await fetch(url, Object.assign({ credentials: "include" }, opts || {}));
    var data = await res.json().catch(function () { return {}; });
    if (!res.ok) throw new Error(data.detail || data.message || ("HTTP " + res.status));
    return data;
  }

  function mapFindings(rawList, fallbackSummary) {
    if (!Array.isArray(rawList) || !rawList.length) {
      return [{
        sev: "LOW",
        title: fallbackSummary || "اكتمل الفحص بدون ملاحظات حرجة",
        impact: "لم يتم رصد ثغرات عالية الخطورة في المدخلات الحالية.",
        remediation: "استمر في المراقبة الدورية.",
        status: "Clean"
      }];
    }
    return rawList.map(function (f) {
      if (typeof f === "string") {
        return { sev: "MEDIUM", title: f, impact: f, remediation: "راجع النتيجة في السجل الخام.", status: "Open" };
      }
      var sev = String(f.severity || f.sev || "MEDIUM").toUpperCase();
      return {
        sev: sev === "INFO" ? "LOW" : sev,
        title: f.title || f.rule || f.message || "ملاحظة أمنية",
        impact: f.evidence || f.impact || f.detail || "",
        remediation: f.remediation || f.recommendation || "اتبع توصية التحصين القياسية.",
        status: f.status || "Open"
      };
    });
  }

  async function hydrateCyberPlatform() {
    // 1. Authoritative server-side role & cyber access check (never trust client role)
    var isOwner = false;
    var hasAccess = false;
    try {
      var acc = await api("/api/cyber/access-status");
      isOwner = Boolean(acc.is_owner);
      hasAccess = Boolean(acc.has_access || acc.is_owner);
    } catch (_) {
      isOwner = false;
      hasAccess = false;
    }

    // Safe UI-only preview: honored ONLY when server confirmed isOwner === true
    var previewMode = null;
    try {
      var params = new URLSearchParams(window.location.search);
      var qMode = params.get("view_as");
      var savedMode = sessionStorage.getItem("yai_view_as_user");
      if (isOwner && (qMode === "user_free" || qMode === "user_sub" || savedMode === "user_free" || savedMode === "user_sub")) {
        previewMode = (qMode === "user_free" || qMode === "user_sub") ? qMode : savedMode;
        sessionStorage.setItem("yai_view_as_user", previewMode);
        isOwner = false;
        hasAccess = previewMode === "user_sub";
      } else if (!isOwner && savedMode) {
        sessionStorage.removeItem("yai_view_as_user");
      }
    } catch (_) {}

    if (isOwner) state.role = "admin";
    else if (hasAccess) state.role = "subscriber";
    else state.role = "free";

    if (previewMode) {
      var existing = document.getElementById("yaiViewAsBanner");
      if (existing) existing.remove();
      var bar = document.createElement("div");
      bar.id = "yaiViewAsBanner";
      bar.dir = "rtl";
      bar.style.cssText = "position:fixed;top:0;left:0;right:0;z-index:99999;background:#f59e0b;color:#0f172a;padding:6px 12px;font-size:12px;font-weight:700;display:flex;align-items:center;justify-content:center;gap:8px;flex-wrap:wrap;box-shadow:0 2px 10px rgba(0,0,0,.35);";
      var label = previewMode === "user_sub" ? "مشترك مفعل" : "مستخدم عادي (غير مشترك)";
      bar.innerHTML =
        "<span>👁️ وضع المعاينة (أدمن): تشاهد بوابة الأمن السيبراني كـ <u>" + label + "</u></span>" +
        "<button type='button' data-va='user_free' style='background:#0f172a;color:#fff;border:0;border-radius:6px;padding:3px 8px;cursor:pointer;font-size:11px;font-weight:700;" + (previewMode === "user_free" ? "outline:2px solid #fff;" : "") + "'>غير مشترك</button>" +
        "<button type='button' data-va='user_sub' style='background:#0f172a;color:#fff;border:0;border-radius:6px;padding:3px 8px;cursor:pointer;font-size:11px;font-weight:700;" + (previewMode === "user_sub" ? "outline:2px solid #fff;" : "") + "'>مشترك</button>" +
        "<a href='/assistant?view_as=" + previewMode + "' style='background:#1e3a8a;color:#fff;text-decoration:none;border-radius:6px;padding:3px 8px;font-size:11px;font-weight:700;'>الرئيسية</a>" +
        "<button type='button' id='yaiExitViewAs' style='background:#dc2626;color:#fff;border:0;border-radius:6px;padding:3px 10px;cursor:pointer;font-size:11px;font-weight:700;'>✕ العودة للإدارة</button>";
      document.body.appendChild(bar);
      document.body.style.paddingTop = (bar.offsetHeight || 36) + "px";
      bar.querySelectorAll("[data-va]").forEach(function (b) {
        b.addEventListener("click", function () {
          var next = b.getAttribute("data-va");
          try { sessionStorage.setItem("yai_view_as_user", next); } catch (_) {}
          window.location.href = "/cybersecurity?view_as=" + next;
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

    // Lock the UI role switcher permanently so users cannot spoof roles client-side
    var roleSwitcher = document.getElementById("roleSwitcher");
    if (roleSwitcher) {
      roleSwitcher.value = state.role;
      roleSwitcher.disabled = true;
      roleSwitcher.title = "الصلاحية تُحدَّد من الخادم فقط ولا يمكن تغييرها من المتصفح";
      roleSwitcher.style.opacity = "0.7";
      roleSwitcher.style.cursor = "not-allowed";
    }

    B.renderRoleGate();

    if (!hasAccess) {
      state.incidents = [];
      state.agents = [];
      state.missions = [];
      state.scenarios = [];
      state.academyPaths = [];
      state.vaultItems = [];
      state.subscriptions = [];
      B.switchView("plan");
      B.renderSocAndIncidents();
      B.renderMissions();
      B.renderExecution();
      B.renderAcademy();
      B.renderVault();
      B.renderAdmin();
      return;
    }

    // 2. Fetch authorized endpoints only; /api/cyber/subscriptions is owner-only
    var requests = [
      api("/api/cyber/overview"),
      api("/api/cyber/incidents"),
      api("/api/cyber/agents"),
      api("/api/cyber/missions"),
      api("/api/cyber/metrics"),
      api("/api/cyber/execution/scenarios"),
      api("/api/cyber/academy/paths"),
      api("/api/cyber/academy/progress")
    ];
    if (isOwner) requests.push(api("/api/cyber/subscriptions"));
    var res = await Promise.allSettled(requests);

    if (res[0].status === "fulfilled") {
      var ov = res[0].value;
      var st = ov.stats || {};
      state.securityScore = Number(st.overall_progress || 0) * 10 || (st.labs_solved || 0) * 50;
      var notes = (ov.notes || []).map(function (n) {
        return { id: "n-" + n.id, type: n.tag || "Note", title: n.title, body: n.content || "" };
      });
      var know = (ov.knowledge || []).map(function (k) {
        return { id: "k-" + k.id, type: k.source_type || "Reference", title: k.title, body: (k.content || "").slice(0, 260) };
      });
      state.vaultItems = notes.concat(know);
    }

    if (res[1].status === "fulfilled") {
      state.incidents = (res[1].value.incidents || []).map(function (inc) {
        return {
          id: inc.id || ("INC-" + inc.row_id),
          title: inc.title || "حادثة أمنية",
          severity: String(inc.severity || "MEDIUM").toUpperCase(),
          priority: inc.priority || "P2",
          source: inc.source || "SOC",
          assignee: inc.assignee || "SOC Team",
          status: inc.status || "Open",
          updated: (inc.updated_at || inc.created_at || "").slice(0, 16),
          evidence: Array.isArray(inc.evidence) ? inc.evidence : (inc.evidence ? [String(inc.evidence)] : []),
          timeline: Array.isArray(inc.timeline) ? inc.timeline : [],
          recommendations: Array.isArray(inc.recommendations) ? inc.recommendations : []
        };
      });
    }

    if (res[2].status === "fulfilled") {
      state.agents = (res[2].value.agents || []).map(function (a, i) {
        var colors = ["", "c-teal", "c-gold", "c-purple", "c-ok", "c-critical"];
        return {
          name: a.label || a.name || a.id,
          role: a.role || a.specialty || "Cyber Agent",
          status: a.status || "LIVE",
          today: Number(a.tasks_count || 0),
          color: colors[i % colors.length]
        };
      });
    }

    if (res[3].status === "fulfilled") {
      state.missions = (res[3].value.missions || []).map(function (m) {
        return {
          id: m.id,
          title: m.title || m.objective || "مهمة أمنية",
          agent: m.agent || "Autonomous Core",
          status: m.status || "Running",
          completedSteps: Number(m.completed_steps || 0),
          totalSteps: Number(m.total_steps || 1)
        };
      });
    }

    if (res[4].status === "fulfilled") {
      var met = res[4].value.metrics || res[4].value || {};
      if (met.total_executions != null) state.scansCompleted = Number(met.total_executions);
      var scEl = document.getElementById("homeScansCount");
      if (scEl) scEl.textContent = String(state.scansCompleted);
    }

    if (res[5].status === "fulfilled") {
      state.scenarios = (res[5].value.scenarios || []).map(function (s) {
        return {
          id: s.id,
          name: s.title || s.name || s.id,
          desc: s.description || "",
          duration: s.estimated_time || "~2s",
          status: "Ready"
        };
      });
    }

    if (res[6].status === "fulfilled") {
      var progData = res[7].status === "fulfilled" ? res[7].value : {};
      var doneMods = new Set(progData.completed_modules || []);
      state.academyPaths = (res[6].value.paths || []).map(function (p) {
        var mods = p.modules || [];
        var done = mods.filter(function (m) { return doneMods.has(p.id + ":" + m.id); }).length;
        var pct = mods.length ? Math.round((done / mods.length) * 100) : 0;
        return {
          id: p.id,
          title: p.title,
          progress: pct,
          labs: mods.length,
          ctf: p.level || "عملي"
        };
      });
    }

    if (isOwner && res[8] && res[8].status === "fulfilled") {
      state.subscriptions = (res[8].value.subscriptions || []).map(function (s) {
        return {
          username: s.username,
          role: s.role || "Subscriber",
          plan: s.plan || "pro",
          status: s.status || "active"
        };
      });
    } else {
      state.subscriptions = [];
    }

    B.renderRoleGate();
    B.renderSocAndIncidents();
    B.renderMissions();
    B.renderExecution();
    B.renderAcademy();
    B.renderVault();
    B.renderAdmin();
  }

  /* ── Real Workbench Tool Execution (Replaces Mock Findings) ───────── */
  window.__CYBER_EXEC_OVERRIDE = async function (toolId) {
    var tool = state.tools.find(function (t) { return t.id === toolId; }) || state.tools[0];
    var field = tool.fields && tool.fields[0];
    var inputEl = field ? document.getElementById("field-" + field.id) : null;
    var val = (inputEl ? inputEl.value : (field ? field.value : "")).trim();
    if (!val) {
      toast("يرجى إدخال قيمة الفحص أولاً");
      return null;
    }

    var outEl = document.getElementById("wbResultsCard");
    if (outEl) {
      outEl.innerHTML = "<div style='padding:18px;text-align:center;'>⏳ جاري تشغيل الفحص الحقيقي عبر <code>" + B.esc(tool.endpoint) + "</code>...</div>";
    }

    var t0 = performance.now();
    try {
      var data;
      if (tool.id === "headers") {
        data = await api("/api/capabilities/tools/run", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ tool_id: "web_security_scan", target: val, authorized: true })
        });
      } else if (tool.id === "intel") {
        data = await api("/api/cyber/threat-intel/lookup?indicator=" + encodeURIComponent(val));
      } else if (tool.id === "incident-tool") {
        data = await api("/api/cyber/incidents", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ title: val, severity: "HIGH", source: "SOC Incident Manager" })
        });
        await hydrateCyberPlatform();
      } else {
        var payload = {};
        payload[field ? field.id : "input"] = val;
        if (tool.id === "sast") payload.code = val;
        if (tool.id === "logs") payload.logs = val;
        if (tool.id === "jwt") payload.token = val;
        if (tool.id === "password") payload.password = val;
        if (tool.id === "dependencies") payload.manifest = val;
        if (tool.id === "forensics") payload.artifact = val;
        if (tool.id === "iac") payload.content = val;
        data = await api("/api/cyber/tools/" + encodeURIComponent(tool.id), {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        });
      }

      var dur = ((performance.now() - t0) / 1000).toFixed(2) + "s";
      state.scansCompleted += 1;
      var scEl = document.getElementById("homeScansCount");
      if (scEl) scEl.textContent = String(state.scansCompleted);

      var rawFindings = data.findings || data.issues || data.alerts || data.matches || [];
      var findings = mapFindings(rawFindings, data.summary || data.message || ("تم تنفيذ " + tool.name));
      var wbCount = document.getElementById("wbTotalFindings");
      if (wbCount) wbCount.textContent = String(findings.length);

      var result = {
        jobId: data.job_id || ("JOB-" + Date.now().toString().slice(-5)),
        toolId: tool.id,
        toolName: tool.name,
        endpoint: tool.endpoint,
        duration: dur,
        timestamp: new Date().toISOString(),
        findings: findings
      };
      state.lastScanResult = result;
      if (state.activeToolId === tool.id) B.renderWorkbenchResults(result);
      toast("اكتمل الفحص الحقيقي بنجاح ✓");
      return result;
    } catch (err) {
      if (outEl) {
        outEl.innerHTML = "<div style='padding:16px;color:#ef4444;'>❌ تعذر تنفيذ الفحص: " + B.esc(err.message) + "</div>";
      }
      toast("فشل الفحص: " + err.message);
      return null;
    }
  };

  /* ── Real Cyber AI Mentor Chat ────────────────────────────────────── */
  window.__CYBER_MENTOR_OVERRIDE = async function () {
    var input = document.getElementById("mentorInput");
    var text = input ? input.value.trim() : "";
    if (!text) return;
    input.value = "";

    var active = state.mentorSessions.find(function (s) { return s.id === state.activeMentorSessionId; }) || state.mentorSessions[0];
    if (!active.messages.length) active.title = text.slice(0, 32);
    active.messages.push({ role: "user", text: text });
    B.renderMentor();

    try {
      var res = await api("/api/cyber/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: text,
          mode: state.mentorMode || "SOC",
          session_id: active.id
        })
      });
      active.messages.push({
        role: "ai",
        text: res.reply || res.answer || "تمت المعالجة.",
        toolCard: res.agent ? ("Agent: " + (res.agent.label || res.agent.id)) : "POST /api/cyber/chat -> 200 OK",
        refs: Array.isArray(res.sources) ? res.sources.map(function (s) { return s.title || s.source || String(s); }) : []
      });
    } catch (err) {
      active.messages.push({ role: "ai", text: "⚠️ " + err.message });
    }
    B.renderMentor();
  };

  /* ── Real Button Action Wiring (Incidents, Subscriptions, Vault, Export) ─ */
  document.body.addEventListener("click", async function (ev) {
    var escBtn = ev.target.closest("#escalateToSocBtn");
    if (escBtn) {
      ev.stopImmediatePropagation();
      var res = state.lastScanResult;
      if (!res) {
        toast("يرجى تشغيل فحص حقيقي أولاً قبل تحويله إلى حادث SOC.");
        return;
      }
      try {
        await api("/api/cyber/incidents", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            title: "نتيجة فحص: " + (res.toolName || res.toolId),
            severity: (res.findings && res.findings[0] ? res.findings[0].sev : "MEDIUM"),
            source: res.toolName || "Workbench"
          })
        });
        await hydrateCyberPlatform();
        B.switchView("incidents");
        toast("تم إنشاء حادثة SOC في قاعدة البيانات بنجاح ✓");
      } catch (err) {
        toast("تعذر إنشاء الحادثة: " + err.message);
      }
      return;
    }

    var revSub = ev.target.closest("[data-revoke-sub]");
    if (revSub) {
      ev.stopImmediatePropagation();
      var uname = revSub.getAttribute("data-revoke-sub");
      if (!uname) return;
      try {
        await api("/api/cyber/subscriptions/" + encodeURIComponent(uname), { method: "DELETE" });
        await hydrateCyberPlatform();
        toast("تم إلغاء اشتراك " + uname + " من الخادم ✓");
      } catch (err) {
        toast("تعذر إلغاء الاشتراك: " + err.message);
      }
      return;
    }

    var delVault = ev.target.closest("[data-del-vault]");
    if (delVault) {
      ev.stopImmediatePropagation();
      var vid = String(delVault.getAttribute("data-del-vault") || "");
      try {
        if (vid.indexOf("n-") === 0) {
          await api("/api/cyber/notes/" + encodeURIComponent(vid.slice(2)), { method: "DELETE" });
        } else if (vid.indexOf("k-") === 0) {
          await api("/api/cyber/knowledge/" + encodeURIComponent(vid.slice(2)), { method: "DELETE" });
        }
        await hydrateCyberPlatform();
        toast("تم الحذف من قاعدة البيانات ✓");
      } catch (err) {
        toast("تعذر الحذف: " + err.message);
      }
      return;
    }

    var impBtn = ev.target.closest("#improveScoreBtn");
    if (impBtn) {
      ev.stopImmediatePropagation();
      await hydrateCyberPlatform();
      toast("تم تحديث مؤشر الحماية من البيانات الفعلية للخادم.");
    }
  }, true);

  hydrateCyberPlatform();
})();
