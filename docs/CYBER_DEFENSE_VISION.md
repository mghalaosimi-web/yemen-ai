# Yemen AI Cyber Defense — Vision

## Product definition
Yemen AI Cyber Defense is a bilingual learning, analysis, defensive operations, and authorized cyber-range capability embedded in Yemen AI. It extends the existing cybersecurity portal; it is not a replacement application.

## Four pillars
- **LEARN:** structured curricula, mentor, quizzes, progress and internal completion records.
- **ANALYZE:** code, dependency, configuration, log, network-capture and digital-evidence analysis.
- **DEFEND:** threat intelligence, detection engineering, SOC workflows and incident response.
- **PRACTICE:** repeatable, isolated labs with real tool execution and measured outcomes.

## Existing foundation (verified from main at b36fcbb)
The repository already contains `app/api/cybersecurity.py`, `app/services/cyber_tools.py`, `app/static/cybersecurity.html`, cybersecurity database tables in `app/data/database.py`, and `tests/test_cybersecurity_portal.py`. Existing implemented tools include HTTP header auditing, log analysis, JWT inspection, password evaluation and live CVE/ATT&CK context retrieval. Academy modules, lab challenge records, notes, knowledge items, subscriptions and user progress are persisted.

These capabilities must be reused and tested rather than duplicated. Existing lab records are challenge/progress data; they are not evidence of an isolated execution runtime.

## Product principles
1. Real outputs only: distinguish static analysis, AI interpretation, external-source retrieval and executed tests.
2. Safe by construction: all active execution happens in a separately hosted, disposable and policy-controlled range.
3. Least privilege: read-only repository integration by default; no implicit target authorization.
4. Evidence and provenance: timestamps, tool/version, scope, source, command/test identifier and raw output references accompany results.
5. Bilingual and accessible: Arabic/English, RTL/LTR and WCAG 2.2 AA.
6. Cost transparency: open-source-first; no paid service, card or deployment without explicit owner approval.

## Non-goals
- No unrestricted shell on the production web process.
- No arbitrary public-target scanning or implicit authorization from connecting a GitHub repository.
- No claim that a clean scan proves a system is vulnerability-free.
- No fabricated scan results or fake lab completion.
