/* Yemen AI Training & Knowledge Center (/training) — 100% real backend data, zero dummy items. */
(function () {
  "use strict";

  var state = {
    user: null,
    canManage: false,
    activeTab: "learning", // "learning" | "knowledge"
    search: "",
    paths: [],
    modules: [],
    studyCourses: [],
    labs: [],
    scenarios: [],
    attempts: [],
    progressSummary: null,
    documents: [],
    knowledge: [],
    notes: [],
    activeCourse: null,
    activeLessonIdx: 0,
    knowledgeFilter: "all"
  };

  function $(id) {
    return document.getElementById(id);
  }

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function toast(msg, isError) {
    var box = $("tcToast");
    if (!box) return;
    box.textContent = msg;
    box.className = "tc-toast show" + (isError ? " err" : "");
    clearTimeout(box._t);
    box._t = setTimeout(function () {
      box.classList.remove("show");
    }, 3200);
  }

  async function apiJson(url, opts) {
    var res = await fetch(url, Object.assign({ credentials: "include" }, opts || {}));
    var data = await res.json().catch(function () { return {}; });
    if (!res.ok) throw new Error(data.detail || data.message || ("HTTP " + res.status));
    return data;
  }

  async function loadAllData() {
    // 1. User session & role
    try {
      var me = await apiJson("/api/auth/me");
      state.user = me;
      var role = String(me.role || "").toLowerCase();
      state.canManage = role === "admin" || role === "developer" || role === "trainer";
    } catch (_) {
      state.user = null;
      state.canManage = false;
    }

    // 2. Cyber overview, academy paths, progress, scenarios (only if authorized)
    var settled = await Promise.allSettled([
      apiJson("/api/cyber/academy/paths"),
      apiJson("/api/cyber/academy/progress"),
      apiJson("/api/cyber/overview"),
      apiJson("/api/cyber/execution/scenarios"),
      apiJson("/api/study/courses"),
      apiJson("/api/knowledge"),
      apiJson("/api/chat/documents")
    ]);

    if (settled[0].status === "fulfilled") state.paths = settled[0].value.paths || [];
    if (settled[1].status === "fulfilled") {
      state.progressSummary = settled[1].value;
      state.attempts = settled[1].value.attempts || [];
    }
    if (settled[2].status === "fulfilled") {
      var ov = settled[2].value;
      state.modules = ov.modules || [];
      state.labs = ov.labs || [];
      state.notes = ov.notes || [];
      state.knowledge = (ov.knowledge || []).concat(state.knowledge);
    }
    if (settled[3].status === "fulfilled") {
      state.scenarios = settled[3].value.scenarios || [];
    }
    if (settled[4].status === "fulfilled") {
      var sc = settled[4].value;
      state.studyCourses = Array.isArray(sc) ? sc : (sc.courses || []);
    }
    if (settled[5].status === "fulfilled") {
      var kn = settled[5].value;
      var kList = Array.isArray(kn) ? kn : (kn.items || kn.knowledge || []);
      state.knowledge = kList.concat(state.knowledge.filter(function (x) { return x && x.id; }));
    }
    if (settled[6].status === "fulfilled") {
      var docs = settled[6].value;
      state.documents = Array.isArray(docs) ? docs : (docs.documents || []);
    }

    renderHeader();
    renderMain();
  }

  function computeRealProgress() {
    var totalMods = state.paths.reduce(function (acc, p) { return acc + (p.modules ? p.modules.length : 0); }, 0) + state.modules.length;
    var completedSet = (state.progressSummary && state.progressSummary.completed_modules) || [];
    var completedMods = completedSet.length + state.modules.filter(function (m) { return m.status === "completed"; }).length;
    var pct = totalMods > 0 ? Math.min(100, Math.round((completedMods / totalMods) * 100)) : 0;
    return { total: totalMods, completed: completedMods, pct: pct };
  }

  function renderHeader() {
    var name = (state.user && (state.user.display_name || state.user.username)) || "متدرب Yemen AI";
    $("tcGreeting").textContent = "مرحباً بعودتك، " + name;
    var prog = computeRealProgress();
    $("tcHeaderProgress").textContent = prog.total > 0
      ? ("التقدم الفعلي: " + prog.pct + "% (" + prog.completed + " من " + prog.total + " وحدة)")
      : "لا توجد وحدات مسجلة بعد";

    var adminBtn = $("tcAdminBtn");
    if (adminBtn) adminBtn.hidden = !state.canManage;

    var lastCourseBtn = $("tcContinueLastBtn");
    if (lastCourseBtn) {
      var hasTarget = state.paths.length > 0 || state.studyCourses.length > 0 || state.modules.length > 0;
      lastCourseBtn.disabled = !hasTarget;
    }
  }

  function switchTab(tab) {
    state.activeTab = tab;
    state.activeCourse = null;
    $("tabLearningBtn").classList.toggle("active", tab === "learning");
    $("tabKnowledgeBtn").classList.toggle("active", tab === "knowledge");
    renderMain();
  }

  function renderMain() {
    var host = $("tcWorkspace");
    if (!host) return;
    if (state.activeCourse) {
      renderCourseWorkspace(host);
      return;
    }
    if (state.activeTab === "learning") renderLearningCenter(host);
    else renderKnowledgeCenter(host);
  }

  /* ── LEARNING CENTER TAB ──────────────────────────────────────────── */
  function renderLearningCenter(host) {
    var q = (state.search || "").trim().toLowerCase();
    var prog = computeRealProgress();
    var lastAttempt = state.attempts[0] || null;
    var nextPath = state.paths[0] || null;
    var nextMod = nextPath && nextPath.modules && nextPath.modules[0] ? nextPath.modules[0] : null;
    var openLabs = state.labs.filter(function (l) { return l.status !== "solved"; });

    var filteredPaths = state.paths.filter(function (p) {
      return !q || (p.title + " " + (p.description || "")).toLowerCase().includes(q);
    });
    var filteredCourses = state.studyCourses.filter(function (c) {
      return !q || ((c.title || "") + " " + (c.subject || "") + " " + (c.content || "")).toLowerCase().includes(q);
    });
    var filteredModules = state.modules.filter(function (m) {
      return !q || ((m.title || "") + " " + (m.category || "") + " " + (m.description || "")).toLowerCase().includes(q);
    });
    var filteredLabs = state.labs.filter(function (l) {
      return !q || ((l.title || "") + " " + (l.category || "") + " " + (l.objective || "")).toLowerCase().includes(q);
    });
    var filteredScenarios = state.scenarios.filter(function (s) {
      return !q || ((s.title || "") + " " + (s.category || "")).toLowerCase().includes(q);
    });

    var continueHtml =
      '<section class="tc-section">' +
        '<div class="tc-sec-head"><h2>متابعة التعلّم</h2></div>' +
        '<div class="tc-continue-grid">' +
          '<article class="tc-card">' +
            '<span class="tc-label">المسار الحالي</span>' +
            '<strong>' + esc(nextPath ? nextPath.title : (state.modules[0] ? state.modules[0].title : "لا يوجد مسار نشط بعد")) + '</strong>' +
            '<span class="tc-muted">' + esc(nextMod ? ("الدرس التالي: " + nextMod.title) : "ابدأ باستكشاف المسارات المتاحة أدناه") + '</span>' +
          '</article>' +
          '<article class="tc-card">' +
            '<span class="tc-label">نسبة الإنجاز الفعلية</span>' +
            '<strong>' + prog.pct + '%</strong>' +
            '<div class="tc-bar"><span style="width:' + prog.pct + '%"></span></div>' +
            '<span class="tc-muted">' + prog.completed + ' من ' + prog.total + ' وحدات مكتملة</span>' +
          '</article>' +
          '<article class="tc-card">' +
            '<span class="tc-label">آخر تقييم عملي</span>' +
            '<strong>' + esc(lastAttempt ? (lastAttempt.score_percent + "% — " + (lastAttempt.passed ? "ناجح" : "قيد التحسين")) : "لا توجد محاولات بعد") + '</strong>' +
            '<span class="tc-muted">' + esc(lastAttempt ? (lastAttempt.path_id + " / " + lastAttempt.module_id) : "أكمل اختبار وحدة لعرض نتيجتك") + '</span>' +
          '</article>' +
          '<article class="tc-card">' +
            '<span class="tc-label">تحديات ومختبرات مفتوحة</span>' +
            '<strong>' + openLabs.length + ' مختبر</strong>' +
            '<span class="tc-muted">' + (openLabs[0] ? ("التالي: " + esc(openLabs[0].title)) : "لا توجد مختبرات غير مكتملة") + '</span>' +
          '</article>' +
        '</div>' +
      '</section>';

    // Real paths & courses only
    var pathsCards = filteredPaths.map(function (p) {
      var modCount = p.modules ? p.modules.length : 0;
      return (
        '<article class="tc-card tc-click" data-open-path="' + esc(p.id) + '">' +
          '<div class="tc-card-top"><span class="tc-badge">' + esc(p.level || "مسار عملي") + '</span><span class="tc-muted">' + modCount + ' وحدات</span></div>' +
          '<strong>' + esc(p.title) + '</strong>' +
          '<p class="tc-muted">' + esc(p.description || "مسار تدريبي منظم مرتبط بمختبرات وتقييمات عملية.") + '</p>' +
          '<button type="button" class="tc-btn primary">فتح المسار</button>' +
        '</article>'
      );
    }).join("");

    var moduleCards = filteredModules.map(function (m) {
      return (
        '<article class="tc-card tc-click" data-open-module="' + esc(m.id) + '">' +
          '<div class="tc-card-top"><span class="tc-badge">' + esc(m.category || "وحدة تدريبية") + '</span><span class="tc-muted">' + esc(m.progress || 0) + '%</span></div>' +
          '<strong>' + esc(m.title) + '</strong>' +
          '<p class="tc-muted">' + esc(m.description || "") + '</p>' +
          '<button type="button" class="tc-btn">بدء الدرس</button>' +
        '</article>'
      );
    }).join("");

    var studyCards = filteredCourses.map(function (c) {
      return (
        '<article class="tc-card tc-click" data-open-study="' + esc(c.id) + '">' +
          '<div class="tc-card-top"><span class="tc-badge">' + esc(c.subject || "مقرر") + '</span><span class="tc-muted">' + esc(c.uploader || "") + '</span></div>' +
          '<strong>' + esc(c.title) + '</strong>' +
          '<p class="tc-muted">' + esc((c.content || "").slice(0, 110)) + '...</p>' +
          '<button type="button" class="tc-btn">فتح المقرر</button>' +
        '</article>'
      );
    }).join("");

    var exploreHtml =
      '<section class="tc-section">' +
        '<div class="tc-sec-head"><h2>استكشف التدريب</h2><span class="tc-muted">المسارات والمقررات المتوفرة فعلياً في قاعدة البيانات</span></div>' +
        ((pathsCards || moduleCards || studyCards)
          ? '<div class="tc-grid">' + pathsCards + moduleCards + studyCards + '</div>'
          : '<div class="tc-empty">لا توجد مسارات أو مقررات مطابقة حالياً في قاعدة البيانات.</div>') +
      '</section>';

    // Labs & Challenges
    var labsHtml = filteredLabs.map(function (l) {
      var solved = l.status === "solved";
      return (
        '<article class="tc-card">' +
          '<div class="tc-card-top"><span class="tc-badge">' + esc(l.difficulty || "عملي") + '</span><span class="tc-status ' + (solved ? "ok" : "") + '">' + (solved ? "مكتمل ✓" : "متاح") + '</span></div>' +
          '<strong>' + esc(l.title) + '</strong>' +
          '<p class="tc-muted">' + esc(l.objective || "") + '</p>' +
          '<a class="tc-btn" href="/cybersecurity">فتح في المختبر العملي</a>' +
        '</article>'
      );
    }).join("");

    var scenHtml = filteredScenarios.map(function (s) {
      return (
        '<article class="tc-card">' +
          '<div class="tc-card-top"><span class="tc-badge">CTF / سيناريو</span><span class="tc-muted">' + esc(s.category || "عملي") + '</span></div>' +
          '<strong>' + esc(s.title) + '</strong>' +
          '<p class="tc-muted">' + esc(s.description || "") + '</p>' +
          '<a class="tc-btn" href="/cybersecurity">تشغيل التحدي</a>' +
        '</article>'
      );
    }).join("");

    var labsSection =
      '<section class="tc-section">' +
        '<div class="tc-sec-head"><h2>المختبرات والتحديات العملية</h2><span class="tc-muted">مختبراتي · تحديات CTF · التقييمات السابقة (' + state.attempts.length + ')</span></div>' +
        ((labsHtml || scenHtml)
          ? '<div class="tc-grid">' + labsHtml + scenHtml + '</div>'
          : '<div class="tc-empty">لا توجد مختبرات أو تحديات مسجلة لهذا الحساب بعد.</div>') +
      '</section>';

    host.innerHTML = continueHtml + exploreHtml + labsSection;

    host.querySelectorAll("[data-open-path]").forEach(function (el) {
      el.addEventListener("click", function () {
        var pid = el.getAttribute("data-open-path");
        var p = state.paths.find(function (x) { return x.id === pid; });
        if (p) {
          state.activeCourse = { kind: "path", data: p };
          state.activeLessonIdx = 0;
          renderMain();
        }
      });
    });
    host.querySelectorAll("[data-open-module]").forEach(function (el) {
      el.addEventListener("click", function () {
        var mid = el.getAttribute("data-open-module");
        var m = state.modules.find(function (x) { return String(x.id) === String(mid); });
        if (m) {
          state.activeCourse = { kind: "module", data: m };
          state.activeLessonIdx = 0;
          renderMain();
        }
      });
    });
    host.querySelectorAll("[data-open-study]").forEach(function (el) {
      el.addEventListener("click", function () {
        var cid = el.getAttribute("data-open-study");
        var c = state.studyCourses.find(function (x) { return String(x.id) === String(cid); });
        if (c) {
          state.activeCourse = { kind: "study", data: c };
          state.activeLessonIdx = 0;
          renderMain();
        }
      });
    });
  }

  /* ── COURSE & LESSON WORKSPACE ────────────────────────────────────── */
  function renderCourseWorkspace(host) {
    var c = state.activeCourse;
    var title = c.data.title;
    var units = c.kind === "path"
      ? (c.data.modules || [])
      : [{ id: c.data.id, title: c.data.title, description: c.data.description || c.data.subject || "", content: c.data.content || "" }];
    var unit = units[state.activeLessonIdx] || units[0] || {};
    var linkedLab = state.labs.find(function (l) {
      return (l.category || "").toLowerCase() === (c.data.category || "").toLowerCase();
    }) || state.labs[0] || null;

    var unitsHtml = units.map(function (u, idx) {
      return '<button type="button" class="tc-unit-btn ' + (idx === state.activeLessonIdx ? "active" : "") + '" data-unit-idx="' + idx + '">' +
        '<span>' + (idx + 1) + '. ' + esc(u.title) + '</span>' +
      '</button>';
    }).join("");

    var quizHtml = "";
    if (c.kind === "path" && unit.questions && unit.questions.length) {
      quizHtml =
        '<div class="tc-quiz-box">' +
          '<h3>اختبار قصير للوحدة</h3>' +
          '<form id="tcUnitQuizForm">' +
            unit.questions.map(function (q, qi) {
              return '<div class="tc-q-item"><p><strong>' + (qi + 1) + '. ' + esc(q.prompt) + '</strong></p>' +
                (q.options || []).map(function (opt, oi) {
                  return '<label class="tc-opt"><input type="radio" name="' + esc(q.id || ("q" + qi)) + '" value="' + oi + '" required /> <span>' + esc(opt) + '</span></label>';
                }).join("") +
              '</div>';
            }).join("") +
            '<button type="submit" class="tc-btn primary">تصحيح الاختبار وحفظ التقدم</button>' +
          '</form>' +
          '<div id="tcQuizResult"></div>' +
        '</div>';
    }

    host.innerHTML =
      '<div class="tc-course-bar">' +
        '<button type="button" id="tcBackToList" class="tc-btn">← العودة إلى مركز التعلّم</button>' +
        '<strong>' + esc(title) + '</strong>' +
        (linkedLab ? '<a href="/cybersecurity" class="tc-btn primary">الانتقال إلى المختبر المرتبط: ' + esc(linkedLab.title) + '</a>' : '') +
      '</div>' +
      '<div class="tc-course-layout">' +
        '<aside class="tc-units-col">' +
          '<div class="tc-label" style="margin-bottom:8px;">الوحدات والدروس (' + units.length + ')</div>' +
          unitsHtml +
        '</aside>' +
        '<article class="tc-lesson-col">' +
          '<h2>' + esc(unit.title || title) + '</h2>' +
          '<p class="tc-muted">' + esc(unit.description || c.data.description || "") + '</p>' +
          '<div class="tc-lesson-body">' + esc(unit.content || "تعتمد هذه الوحدة على التطبيق المباشر داخل المختبر العملي وحفظ الملاحظات في مركز المعرفة.") + '</div>' +
          '<div class="tc-lesson-actions">' +
            '<button type="button" id="tcSaveNoteFromLesson" class="tc-btn">حفظ ملخص الدرس في ملاحظاتي</button>' +
            (c.kind === "module" ? '<button type="button" id="tcMarkModuleDone" class="tc-btn primary">تحديد الوحدة كمكتملة</button>' : '') +
          '</div>' +
          quizHtml +
        '</article>' +
      '</div>';

    $("tcBackToList").onclick = function () {
      state.activeCourse = null;
      renderMain();
    };
    host.querySelectorAll("[data-unit-idx]").forEach(function (b) {
      b.onclick = function () {
        state.activeLessonIdx = Number(b.getAttribute("data-unit-idx"));
        renderMain();
      };
    });

    var saveNoteBtn = $("tcSaveNoteFromLesson");
    if (saveNoteBtn) {
      saveNoteBtn.onclick = async function () {
        try {
          await apiJson("/api/cyber/notes", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              title: unit.title || title,
              tag: "درس",
              content: (unit.description || unit.content || title).slice(0, 800)
            })
          });
          toast("تم حفظ ملخص الدرس في مركز المعرفة ✓");
        } catch (err) {
          toast(err.message, true);
        }
      };
    }

    var markBtn = $("tcMarkModuleDone");
    if (markBtn && c.kind === "module") {
      markBtn.onclick = async function () {
        try {
          await apiJson("/api/cyber/modules/" + encodeURIComponent(c.data.id) + "/progress", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ status: "completed", progress: 100 })
          });
          toast("تم حفظ تقدمك بنجاح ✓");
          await loadAllData();
        } catch (err) {
          toast(err.message, true);
        }
      };
    }

    var qForm = $("tcUnitQuizForm");
    if (qForm) {
      qForm.onsubmit = async function (ev) {
        ev.preventDefault();
        var fd = new FormData(qForm);
        var answers = {};
        fd.forEach(function (val, key) { answers[key] = Number(val); });
        try {
          var res = await apiJson("/api/cyber/academy/assessments/grade", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ path_id: c.data.id, module_id: unit.id, answers: answers })
          });
          $("tcQuizResult").innerHTML =
            '<div class="tc-card" style="margin-top:10px;">' +
              '<strong>النتيجة: ' + esc(res.score_percent) + '% (' + (res.passed ? "ناجح ✓" : "لم يكتمل بعد") + ')</strong>' +
              '<p class="tc-muted">' + esc(res.module_completion_note || "") + '</p>' +
            '</div>';
          await loadAllData();
        } catch (err) {
          toast(err.message, true);
        }
      };
    }
  }

  /* ── KNOWLEDGE CENTER TAB ─────────────────────────────────────────── */
  function renderKnowledgeCenter(host) {
    var q = (state.search || "").trim().toLowerCase();
    var docs = state.documents.filter(function (d) {
      return !q || (d.filename || d.title || "").toLowerCase().includes(q);
    });
    var know = state.knowledge.filter(function (k) {
      return !q || ((k.title || "") + " " + (k.content || "")).toLowerCase().includes(q);
    });
    var notes = state.notes.filter(function (n) {
      return !q || ((n.title || "") + " " + (n.content || "")).toLowerCase().includes(q);
    });

    host.innerHTML =
      '<section class="tc-section">' +
        '<div class="tc-sec-head">' +
          '<h2>مكتبة الملفات ومصادر المعرفة</h2>' +
          '<button type="button" id="tcAddKnowledgeBtn" class="tc-btn primary">＋ إضافة مصدر معرفة / Cheat Sheet</button>' +
        '</div>' +
        '<div class="tc-grid">' +
          (docs.map(function (d) {
            return '<article class="tc-card"><span class="tc-badge">ملف مرفوع</span><strong>' + esc(d.filename || d.title) + '</strong><span class="tc-muted">' + esc(d.chunks_count ? (d.chunks_count + " مقطع مفهرس") : "مستند") + '</span></article>';
          }).join("")) +
          (know.map(function (k) {
            return '<article class="tc-card"><span class="tc-badge">' + esc(k.source_type || k.source || "مرجع / Cheat Sheet") + '</span><strong>' + esc(k.title) + '</strong><p class="tc-muted">' + esc((k.content || "").slice(0, 120)) + '</p></article>';
          }).join("")) +
        '</div>' +
        ((!docs.length && !know.length) ? '<div class="tc-empty">لا توجد ملفات أو مصادر معرفة مضافة بعد.</div>' : '') +
      '</section>' +
      '<section class="tc-section">' +
        '<div class="tc-sec-head">' +
          '<h2>ملاحظاتي (' + notes.length + ')</h2>' +
          '<button type="button" id="tcAddNoteBtn" class="tc-btn">＋ ملاحظة جديدة</button>' +
        '</div>' +
        (notes.length
          ? '<div class="tc-grid">' + notes.map(function (n) {
              return '<article class="tc-card"><div class="tc-card-top"><span class="tc-badge">' + esc(n.tag || "ملاحظة") + '</span><button type="button" class="tc-del-btn" data-del-note="' + esc(n.id) + '">حذف</button></div><strong>' + esc(n.title) + '</strong><p class="tc-muted">' + esc(n.content || "") + '</p></article>';
            }).join("") + '</div>'
          : '<div class="tc-empty">لا توجد ملاحظات شخصية محفوظة بعد.</div>') +
      '</section>';

    $("tcAddNoteBtn").onclick = function () {
      var dlg = $("tcNoteDialog");
      if (dlg) dlg.showModal();
    };
    $("tcAddKnowledgeBtn").onclick = function () {
      var dlg = $("tcKnowledgeDialog");
      if (dlg) dlg.showModal();
    };
    host.querySelectorAll("[data-del-note]").forEach(function (b) {
      b.onclick = async function () {
        try {
          await apiJson("/api/cyber/notes/" + encodeURIComponent(b.getAttribute("data-del-note")), { method: "DELETE" });
          toast("تم حذف الملاحظة");
          await loadAllData();
        } catch (err) {
          toast(err.message, true);
        }
      };
    });
  }

  /* ── INIT & EVENTS ────────────────────────────────────────────────── */
  function wireUi() {
    $("tabLearningBtn").onclick = function () { switchTab("learning"); };
    $("tabKnowledgeBtn").onclick = function () { switchTab("knowledge"); };
    $("tcSearchInput").oninput = function (e) {
      state.search = e.target.value || "";
      renderMain();
    };
    $("tcContinueLastBtn").onclick = function () {
      if (state.paths[0]) { state.activeCourse = { kind: "path", data: state.paths[0] }; renderMain(); }
      else if (state.modules[0]) { state.activeCourse = { kind: "module", data: state.modules[0] }; renderMain(); }
      else if (state.studyCourses[0]) { state.activeCourse = { kind: "study", data: state.studyCourses[0] }; renderMain(); }
    };

    var adminBtn = $("tcAdminBtn");
    if (adminBtn) {
      adminBtn.onclick = function () {
        var dlg = $("tcAdminDialog");
        if (dlg) dlg.showModal();
      };
    }

    var noteForm = $("tcNoteForm");
    if (noteForm) {
      noteForm.onsubmit = async function (ev) {
        ev.preventDefault();
        var fd = new FormData(noteForm);
        try {
          await apiJson("/api/cyber/notes", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ title: fd.get("title"), tag: fd.get("tag") || "ملاحظة", content: fd.get("content") })
          });
          $("tcNoteDialog").close();
          noteForm.reset();
          toast("تم حفظ الملاحظة ✓");
          await loadAllData();
        } catch (err) { toast(err.message, true); }
      };
    }

    var kForm = $("tcKnowledgeForm");
    if (kForm) {
      kForm.onsubmit = async function (ev) {
        ev.preventDefault();
        var fd = new FormData(kForm);
        try {
          await apiJson("/api/knowledge", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ title: fd.get("title"), content: fd.get("content"), source: fd.get("source") || "Cheat Sheet" })
          });
          $("tcKnowledgeDialog").close();
          kForm.reset();
          toast("تمت إضافة مصدر المعرفة ✓");
          await loadAllData();
        } catch (err) { toast(err.message, true); }
      };
    }

    var adminCourseForm = $("tcAdminCourseForm");
    if (adminCourseForm) {
      adminCourseForm.onsubmit = async function (ev) {
        ev.preventDefault();
        var fd = new FormData(adminCourseForm);
        try {
          await apiJson("/api/study/courses", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ subject: fd.get("subject"), title: fd.get("title"), content: fd.get("content") })
          });
          $("tcAdminDialog").close();
          adminCourseForm.reset();
          toast("تم إنشاء المقرر في قاعدة البيانات ✓");
          await loadAllData();
        } catch (err) { toast(err.message, true); }
      };
    }
  }

  wireUi();
  loadAllData();
})();
