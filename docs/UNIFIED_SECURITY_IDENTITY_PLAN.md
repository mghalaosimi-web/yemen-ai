# Yemen AI — Unified Security, Identity & Access Governance Plan

> **Document ID:** `YAI-SECURITY-PLAN-001`  
> **Version:** `1.0.0`  
> **Status:** DRAFT ENGINEERING PLAN — PENDING OWNER & INDEPENDENT REVIEW (NOT IMPLEMENTED)  
> **Baseline branch:** `main` (Commit `49ab497`, Runtime `10.2.0`)  
> **Baseline date:** 2026-12-25  
> **Target Milestone:** `2027-10-10` (تاريخ تخطيطي وليس ضمان إطلاق)  
> **Owner:** Mohammed Ghaleb Alaosimi (M.GH.AL)  
> **Cost Policy:** `0 USD — ZERO COST` (إلزامي وغير قابل للتفاوض)  
> **Related Reference Plans:** [YAI-UI-PLAN-001](https://www.google.com/search?q=UNIFIED_UI_UX_REBUILD_PLAN.md) · [YAI-SOURCE-PLAN-001](https://www.google.com/search?q=UNIFIED_SOURCE_INTELLIGENCE_PLAN.md)

---

## 1. هوية الوثيقة (Document Identity)

| الحقل | القيمة |
|---|---|
| معرف الوثيقة (Document ID) | `YAI-SECURITY-PLAN-001` |
| العنوان الرسمي | Unified Security, Identity & Access Governance Architecture |
| الإصدار والحالة | `1.0.0` — خطة هندسية قيد المراجعة (مرحلة التخطيط فقط) |
| المالك والمنظومة | Mohammed Ghaleb Alaosimi — Yemen AI / M.GH.AL |
| النطاق | المصادقة، تشفير كلمات المرور، إدارة الجلسات وإبطال الرموز، التحكم بالصلاحيات (RBAC)، عزل المستخدمين والمستندات، حماية SSRF وحقن التعليمات، إدارة الأسرار (خاصة مفاتيح Gemini/Groq)، الترويسات الأمنية، وسجل التدقيق الأمني |
| المستودع المرجعي | `https://github.com/mghalaosimi-web/yemen-ai` (`main` @ `49ab497`) |
| المخطط المعماري | [docs/diagrams/yai-security-trust-boundaries.svg](https://www.google.com/search?q=diagrams%2Fyai-security-trust-boundaries.svg) |

---

## 2. الملخص التنفيذي (Executive Summary)

تضع هذه الوثيقة خطة الأمن والهوية وحوكمة الوصول لمنصة **Yemen AI** بتكلفة **0 USD**. أظهرت المراجعة المباشرة للكود في `main` (`49ab497`) تحسناً واضحاً مقارنة بالمراحل القديمة (مثل الانتقال إلى `PBKDF2-HMAC-SHA256` بـ 260,000 دورة وملح عشوائي 16 بايت لكل مستخدم في `app/services/auth_service.py`، وإبطال التوكنات عبر `jti` وجدول `revoked_tokens`، وتعطيل الحسابات التجريبية في الإنتاج، وإضافة `LoginRateLimiter`).

مع ذلك، رصد الفحص **7 ثغرات وفجوات أمنية فعلية** في الكود الحالي تتطلب معالجة ممنهجة قبل أي إطلاق عام: (1) خطأ إعادة التوجيه في `portal_gate` بملف `app/main.py` الذي يعيد توجيه غير المسجلين إلى `/?next=...` بينما `/` تعرض `user.html` وليس `/login`، (2) تخفيض طول كلمة مرور المسؤول الأولي في الإنتاج إلى 6 أحرف (`4520006`) خلافاً لتوصية `.env.example` (12 حرفاً)، (3) بقاء مسار توافق الملح الثابت القديم `_LEGACY_SALT = b'yemen-ai-v4'` دون خطة إيقاف وتهجير، (4) فحص SSRF في `backend/api/models.py` يفحص النص الخام للعنوان دون حل DNS وقت الاتصال، (5) غياب ترويسات الأمان HTTP (`CSP`, `X-Frame-Options`, `HSTS`)، (6) غياب حماية على مسارات `backend/api/knowledge_v101.py` (غير مركبة حالياً)، و(7) وجود جدول `api_keys` غير مستخدم دون تصميم لتشفير وتدوير المفاتيح.

---

## 3. الأهداف وغير الأهداف (Goals & Non-Goals)

### الأهداف (Goals)
1. ضمان مصادقة قوية وتفويض خادمي صارم (Server-Side RBAC) على كل مسار صفحة وAPI دون استثناء.
2. القضاء على ثغرات SSRF وDNS Rebinding في قارئ الروابط (`external_research.py`) وإعدادات مزودي النماذج (`models.py`).
3. فرض عزل كامل لبيانات ومستندات وجلسات كل مستخدم (Zero Cross-User Leakage).
4. حماية مفاتيح المالك (`AI_API_KEY`, `GEMINI_API_KEY`, `YEMEN_AI_SECRET_KEY`) بمنع وجودها في Git أو السجلات أو واجهات الاستجابة، مع فحص آلي في CI (بأدوات مفتوحة المصدر `0 USD`).
5. توفير سجل تدقيق أمني موثوق لكل عملية دخول فاشلة، تغيير دور، تعديل إعدادات، أو حذف مستخدم.

### غير الأهداف (Non-Goals)
- لا تعتمد الخطة على مزودي هوية مدفوعين (مثل Auth0 / Okta المدفوعة) أو جدران حماية سحابية مدفوعة (Paid WAF).
- لا تهدف إلى شهادة امتثال رسمية مكلفة (مثل SOC2 / ISO 27001 المدفوعة) في هذه المرحلة الطلابية صفر التكلفة، لكنها تلتزم بممارسات OWASP ASVS الأساسية.

---

## 4. خط الأساس الحالي في المستودع (Existing Repository Baseline)

| المكوّن | المسار في المستودع | الفئة / الدالة الفعلية | حالة التحقق | الملاحظات الأمنية الفعلية |
|---|---|---|---|---|
| تشفير كلمات المرور والرموز | `app/services/auth_service.py` | `hash_password`, `verify_password`, `create_token`, `decode_token`, `revoke_token` | متحقق في الكود بالمراجعة | يستخدم PBKDF2-SHA256 (260k, 16B salt) وتوقيع HMAC-SHA256 مخصص (`body.sig`) وليس `PyJWT`؛ يحتفظ بـ `_LEGACY_SALT` للتوافق القديم |
| حماية محاولات الدخول | `app/services/rate_limiter.py` | `LoginRateLimiter`, `_AttemptBucket` | متحقق في الكود بالمراجعة | يعمل بالذاكرة؛ يُصفّر عند إعادة تشغيل الحاوية (مغطى بـ `test_rate_limiter.py` و`test_v95_login_ratelimit.py`) |
| بوابة البوابات وحساب الإنتاج | `app/main.py` | `portal_gate`, `ensure_bootstrap_admin`, `ensure_demo_users` | متحقق في الكود بالمراجعة | يعطل الحسابات التجريبية عند `YEMEN_AI_ENV=production`؛ لكنه يقبل 6 أحرف لكلمة مرور bootstrap، ويعيد التوجيه إلى `/?next=` بدلاً من `/login?next=` |
| عزل نطاقات المعرفة | `backend/services/access_control.py` | `KnowledgeAccessContext`, `filter_by_access_scope` | متحقق في الكود بالمراجعة | يصفّي المقاطع حسب المالك والجلسة (مغطى بـ `test_v101_access_scopes.py`) |
| فحص روابط المزودين والويب | `backend/api/models.py`, `backend/services/external_research.py` | `_validate_provider_url`, `_is_safe_public_url` | موجود ويحتاج تعزيزاً | يجب التحقق من إعادة التوجيه (Redirects) وحل DNS وقت الاتصال لمنع DNS Rebinding |
| الإعدادات الأمنية | `app/core/config.py` | `SECRET_KEY`, `COOKIE_SECURE`, `CORS_ORIGINS`, `ALLOWED_UPLOAD_EXTENSIONS` | متحقق في الكود بالمراجعة | يرفع `RuntimeError` إذا بقي `SECRET_KEY` افتراضياً في الإنتاج |

---

## 5. القدرات الحالية المتحققة (Verified Existing Capabilities)

- رفض الإقلاع في الإنتاج إذا لم يُغيّر `YEMEN_AI_SECRET_KEY` (`app/core/config.py`).
- تعطيل الحسابات التجريبية تلقائياً عند `YEMEN_AI_ENV=production` (`app/main.py`).
- إبطال فوري لتوكنات الجلسة وBearer عند تسجيل الخروج مع تخزين `jti` في جدول `revoked_tokens` (`app/services/auth_service.py`).
- تقييد CORS فقط عند ضبط `YEMEN_AI_CORS_ORIGINS` بدلاً من فتحه للجميع.
- تغطية اختبارية أولية للأمن في `tests/test_access_gate.py`, `tests/test_v95_login_ratelimit.py`, `tests/test_v103_security_and_rag_hardening.py`.

---

## 6. الفجوات والمخاطر الحالية (Current Gaps & Risks)

1. **خطأ إعادة توجيه `portal_gate` (عالية — UX + أمان):** `app/main.py` يعيد توجيه المستخدم غير المصادق على `/developer` أو `/training` إلى `/?next=...`، لكن `/` يعرض `user.html` (محادثة الزوار) وليس `/login` (`index.html`).
2. **كلمة مرور Bootstrap قصيرة (عالية):** `app/main.py` يقبل `len(_boot_pass) >= 6` في الإنتاج بينما `.env.example` يوصي بـ `>= 12` حرفاً.
3. **عدم وجود Rate Limit على `POST /api/chat` للزوار (عالية):** فتح `POST /api/chat` للزوار (`ad0a69e`) بدون حد معدل لكل IP/جلسة يعرض حصة Gemini/Groq المجانية للاستنزاف السريع (DoS / Quota Exhaustion).
4. **ثغرة DNS Rebinding وإعادة التوجيه في SSRF (عالية):** فحص اسم المضيف وحده في `_validate_provider_url` لا يمنع نطاقاً عاماً يُحل إلى `127.0.0.1` أو `169.254.169.254`.
5. **غياب الترويسات الأمنية وCSRF (متوسطة):** غياب Middleware يضيف `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, و`SameSite=Lax/Strict` مع حماية CSRF لطلبات الكوكيز المعدّلة.
6. **تعدد أنظمة التوقيع وملح قديم (متوسطة):** وجود `PyJWT` في `requirements.txt` دون استخدامه فعلياً، وبقاء `_LEGACY_SALT = b'yemen-ai-v4'` دون مهلة إنهاء.
7. **غياب فحص الأسرار الآلي في CI (متوسطة):** لا يوجد حالياً `gitleaks` أو `bandit` أو `pip-audit` في `.github/workflows/ci.yml`.

---

## 7. المعمارية المستهدفة (Target Architecture)

تعتمد معمارية الدفاع المتعدد الطبقات (Defense-in-Depth) على 5 حواجز متسلسلة:
1. **حاجز الحافة والترويسات (Edge & Security Headers Middleware):** إضافة ترويسات `CSP`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, و`HSTS` (في الإنتاج)، ومحدد معدل طلبات شامل (Rate Limiter) يشمل الدخول والمحادثة للزوار والتصدير.
2. **حاجز الهوية والجلسات (Identity & Session Layer):**
   - توحيد توقيع الرموز مع `jti` وإبطال فوري، وإلغاء `_LEGACY_SALT` بعد ترحيل أي حسابات قديمة تلقائياً عند أول دخول ناجح (Re-hash on login).
   - تصحيح `portal_gate` لإعادة التوجيه إلى `/login?next=<safe_relative_path>` مع منع Open Redirect.
   - استعادة حد كلمة مرور Bootstrap إلى `>= 12` حرفاً مع تعقيد أدنى (أو تأكيد صريح من المالك).
3. **حاجز التفويض وعزل الكائنات (RBAC & Object-Level Authorization — BOLA Defense):**
   - مصفوفة صلاحيات موحدة للأدوار الخمسة: `admin`, `developer`, `trainer`, `user`, `guest`.
   - فحص ملكية صريح (`owner_username == claims['sub']`) في كل نقطة تقرأ أو تعدل أو تحذف محادثة أو مستنداً أو ذاكرة.
4. **حاجز الخروج الشبكي والملفات (Egress SSRF & Upload Sandbox):**
   - وحدة مشتركة `safe_http_guard.py` تحل DNS، ترفض جميع الشبكات الخاصة/Loopback/Link-Local/Metadata (IPv4 & IPv6)، وتعيد الفحص عند كل Redirect (بحد أقصى 3 تحويلات).
   - التحقق من Magic Bytes للرفع وتقييد حجم الملفات وموارد التحليل.
5. **حاجز الأسرار والتدقيق (Secrets Hygiene & Audit):**
   - منع أي سر في Git أو السجلات أو الاستجابات؛ تشفير/تجزئة مفاتيح API (`SHA-256` + بادئة تعريف فقط) في جدول `api_keys` إذا فُعلت.
   - تسجيل أمني مهيكَل في `system_events` لكل أحداث الأمن الحرجة.

---

## 8. المخططات المعمارية (Architecture Diagrams)



```mermaid
flowchart TD
    R["Incoming HTTP Request"] --> H["Security Headers + Rate Limiter (IP / Session / Guest Cap)"]
    H --> A{"Auth Needed?"}
    A -->|Guest Allowed| G["Guest Scoped Context (Strict Quota, No Private Docs)"]
    A -->|Protected| T["Verify Cookie/Bearer + Check revoked_tokens (jti)"]
    T -->|Invalid| R401["401 API / 303 Redirect to /login?next=..."]
    T -->|Valid| RBAC["Server-Side RBAC + Object Ownership Check"]
    RBAC -->|Denied| R403["403 Forbidden + Audit Log"]
    RBAC -->|Allowed| APP["Application Service + Safe Egress / Upload Guard"]
    G --> APP
    APP --> AUD["Structured Security Audit Event (Zero Secrets)"]
```

---

## 9. مسؤوليات المكونات (Component Responsibilities)

| المكون | المسؤولية |
|---|---|
| `AuthService` (`app/services/auth_service.py`) | تجزئة كلمات المرور، إصدار وإبطال الرموز، ترحيل التجزئات القديمة |
| `RateLimiter` (`app/services/rate_limiter.py`) | حماية الدخول والمحادثة (خاصة الزوار) والتصدير من الإغراق |
| `RBAC & PortalGate` (`app/main.py`, `app/api/routes.py`) | فرض الأدوار وحماية مسارات الصفحات وAPI |
| `AccessControl` (`backend/services/access_control.py`) | عزل RAG والمستندات والذاكرة حسب المالك والجلسة |
| `SafeEgressGuard` (مقترح موحد) | حماية موحدة ضد SSRF وDNS Rebinding لكل من `external_research.py` و`models.py` |
| `SecurityAuditLogger` | تسجيل محاولات الاختراق وتغييرات الأدوار وإدارة المستخدمين دون تسريب أسرار |

---

## 10. أدوار المستخدمين والصلاحيات (User Roles & Permissions)

| المسار / العملية | `guest` | `user` | `trainer` | `developer` | `admin` |
|---|---|---|---|---|---|
| `GET /`, `POST /api/chat` (عام محدود) | نعم (بحصة) | نعم | نعم | نعم | نعم |
| `GET/POST/DELETE /api/chat/documents*` | لا | مستنداته فقط | مستنداته فقط | مستنداته فقط | مستنداته فقط |
| `POST /api/datasets/*`, `POST /api/training/*` | لا | لا | نعم | نعم | نعم |
| `GET /api/models/config`, `POST /api/models/reload` | لا | لا | لا | نعم | نعم |
| `PUT /api/models/config` | لا | لا | لا | لا | نعم |
| `GET/POST/PATCH/DELETE /api/users*`, `PUT /api/settings/*` | لا | لا | لا | لا | نعم |
| `GET /api/admin/runtime`, `GET /api/system/events` | لا | لا | لا | قراءة | قراءة |

---

## 11. رحلات المستخدم (User Journeys)

1. **محاولة دخول مخمّن (Brute Force):** بعد 5 محاولات فاشلة خلال النافذة الزمنية، يقفل `LoginRateLimiter` المحاولات مؤقتاً مع إرجاع `429` ومدة الانتظار، ويسجل حدثاً أمنياً في `system_events`.
2. **زائر يحاول فتح `/developer` مباشرة:** يرفض `portal_gate` الطلب ويعيده بأمان إلى `/login?next=/developer` (بعد الإصلاح)؛ وإذا سجل بحساب `user` يُعاد برسالة "صلاحية غير كافية" دون كشف أي بيانات من لوحة المطور.
3. **تسجيل خروج المستخدم:** يُحذف الكوكي، ويُضاف `jti` إلى `revoked_tokens`، فيُرفض أي استخدام لاحق للتوكن القديم فوراً.

---

## 12. شاشات الواجهة والتفاعلات (UI Screens & Interactions)

بالتنسيق مع [YAI-UI-PLAN-001](https://www.google.com/search?q=UNIFIED_UI_UX_REBUILD_PLAN.md):
- **شاشة تسجيل الدخول (`/login`):** رسائل خطأ موحدة غير كاشفة ("اسم المستخدم أو كلمة المرور غير صحيحة")، عدّاد انتظار واضح عند `429`، ورابط عودة لوضع الزائر إذا كان مفعّلاً.
- **حالة انتهاء الجلسة (`401`) والمنع (`403`):** شاشة/تنبيه واضح يميز بين "انتهت جلستك" و"ليس لديك صلاحية"، دون شاشة فارغة أو حلقة إعادة توجيه.
- **بوابة الإدارة (المستخدمون والأدوار):** تأكيد صريح قبل تغيير دور أو حذف حساب، وإخفاء كامل لقيم الأسرار (مثل `AI_API_KEY` يظهر كـ `configured: true` فقط).

---

## 13. عقود واجهات البرمجة (API Contracts)

- `POST /api/auth/login` -> يعيد كوكي `HttpOnly; SameSite=Lax; Secure (prod)` + معلومات الدور (بدون كلمة مرور أو أسرار).
- `POST /api/auth/logout` -> يبطل `jti` فوراً ويحذف الكوكي.
- `GET /api/auth/me` -> يعيد الهوية والدور والصلاحيات الفعالة لبناء قوائم الواجهة.
- `GET/POST/PATCH/DELETE /api/users*` -> محصورة بـ `admin`، مع منع حذف آخر مدير نشط (`last_admin_guard`).
- **تعديل مقترح:** إضافة `POST /api/auth/change-password` للمستخدم المسجل لتغيير كلمة مروره مع إبطال الجلسات السابقة.

---

## 14. نماذج البيانات (Data Models)

- **الجداول القائمة:** `users`, `revoked_tokens`, `api_keys`, `activities`, `system_events`.
- **تطويرات مخططة:**
  - تحديث `api_keys` لحفظ `key_prefix` و`key_hash` (SHA-256) و`scopes` و`expires_at` و`revoked_at` (ممنوع حفظ المفتاح كنص صريح).
  - إضافة عمود `password_updated_at` و`failed_login_count` اختيارياً في `users`.

---

## 15. الأمن والخصوصية (Security & Privacy)

- **حماية مفتاح Gemini الخاص بالمالك:** يُحفظ فقط في متغيرات البيئة المحلية (`.env` المدرج في `.gitignore`) أو Render Environment Variables؛ يُحظر تماماً وضعه في الشيفرة أو التوثيق أو لقطات الشاشة أو سجل Git.
- **حماية الخصوصية:** عدم تسجيل نصوص محادثات المستخدمين أو محتوى مستنداتهم الخاصة في سجلات الأخطاء العامة.
- **التخلص من `PyJWT` المكرر أو اعتماده:** قرار توحيد آلية التوقيع لتقليل السطح البرمجي وتبعيات الأمان.

---

## 16. معالجة الأخطاء والتعافي (Failure Handling)

- عند تلف أو انقطاع فحص `revoked_tokens` في SQLite: الاعتماد على مبدأ **Fail-Closed** (رفض التوكن عند فشل التحقق في الإنتاج بدلاً من `except Exception: pass` الحالية في `auth_service.py`!).
- عند رصد تسرب مفتاح محتمل: توثيق إجراء تدوير فوري (Rotate Key) في Gemini AI Studio / Groq Console و`YEMEN_AI_SECRET_KEY`.

---

## 17. القابلية للمراقبة والتتبع (Observability)

- أحداث أمنية مصنفة في `system_events`: `login_failed`, `login_locked`, `role_changed`, `user_deleted`, `ssrf_blocked`, `guest_quota_exceeded`, `token_revoked`.
- عرض ملخص أمني آمن للمدير فقط دون كشف كلمات مرور أو رموز جلسات.

---

## 18. الأداء وقابلية التوسع (Performance & Scalability)

- تنظيف دوري (`_prune_revoked`) للرموز المنتهية من الذاكرة وSQLite لمنع تضخم جدول `revoked_tokens`.
- تكلفة التحقق من PBKDF2 (260k) مقبولة لتسجيل الدخول فقط ولا تؤثر على طلبات API اللاحقة التي تستخدم التحقق السريع بـ HMAC-SHA256.

---

## 19. استراتيجية الاختبار (Testing Strategy)

- اختبارات وحدة وتكامل أمنية في `pytest`:
  - اختبار BOLA/IDOR: محاولة مستخدم B قراءة/حذف محادثة أو مستند مستخدم A (يجب أن تعيد `403`/`404`).
  - اختبار SSRF: محاولة تمرير `http://127.0.0.1`, `http://169.254.169.254`, `http://[::1]`, وRedirect إلى عنوان داخلي.
  - اختبار `portal_gate`: التحقق من التوجيه الصحيح إلى `/login?next=...` ومنع Open Redirect إلى مواقع خارجية.
  - فحص آلي مجاني في CI: `bandit` (تحليل ثابت لـ Python)، `pip-audit` (ثغرات التبعيات)، `gitleaks` (كشف الأسرار).

---

## 20. معايير القبول (Acceptance Criteria)

1. إصلاح توجيه `portal_gate` إلى `/login` ونجاح اختبار جميع المسارات المحمية.
2. تطبيق `SafeEgressGuard` مع فحص DNS وRedirect في كل من `external_research.py` و`models.py`.
3. تفعيل محدد معدل الطلبات للزوار على `POST /api/chat`.
4. تطبيق Fail-Closed عند فشل فحص إبطال التوكن، وتفعيل ترويسات الأمان HTTP.
5. تشغيل `bandit` و`pip-audit` و`gitleaks` بنجاح في GitHub Actions (بصفر أخطاء حرجة وصفر تكلفة).

---

## 21. الاعتماديات وعقود التكامل (Dependencies & Integration Contracts)

- توفر هذه الخطة طبقة الحماية والتفويض لجميع الخطط التسع الأخرى (`YAI-UI`, `YAI-CORE`, `YAI-SOURCE`, `YAI-KNOWLEDGE`, `YAI-MODELS`, `YAI-DEVELOPER`, `YAI-NOTIFICATIONS`, `YAI-INFRA`, `YAI-QA`).

---

## 22. مسارات العمل المتوازية (Parallel Workstreams)

| المسار | المسؤولية |
|---|---|
| `SEC1` — الهوية والجلسات | إصلاح `portal_gate`, Fail-Closed `revoked_tokens`, `change-password`, إنهاء `_LEGACY_SALT` |
| `SEC2` — SSRF والترويسات | بناء `SafeEgressGuard` وSecurity Headers Middleware ومحدد معدل الزوار |
| `SEC3` — العزل وCI الأمني | اختبارات BOLA الشاملة وإضافة `bandit` و`pip-audit` و`gitleaks` إلى CI |

---

## 23. مراحل التنفيذ (Implementation Phases)

- **المرحلة 1 (عاجلة — P0):** إصلاح `portal_gate`، محدد معدل الزوار، تشديد SSRF، وتغيير Fail-Open إلى Fail-Closed في `decode_token`.
- **المرحلة 2 (P1):** ترويسات الأمان HTTP، سياسة كلمة مرور Bootstrap، فحص CI الأمني المجاني.
- **المرحلة 3 (P2):** تفعيل `api_keys` المجزأة، وتدقيق شامل قبل `2027-10-10`.

---

## 24. ملكية الملفات والوحدات (File & Module Ownership)

- `app/services/auth_service.py`, `app/services/rate_limiter.py`, `backend/services/access_control.py`, `app/core/config.py` (القسم الأمني), والوحدة المقترحة `backend/services/safe_egress.py`.
- مراجعة أمنية إلزامية على `app/main.py`, `app/api/routes.py`, `backend/api/models.py`, `backend/services/external_research.py`.

---

## 25. المخاطر والتخفيف (Risks & Mitigations)

| الخطر | الأثر | التخفيف |
|---|---|---|
| استنزاف حصة API المجانية من قبل زوار مجهولين | حرج | فرض حد صارم لكل IP/دقيقة ويوم للزوار مع تحويل تلقائي للمحلي |
| تسرب مفتاح Gemini API في commit عن طريق الخطأ | حرج | `.gitignore` + `gitleaks` في pre-commit وGitHub Actions + دليل تدوير فوري |
| كسر دخول مستخدمين قدامى عند إزالة `_LEGACY_SALT` | منخفض | ترقية التجزئة تلقائياً عند أول دخول ناجح قبل إزالة المسار القديم |

---

## 26. خارج النطاق (Out of Scope)

- أنظمة المصادقة المؤسسية المدفوعة (SSO/SAML/Okta).
- شهادات أمان أو اختبارات اختراق خارجية مدفوعة.

---

## 27. تعريف الإنجاز (Definition of Done)

- اجتياز جميع اختبارات الأمان (BOLA, SSRF, Auth, Rate Limit) وعمليات الفحص الآلي (`bandit`, `pip-audit`, `gitleaks`) في CI مع صفر ثغرات حرجة.

---

## 28. الأسئلة المفتوحة والقرارات المطلوبة (Open Questions & Decisions Required)

1. **قرار المالك 1:** هل نعيد الحد الأدنى لكلمة مرور `YEMEN_AI_BOOTSTRAP_ADMIN_PASSWORD` في الإنتاج إلى `12` حرفاً (الموصى به أمنياً) أم نُبقيها `6` أحرف وفق التعديل `4520006`؟
2. **قرار المالك 2:** ما هو الحد الأقصى المسموح به للزائر غير المسجل في `POST /api/chat` (المقترح: 10 رسائل في الساعة لكل IP)؟
3. **قرار المالك 3:** هل نُبقي التوقيع المخصص خفيف الوزن بـ `hmac` (ونزيل `PyJWT` غير المستخدم من `requirements.txt`) أم ننتقل لاستخدام `PyJWT` القياسي؟

---

## 29. فحص شرط صفر التكلفة وسير عمل مساعد Gemini (Mandatory Zero-Cost Audit)

### جدول التكلفة للمكونات
| العنصر | الحل المقترح | التكلفة | تصنيف التكلفة | حدود الاستخدام | البديل المجاني/المحلي |
|---|---|---|---|---|---|
| المصادقة والتشفير وRBAC | Python stdlib (`hashlib`, `hmac`, `secrets`) + FastAPI | `0 USD` | مجاني بالكامل ومفتوح المصدر | لا توجد حدود | لا يحتاج بديلاً |
| فحص الثغرات والأسرار | `bandit` + `pip-audit` + `gitleaks` عبر GitHub Actions | `0 USD` | مجاني بالكامل ومفتوح المصدر | مجاني بلا حد في المستودعات العامة على GitHub | تشغيل محلي في جهاز المالك |
| تشفير الاتصال (HTTPS/TLS) | شهادة TLS تلقائية في Render Free / Cloudflare / Let's Encrypt | `0 USD` | مجاني بشروط (نطاق فرعي أو نطاق مملوك) | تجديد تلقائي | شهادة محلية ذاتية التوقيع للتطوير |
| حماية Rate Limiting | `LoginRateLimiter` + محدد ذاكرة/SQLite محلي | `0 USD` | مجاني بالكامل ومفتوح المصدر | يعمل على نسخة واحدة (لا يتشارك بين عدة حاويات) | SQLite-backed limiter |
| مساعد التطوير (Gemini) | مراجعة أمنية للشيفرة وكتابة اختبارات SSRF/BOLA | `0 USD` ضمن الحصة | مجاني ضمن حصة استخدام محدودة | مفتاح المالك في البيئة فقط؛ ممنوع إرسال أسرار في الـ prompts | مراجعة يدوية + `bandit` |

### إجابات أسئلة الاعتماد الستة الإلزامية
1. **هل يمكن بناء هذا الجزء بتكلفة صفر؟** نعم، 100% بأدوات مفتوحة المصدر ومعايير Python القياسية.
2. **هل جميع الخدمات المقترحة مجانية فعلاً؟** نعم، ولا توجد أي خدمة أمنية مدفوعة.
3. **هل توجد حدود أو قيود للحصة المجانية؟** GitHub Actions مجاني بلا حد للمستودع العام؛ Render Free يوفر TLS مجاني مع سكون بعد 15 دقيقة خمول.
4. **هل يمكن تشغيل الجزء محلياً عند انقطاع الخدمات الخارجية؟** نعم، كل مكونات المصادقة وRBAC وفحص الأمان تعمل محلياً 100%.
5. **هل توجد تكلفة مخفية أو اعتماد على خدمة مدفوعة؟** لا، صفر تكاليف مخفية أو بطاقات دفع.
6. **هل يستطيع المالك تشغيل النظام دون دفع أي مبلغ؟** نعم، بالكامل.

---

## Status reconciliation — 2026-12-26

For the current cross-plan implementation state, verified code evidence, CI boundaries, and remaining release gates, see [IMPLEMENTATION_STATUS_2026-12-26.md](IMPLEMENTATION_STATUS_2026-12-26.md). This status addendum supersedes older baseline/status statements in this document where they conflict; it does not mark the plan complete or certify production readiness.
