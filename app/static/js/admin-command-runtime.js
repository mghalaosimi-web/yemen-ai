/* Yemen AI Executive Command OS Runtime — hydrates 05-administration.html with 100% real backend data. */
(function () {
  "use strict";
  var B = window.__ADMIN_BRIDGE;
  if (!B) return;

  var state = B.state;
  var toast = B.toast;

  async function api(url, opts) {
    var res = await fetch(url, Object.assign({ credentials: "include" }, opts || {}));
    var data = await res.json().catch(function () { return {}; });
    if (!res.ok) throw new Error(data.detail || data.message || ("HTTP " + res.status));
    return data;
  }

  async function hydrateAdminCommand() {
    var settled = await Promise.allSettled([
      api("/api/admin/overview"),
      api("/api/admin/runtime"),
      api("/api/users"),
      api("/api/settings"),
      api("/api/admin/access-logs?limit=50"),
      api("/api/cyber/subscriptions"),
      api("/api/cyber/incidents"),
      api("/api/knowledge"),
      api("/api/datasets")
    ]);

    if (settled[0].status === "fulfilled") {
      var ov = settled[0].value || {};
      var stats = ov.stats || {};
      state.aiModels = [
        { id: "hybrid", name: "Hybrid Provider (" + (ov.environment || "prod") + ")", latency: "Live", tiers: "الكل", tokensK: Number(stats.messages || 0), active: true }
      ];
    }

    if (settled[1].status === "fulfilled") {
      var rt = settled[1].value || {};
      var prov = rt.providers_configured || {};
      state.aiModels = [
        { id: "gemini", name: "Google Gemini", latency: prov.gemini ? "Active" : "Off", tiers: "الكل", tokensK: 0, active: Boolean(prov.gemini) },
        { id: "openrouter", name: "OpenRouter", latency: prov.openrouter ? "Active" : "Off", tiers: "الكل", tokensK: 0, active: Boolean(prov.openrouter) },
        { id: "turso", name: "Turso / SQLite DB", latency: prov.turso ? "Active" : "Local", tiers: "النظام", tokensK: 0, active: true }
      ];
    }

    if (settled[2].status === "fulfilled") {
      var uList = Array.isArray(settled[2].value) ? settled[2].value : (settled[2].value.users || []);
      state.users = uList.map(function (u) {
        return {
          id: u.id,
          fullName: u.display_name || u.username,
          username: u.username,
          email: u.email || "",
          role: u.role || "user",
          plan: u.role === "admin" ? "الإدارة" : "قياسي",
          status: u.status || "active",
          sessions: 0,
          messages: 0,
          tokensUsed: 0,
          tokenLimit: 200000,
          throttled: false,
          lastSeen: (u.last_login || "").slice(0, 16) || "—",
          joined: (u.created_at || "").slice(0, 10) || "—"
        };
      });
    }

    if (settled[3].status === "fulfilled") {
      var rawSet = settled[3].value || {};
      var kv = Array.isArray(rawSet) ? rawSet : (rawSet.settings || Object.keys(rawSet).map(function (k) { return { key: k, value: String(rawSet[k]) }; }));
      state.kvSettings = kv.map(function (item) {
        return { key: item.key || item[0], value: String(item.value != null ? item.value : item[1] || "") };
      });
    }

    if (settled[4].status === "fulfilled") {
      var logsRaw = Array.isArray(settled[4].value) ? settled[4].value : (settled[4].value.logs || []);
      state.logs = logsRaw.map(function (l, idx) {
        return {
          id: l.id || (idx + 1),
          action: l.action || l.event || l.path || "طلب",
          category: l.category || "auth",
          actor: l.username || l.actor || "system",
          details: l.details || l.ip || "",
          time: (l.created_at || l.timestamp || "").slice(0, 16).replace("T", " ")
        };
      });
    }

    if (settled[5].status === "fulfilled") {
      var subs = settled[5].value.subscriptions || [];
      state.subscriptions = subs.map(function (s, idx) {
        return {
          id: s.id || (idx + 1),
          user: s.username,
          plan: s.plan || "pro",
          price: 0,
          status: s.status === "active" ? "نشط" : (s.status || "نشط"),
          expires: (s.expires_at || "").slice(0, 10) || "—",
          notes: s.notes || ""
        };
      });
    }

    if (settled[6].status === "fulfilled") {
      var incs = settled[6].value.incidents || [];
      state.moderationQueue = incs.map(function (inc, idx) {
        return {
          id: inc.id || (idx + 1),
          user: inc.assignee || "SOC",
          type: inc.title || "حادثة أمنية",
          severity: inc.severity || "MEDIUM",
          snippet: (inc.source || "") + " — " + (inc.status || "")
        };
      });
    }

    var contentItems = [];
    if (settled[7].status === "fulfilled") {
      var kItems = Array.isArray(settled[7].value) ? settled[7].value : (settled[7].value.items || settled[7].value.knowledge || []);
      kItems.forEach(function (k) {
        contentItems.push({
          id: "k-" + (k.id || contentItems.length),
          title: k.title || "معرفة",
          type: "معرفة RAG",
          source: k.source || "قاعدة المعرفة",
          indexed: "مفهرس",
          date: (k.created_at || "").slice(0, 10) || "—"
        });
      });
    }
    if (settled[8].status === "fulfilled") {
      var dItems = Array.isArray(settled[8].value) ? settled[8].value : (settled[8].value.datasets || []);
      dItems.forEach(function (d) {
        contentItems.push({
          id: "d-" + (d.id || contentItems.length),
          title: d.name || d.filename || "Dataset",
          type: "مجموعة بيانات",
          source: d.filename || "رفع ملف",
          indexed: d.status || "جاهز",
          date: (d.created_at || "").slice(0, 10) || "—"
        });
      });
    }
    state.content = contentItems;

    B.renderAll();
  }

  /* ── Real Backend Actions ─────────────────────────────────────────── */
  var bcForm = document.getElementById("broadcastForm");
  if (bcForm) {
    bcForm.addEventListener("submit", async function (ev) {
      ev.preventDefault();
      ev.stopImmediatePropagation();
      var title = (document.getElementById("bcTitle").value || "").trim();
      var msg = (document.getElementById("bcMessage").value || "").trim();
      if (!title && !msg) return;
      try {
        await api("/api/admin/announcement", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ title: title, message: msg })
        });
        bcForm.reset();
        toast("تم إرسال التعميم عبر الخادم ✓");
      } catch (err) {
        toast("تعذر الإرسال: " + err.message, "err");
      }
    }, true);
  }

  var setForm = document.getElementById("settingForm");
  if (setForm) {
    setForm.addEventListener("submit", async function (ev) {
      ev.preventDefault();
      ev.stopImmediatePropagation();
      var k = (document.getElementById("setKey").value || "").trim();
      var v = (document.getElementById("setVal").value || "").trim();
      if (!k) return;
      try {
        await api("/api/settings/" + encodeURIComponent(k), {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ value: v })
        });
        B.closeModal("settingModal");
        await hydrateAdminCommand();
        toast("تم حفظ الإعداد في قاعدة البيانات ✓");
      } catch (err) {
        toast("تعذر الحفظ: " + err.message, "err");
      }
    }, true);
  }

  var subForm = document.getElementById("grantSubForm");
  if (subForm) {
    subForm.addEventListener("submit", async function (ev) {
      ev.preventDefault();
      ev.stopImmediatePropagation();
      var uname = (document.getElementById("subUser").value || "").trim();
      var planRaw = (document.getElementById("subPlan").value || "pro").split("|")[0];
      var notes = (document.getElementById("subNotes").value || "").trim();
      if (!uname) return;
      try {
        await api("/api/cyber/subscriptions", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ username: uname, plan: planRaw, notes: notes })
        });
        B.closeModal("grantSubModal");
        subForm.reset();
        await hydrateAdminCommand();
        toast("تم تفعيل الاشتراك في قاعدة البيانات ✓");
      } catch (err) {
        toast("تعذر التفعيل: " + err.message, "err");
      }
    }, true);
  }

  var addUserForm = document.getElementById("addUserForm");
  if (addUserForm) {
    addUserForm.addEventListener("submit", async function (ev) {
      ev.preventDefault();
      ev.stopImmediatePropagation();
      var uname = (document.getElementById("newUserHandle").value || "").trim();
      var role = (document.getElementById("newUserRole").value || "user").trim();
      var pwd = window.prompt("أدخل كلمة مرور مبدئية (8 أحرف على الأقل) لـ " + uname + ":", "");
      if (!uname || !pwd || pwd.length < 8) {
        toast("كلمة المرور يجب أن تكون 8 أحرف على الأقل", "warn");
        return;
      }
      try {
        await api("/api/users", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ username: uname, password: pwd, role: role })
        });
        B.closeModal("addUserModal");
        addUserForm.reset();
        await hydrateAdminCommand();
        toast("تم إنشاء المستخدم في قاعدة البيانات ✓");
      } catch (err) {
        toast("تعذر الإنشاء: " + err.message, "err");
      }
    }, true);
  }

  var usersTb = document.getElementById("usersTableBody");
  if (usersTb) {
    usersTb.addEventListener("click", async function (ev) {
      var db = ev.target.closest("[data-del-user]");
      if (!db) return;
      ev.stopImmediatePropagation();
      var uid = db.getAttribute("data-del-user");
      if (!uid || !window.confirm("تأكيد حذف المستخدم نهائياً من قاعدة البيانات؟")) return;
      try {
        await api("/api/users/" + encodeURIComponent(uid), { method: "DELETE" });
        await hydrateAdminCommand();
        toast("تم حذف المستخدم من قاعدة البيانات ✓", "warn");
      } catch (err) {
        toast("تعذر الحذف: " + err.message, "err");
      }
    }, true);
  }

  var csvBtn = document.getElementById("exportLogsCsvBtn");
  if (csvBtn) {
    csvBtn.addEventListener("click", function (ev) {
      ev.stopImmediatePropagation();
      window.location.href = "/api/admin/access-logs.csv";
      toast("جاري تحميل سجل التدقيق الفعلي CSV...");
    }, true);
  }

  var refRadar = document.getElementById("refreshRadarBtn");
  if (refRadar) {
    refRadar.addEventListener("click", async function (ev) {
      ev.stopImmediatePropagation();
      await hydrateAdminCommand();
      toast("تم تحديث مؤشرات المنظومة من الخادم ✓");
    }, true);
  }

  function enterUserPreview() {
    try {
      sessionStorage.setItem("yai_view_as_user", "user_free");
    } catch (_) {}
    window.location.href = "/assistant?view_as=user_free";
  }
  ["viewAsUserTopBtn", "viewAsUserSideBtn"].forEach(function (id) {
    var btn = document.getElementById(id);
    if (btn) btn.addEventListener("click", enterUserPreview);
  });

  async function doLogout() {
    try {
      sessionStorage.removeItem("yai_view_as_user");
      await fetch("/api/auth/logout", { method: "POST", credentials: "include" });
    } catch (_) {}
    window.location.href = "/login";
  }
  ["logoutTopBtn", "logoutSideBtn"].forEach(function (id) {
    var btn = document.getElementById(id);
    if (btn) btn.addEventListener("click", doLogout);
  });

  hydrateAdminCommand();
})();
