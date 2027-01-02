(function () {
  const root = document.getElementById('yaiProvidersAgentPanel');
  if (!root) return;

  function authHeaders() {
    const token = localStorage.getItem('yai_token') || localStorage.getItem('token') || '';
    const h = { 'Content-Type': 'application/json' };
    if (token) h['Authorization'] = 'Bearer ' + token;
    return h;
  }

  async function api(url, opts = {}) {
    const res = await fetch(url, {
      credentials: 'include',
      headers: authHeaders(),
      ...opts,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(err.detail || ('HTTP ' + res.status));
    }
    return res.json();
  }

  function esc(v) {
    return String(v ?? '').replace(/[&<>"']/g, (m) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));
  }

  async function loadKeys() {
    const box = document.getElementById('yaiProviderKeysList');
    try {
      const data = await api('/api/providers/keys');
      const keys = data.keys || [];
      if (!keys.length) {
        box.innerHTML = '<div style="color:#cbd5e1;font-size:13px;">لا توجد مفاتيح مسجلة بعد.</div>';
        return;
      }
      box.innerHTML = keys.map((k) => `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;padding:8px 10px;border:1px solid #334155;border-radius:8px;margin-bottom:6px;">
          <div>
            <strong>${esc(k.provider)}</strong> (${esc(k.owner_scope)}) · <code>${esc(k.masked_key)}</code>
            <span style="margin-inline-start:8px;font-size:12px;">[${esc(k.last_test_status)}]</span>
          </div>
          <div style="display:flex;gap:6px;">
            <button type="button" class="btn btn-secondary" data-test-key="${esc(k.id)}">اختبار الاتصال</button>
            <button type="button" class="btn btn-danger" data-del-key="${esc(k.id)}">حذف</button>
          </div>
        </div>
      `).join('');
    } catch (e) {
      box.innerHTML = `<div style="color:#fca5a5;font-size:13px;">تعذر تحميل المفاتيح: ${esc(e.message)}</div>`;
    }
  }

  async function loadCapabilities() {
    const box = document.getElementById('yaiCapabilitiesList');
    try {
      const data = await api('/api/providers/capabilities');
      const caps = data.capabilities || [];
      box.innerHTML = caps.map((c) => `
        <div style="padding:6px 10px;border:1px solid #334155;border-radius:8px;margin-bottom:6px;font-size:13px;">
          <strong>${esc(c.provider)} / ${esc(c.model)}</strong> ·
          ${c.enabled ? '<span style="color:#86efac;">مفعّل (Circuit: جاهز)</span>' : '<span style="color:#fca5a5;">معطّل</span>'} ·
          Tools:${c.supports_tools ? '✓' : '✗'} · Vision:${c.supports_vision ? '✓' : '✗'} · Audio:${c.supports_audio ? '✓' : '✗'} ·
          Context:${esc(c.max_context)}
        </div>
      `).join('');
    } catch (e) {
      box.innerHTML = `<div style="color:#fca5a5;font-size:13px;">تعذر تحميل القدرات: ${esc(e.message)}</div>`;
    }
  }

  async function loadCheckpoints() {
    const box = document.getElementById('yaiCheckpointsList');
    try {
      const data = await api('/api/agent/checkpoints');
      const items = data.checkpoints || [];
      if (!items.length) {
        box.innerHTML = '<div style="color:#cbd5e1;font-size:13px;">لا توجد نقاط حفظ حالياً.</div>';
        return;
      }
      box.innerHTML = items.map((cp) => `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;padding:8px 10px;border:1px solid #334155;border-radius:8px;margin-bottom:6px;">
          <div>
            <strong>${esc(cp.task_id)}</strong> · خطوة ${esc(cp.step_index)} · <span>${esc(cp.status)}</span>
          </div>
          <button type="button" class="btn btn-primary" style="background:#1D4ED8;border-color:#1D4ED8;color:#FFFFFF;" data-resume-task="${esc(cp.task_id)}" data-resume-project="${esc(cp.project_id)}">استئناف من آخر نقطة حفظ</button>
        </div>
      `).join('');
    } catch (e) {
      box.innerHTML = `<div style="color:#fca5a5;font-size:13px;">تعذر تحميل نقاط الحفظ: ${esc(e.message)}</div>`;
    }
  }

  async function loadApprovals() {
    const box = document.getElementById('yaiApprovalsList');
    try {
      const data = await api('/api/agent/approvals');
      const items = data.approvals || [];
      if (!items.length) {
        box.innerHTML = '<div style="color:#cbd5e1;font-size:13px;">لا توجد طلبات موافقة حالياً.</div>';
        return;
      }
      box.innerHTML = items.map((a) => `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;padding:8px 10px;border:1px solid #334155;border-radius:8px;margin-bottom:6px;">
          <div>
            <strong>${esc(a.action_type)}</strong> → <code>${esc(a.target)}</code> · <span>${esc(a.status)}</span>
          </div>
          ${a.status === 'pending' ? `
            <div style="display:flex;gap:6px;">
              <button type="button" class="btn btn-primary" style="background:#1D4ED8;border-color:#1D4ED8;color:#FFFFFF;" data-approve-id="${esc(a.approval_id)}">موافقة</button>
              <button type="button" class="btn btn-danger" data-reject-id="${esc(a.approval_id)}">رفض</button>
            </div>
          ` : ''}
        </div>
      `).join('');
    } catch (e) {
      box.innerHTML = `<div style="color:#fca5a5;font-size:13px;">تعذر تحميل طلبات الموافقة: ${esc(e.message)}</div>`;
    }
  }

  async function loadCapabilityRegistry() {
    const box = document.getElementById('yaiCapabilityRegistryList');
    if (!box) return;
    try {
      const data = await api('/api/capabilities/registry');
      const items = data.capabilities || [];
      box.innerHTML = items.map((c) => `
        <div style="padding:6px 10px;border:1px solid #334155;border-radius:8px;margin-bottom:6px;font-size:13px;">
          <strong>${esc(c.name_ar)}</strong> ·
          ${c.available
            ? '<span style="color:#86efac;">متاح ومربوط</span>'
            : `<span style="color:#fca5a5;">غير متاح حالياً</span><div style="color:#cbd5e1;font-size:12px;margin-top:2px;">${esc(c.reason || '')}</div>`
          }
        </div>
      `).join('');
    } catch (e) {
      box.innerHTML = `<div style="color:#fca5a5;font-size:13px;">تعذر تحميل سجل القدرات: ${esc(e.message)}</div>`;
    }
  }

  root.addEventListener('click', async (ev) => {
    const t = ev.target;
    if (!(t instanceof HTMLElement)) return;
    if (t.id === 'yaiSaveProviderKeyBtn') {
      const provider = document.getElementById('yaiProviderSelect').value;
      const apiKey = document.getElementById('yaiProviderApiKeyInput').value.trim();
      const scope = document.getElementById('yaiProviderScopeSelect').value;
      if (!apiKey) return;
      await api('/api/providers/keys', {
        method: 'POST',
        body: JSON.stringify({ provider, api_key: apiKey, owner_scope: scope }),
      });
      document.getElementById('yaiProviderApiKeyInput').value = '';
      await loadKeys();
    } else if (t.id === 'yaiTestRoutingBtn') {
      const reqTools = document.getElementById('yaiRouteTools').checked;
      const reqVision = document.getElementById('yaiRouteVision').checked;
      const reqAudio = document.getElementById('yaiRouteAudio').checked;
      const primary = (document.getElementById('yaiPrimaryProvider')?.value || '').trim();
      const fallback = (document.getElementById('yaiFallbackProvider')?.value || '').trim();
      const out = document.getElementById('yaiRoutingResult');
      try {
        const res = await api('/api/providers/routing', {
          method: 'POST',
          body: JSON.stringify({
            requires_tools: reqTools,
            requires_vision: reqVision,
            requires_audio: reqAudio,
            preferred_provider: primary || fallback || null,
          }),
        });
        out.textContent = `المزود المختار: ${res.selected.provider} (${res.selected.model})`;
      } catch (e) {
        out.textContent = `فشل التوجيه: ${e.message}`;
      }
    } else if (t.dataset.testKey) {
      await api(`/api/providers/keys/${t.dataset.testKey}/test`, { method: 'POST' });
      await loadKeys();
    } else if (t.dataset.delKey) {
      await api(`/api/providers/keys/${t.dataset.delKey}`, { method: 'DELETE' });
      await loadKeys();
    } else if (t.dataset.resumeTask) {
      const proj = t.dataset.resumeProject || '';
      const res = await api(`/api/agent/checkpoints/${encodeURIComponent(t.dataset.resumeTask)}/resume?project_id=${encodeURIComponent(proj)}`, { method: 'POST' });
      document.getElementById('yaiRoutingResult').textContent = `تم استئناف ${t.dataset.resumeTask} من الخطوة ${res.resumed.next_step_index}`;
    } else if (t.dataset.approveId) {
      await api(`/api/agent/approvals/${t.dataset.approveId}/decide`, { method: 'POST', body: JSON.stringify({ approved: true }) });
      await loadApprovals();
    } else if (t.dataset.rejectId) {
      await api(`/api/agent/approvals/${t.dataset.rejectId}/decide`, { method: 'POST', body: JSON.stringify({ approved: false }) });
      await loadApprovals();
    } else if (t.dataset.runSop) {
      const res = await api(`/api/agent/sops/${encodeURIComponent(t.dataset.runSop)}/run`, {
        method: 'POST',
        body: JSON.stringify({}),
      });
      const r = res.sop_run || {};
      document.getElementById('yaiRoutingResult').textContent = `SOP (${r.sop_id || t.dataset.runSop}): ${r.status || 'done'}`;
      await loadCheckpoints();
      await loadApprovals();
    }
  });

  async function loadSops() {
    const box = document.getElementById('yaiSopsList');
    if (!box) return;
    try {
      const data = await api('/api/agent/sops');
      const items = data.sops || [];
      box.innerHTML = items.map((s) => `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;padding:6px 10px;border:1px solid #334155;border-radius:8px;margin-bottom:6px;font-size:13px;">
          <div>
            <strong>${esc(s.name_ar)}</strong>
            <div style="color:#cbd5e1;font-size:12px;">${esc(s.description_ar)} (${esc(s.step_count)} خطوات)</div>
          </div>
          <button type="button" class="btn btn-primary" style="background:#1D4ED8;border-color:#1D4ED8;color:#FFFFFF;" data-run-sop="${esc(s.sop_id)}">تشغيل SOP</button>
        </div>
      `).join('');
    } catch (e) {
      box.innerHTML = `<div style="color:#fca5a5;font-size:13px;">تعذر تحميل الـ SOPs: ${esc(e.message)}</div>`;
    }
  }

  loadKeys();
  loadCapabilities();
  loadCheckpoints();
  loadApprovals();
  loadCapabilityRegistry();
  loadSops();
})();
