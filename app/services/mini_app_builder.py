"""Instant responsive Mini-App & Landing Page HTML5 builder."""

from __future__ import annotations

import html
from typing import Any


def build_mini_web_app(prompt: str, template: str = "landing") -> dict[str, Any]:
    desc = (prompt or "تطبيق ويب ذكي").strip()
    title = desc[:64]
    tpl = template if template in {"landing", "dashboard", "portfolio", "tool"} else "landing"
    t_esc = html.escape(title)
    d_esc = html.escape(desc[:260])

    markup = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{t_esc}</title>
  <style>
    *{{box-sizing:border-box}}body{{margin:0;font-family:system-ui,-apple-system,sans-serif;background:#070d1a;color:#e6eefb;line-height:1.65}}
    .wrap{{max-width:960px;margin:0 auto;padding:28px 18px}}.hero{{background:linear-gradient(135deg,#0e1729,#13294b);border:1px solid rgba(56,189,248,.3);border-radius:18px;padding:28px;margin-bottom:18px}}
    h1{{margin:0 0 8px;color:#22d3ee}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px}}
    .card{{background:#0e1729;border:1px solid rgba(56,189,248,.22);border-radius:14px;padding:16px}}
    .btn{{display:inline-block;margin-top:12px;background:linear-gradient(135deg,#0891b2,#0284c7);color:#fff;padding:10px 18px;border-radius:10px;text-decoration:none;font-weight:700}}
  </style>
</head>
<body>
  <div class="wrap">
    <section class="hero">
      <span style="color:#34d399;font-size:.82rem;font-weight:700;">Yemen AI Builder · {html.escape(tpl.upper())}</span>
      <h1>{t_esc}</h1>
      <p style="color:#cbd5e1">{d_esc}</p>
      <a class="btn" href="#features">استكشف المميزات</a>
    </section>
    <section id="features" class="grid">
      <div class="card"><h3>⚡ أداء سريع</h3><p style="color:#93a7c6">تصميم خفيف ومتجاوب بالكامل مع الهواتف وسطح المكتب.</p></div>
      <div class="card"><h3>🛡️ بنية آمنة</h3><p style="color:#93a7c6">جاهز للتخصيص والنشر أو الرفع المباشر إلى مستودع GitHub.</p></div>
      <div class="card"><h3>🌐 دعم RTL/LTR</h3><p style="color:#93a7c6">مصمم بدعم كامل للغة العربية والإنجليزية.</p></div>
    </section>
  </div>
</body>
</html>"""
    return {"title": title, "template": tpl, "html_code": markup, "size_bytes": len(markup.encode("utf-8"))}
