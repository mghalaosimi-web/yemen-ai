/* Yemen AI Developer Operations OS Runtime — hydrates 06-developer-operations.html with real backend telemetry. */
(function () {
  "use strict";
  var B = window.__DEVOPS_BRIDGE;
  if (!B) return;

  var state = B.state;

  async function api(url, opts) {
    var res = await fetch(url, Object.assign({ credentials: "include" }, opts || {}));
    var data = await res.json().catch(function () { return {}; });
    if (!res.ok) throw new Error(data.detail || data.message || ("HTTP " + res.status));
    return data;
  }

  async function hydrateDevOps() {
    var t0 = performance.now();
    var settled = await Promise.allSettled([
      api("/api/health"),
      api("/api/admin/runtime"),
      api("/api/v1/developer/keys"),
      api("/api/github/status"),
      api("/api/drive/status"),
      api("/api/seed/status"),
      api("/api/cyber/execution/worker-status"),
      api("/api/cyber/metrics"),
      api("/api/ingestion/jobs"),
      api("/api/system/events"),
      api("/api/graph/overview")
    ]);
    var probeMs = Math.round(performance.now() - t0) + "ms";

    var health = settled[0].status === "fulfilled" ? settled[0].value : {};
    var rt = settled[1].status === "fulfilled" ? settled[1].value : {};
    var prov = health.capabilities && health.capabilities.providers_configured ? health.capabilities.providers_configured : {};

    // Releases
    if (health.version) {
      state.releases = [{
        ver: "v" + health.version,
        commit: health.build_id || "live",
        env: rt.environment || "production",
        status: "Active",
        time: (health.started_at || "").slice(0, 16).replace("T", " ")
      }];
    }

    // Topology from real service checks
    state.topoNodes = [
      { id: "core", label: "FastAPI Core", x: 300, y: 110, status: health.status === "ok" ? "Responding" : "Degraded", rps: "—", lat: probeMs, err: "—", color: "#3B82F6", deps: ["ai", "db", "cyber"] },
      { id: "ai", label: "AI Gateway", x: 140, y: 210, status: (prov.gemini || prov.openrouter) ? "Configured" : "Not configured", rps: prov.mode || "—", lat: "—", err: "—", color: "#8B5CF6", deps: [] },
      { id: "db", label: prov.turso ? "Turso / SQLite" : "SQLite DB", x: 300, y: 210, status: "Unknown", rps: "—", lat: "—", err: "—", color: "#10B981", deps: [] },
      { id: "cyber", label: "Cyber Engine", x: 460, y: 210, status: settled[6].status === "fulfilled" ? "Responding" : "Unknown", rps: "—", lat: "—", err: "—", color: "#06B6D4", deps: [] }
    ];

    // Integrations
    state.integrations = [
      { name: "GitHub Workspace", path: "/api/github/status", status: settled[3].status === "fulfilled" && settled[3].value.connected ? "Healthy" : "Disconnected", latency: probeMs },
      { name: "Google Drive Sync", path: "/api/drive/status", status: settled[4].status === "fulfilled" && settled[4].value.connected ? "Healthy" : "Disconnected", latency: probeMs },
      { name: "Knowledge Seed", path: "/api/seed/status", status: settled[5].status === "fulfilled" ? "Responding" : "Unknown", latency: probeMs },
      { name: "Cyber Worker", path: "/api/cyber/execution/worker-status", status: settled[6].status === "fulfilled" ? "Responding" : "Unknown", latency: probeMs }
    ];

    // Developer API Keys
    if (settled[2].status === "fulfilled") {
      var rawKeys = settled[2].value;
      var kList = Array.isArray(rawKeys) ? rawKeys : (rawKeys.keys || rawKeys.items || []);
      state.keys = kList.map(function (k) {
        return {
          id: k.id,
          name: k.name || k.label || "key",
          prefix: k.key_prefix || k.prefix || "yai_****",
          scope: Array.isArray(k.scopes) ? k.scopes.join(", ") : (k.scope || "read"),
          lastUsed: (k.last_used_at || k.created_at || "").slice(0, 16) || "—",
          reqs: String(k.requests_count || 0)
        };
      });
    }

    // Ingestion Jobs
    if (settled[8].status === "fulfilled") {
      var jList = settled[8].value.jobs || [];
      state.jobs = jList.map(function (j) {
        return {
          id: j.id,
          type: j.filename || "Ingestion",
          worker: "ingest-worker",
          progress: Number.isFinite(Number(j.progress_percent ?? j.progress)) ? Math.max(0, Math.min(100, Number(j.progress_percent ?? j.progress))) : null,
          status: j.status || "Unknown"
        };
      });
    }

    // System Events -> Live Logs
    if (settled[9].status === "fulfilled") {
      var evs = settled[9].value.events || [];
      state.logs = evs.map(function (e) {
        return {
          ts: (e.created_at || "").slice(11, 19) || "—",
          lvl: String(e.level || "INFO").toUpperCase(),
          svc: "core-api",
          msg: (e.event || "") + (e.details ? (" — " + e.details) : ""),
          meta: e
        };
      });
    }

    // Knowledge Graph
    if (settled[10].status === "fulfilled") {
      var g = settled[10].value || {};
      var nodes = g.nodes || [];
      state.graphNodes = nodes.slice(0, 12).map(function (n, idx) {
        return {
          id: String(n.id || idx),
          label: n.name || n.label || ("Node " + idx),
          domain: n.node_type || "core",
          x: 90 + ((idx % 4) * 120),
          y: 65 + (Math.floor(idx / 4) * 80),
          r: 18,
          color: "#3B82F6",
          vectors: 1
        };
      });
    }

    // Update endpoint samples with real responses
    state.endpoints.forEach(function (ep) {
      if (ep.path === "/api/health" && settled[0].status === "fulfilled") ep.sample = settled[0].value;
      if (ep.path === "/api/admin/runtime" && settled[1].status === "fulfilled") ep.sample = settled[1].value;
      if (ep.path === "/api/v1/developer/keys" && settled[2].status === "fulfilled") ep.sample = settled[2].value;
      if (ep.path === "/api/github/status" && settled[3].status === "fulfilled") ep.sample = settled[3].value;
      if (ep.path === "/api/cyber/execution/worker-status" && settled[6].status === "fulfilled") ep.sample = settled[6].value;
      if (ep.path === "/api/cyber/metrics" && settled[7].status === "fulfilled") ep.sample = settled[7].value;
      if (ep.path === "/api/ingestion/jobs" && settled[8].status === "fulfilled") ep.sample = settled[8].value;
      if (ep.path === "/api/system/events" && settled[9].status === "fulfilled") ep.sample = settled[9].value;
    });

    B.addSreMessage("ai", "تم تحميل القياسات الحقيقية من الخادم: الإصدار <code>" + (health.version || "—") + "</code> · البيئة <code>" + (rt.environment || "—") + "</code>.");
    B.renderTopology();
    B.renderLogs();
    B.renderReleasesAndFlags();
    B.renderIntegrations();
    B.renderEndpoints();
    B.renderWorkersAndJobs();
    B.renderGraph();
    B.renderKeys();
  }

  // Real API Key creation -> POST /api/v1/developer/keys
  var createKeyForm = document.getElementById("createKeyForm");
  if (createKeyForm) {
    createKeyForm.addEventListener("submit", async function (ev) {
      ev.preventDefault();
      ev.stopImmediatePropagation();
      var nameEl = document.getElementById("keyNameInput");
      var scopeEl = document.getElementById("keyScopeSelect");
      var name = (nameEl && nameEl.value || "").trim();
      var rawScope = scopeEl ? scopeEl.value : "read:telemetry";
      if (name.length < 2) {
        B.showToast("اسم المفتاح يجب أن يكون حرفين على الأقل", "warn");
        return;
      }
      var scopeMap = {
        "read:telemetry": ["read"],
        "write:ingestion": ["read", "write", "knowledge"],
        "cyber:exec": ["read", "training"],
        "full:developer": ["read", "write", "chat", "knowledge", "training"]
      };
      var scopes = scopeMap[rawScope] || ["read"];
      try {
        var created = await api("/api/v1/developer/keys", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name: name, scopes: scopes })
        });
        var fullKey = created.api_key || "";
        if (fullKey) {
          var valEl = document.getElementById("newKeyValue");
          var banEl = document.getElementById("newKeyBanner");
          if (valEl) valEl.textContent = fullKey;
          if (banEl) banEl.style.display = "block";
        }
        if (nameEl) nameEl.value = "";
        await hydrateDevOps();
        B.showToast("تم إنشاء مفتاح API فعلي على الخادم ✓", "ok");
      } catch (err) {
        B.showToast("تعذر إنشاء المفتاح: " + err.message, "crit");
      }
    }, true);
  }

  ["syncIntegrationsBtn", "refreshAllBtn"].forEach(function (id) {
    var btn = document.getElementById(id);
    if (!btn) return;
    btn.addEventListener("click", async function (ev) {
      ev.stopImmediatePropagation();
      await hydrateDevOps();
      B.showToast("تم تحديث القياسات والتكاملات من الخادم ✓", "ok");
    }, true);
  });

  // Real API Key deletion -> DELETE /api/v1/developer/keys/{id}
  document.body.addEventListener("click", async function (ev) {
    var delKeyBtn = ev.target.closest("[data-del-key]");
    if (delKeyBtn) {
      ev.stopImmediatePropagation();
      var kid = delKeyBtn.getAttribute("data-del-key");
      if (!kid || !window.confirm("تأكيد إلغاء مفتاح API نهائياً من الخادم؟")) return;
      try {
        await api("/api/v1/developer/keys/" + encodeURIComponent(kid), { method: "DELETE" });
        await hydrateDevOps();
        B.showToast("تم إلغاء المفتاح من الخادم ✓", "warn");
      } catch (err) {
        B.showToast("تعذر الإلغاء: " + err.message, "crit");
      }
      return;
    }

    var retryJobBtn = ev.target.closest("[data-retry-job]");
    if (retryJobBtn) {
      ev.stopImmediatePropagation();
      await hydrateDevOps();
      B.showToast("تم تحديث حالة المهام من الخادم.");
    }
  }, true);

  hydrateDevOps();
})();
