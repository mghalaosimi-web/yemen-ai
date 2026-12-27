import json
from datetime import date

from scripts.pip_audit_gate import evaluate_audit


def _report(dependencies):
    return json.dumps({"dependencies": dependencies})


def test_only_unfixed_pillow_imagemath_advisory_has_temporary_exception():
    report = _report(
        [
            {
                "name": "pillow",
                "version": "13.0.0",
                "vulns": [
                    {
                        "id": "GHSA-rr9w-vmjp-9cg9",
                        "fix_versions": [],
                    }
                ],
            }
        ]
    )

    status, message = evaluate_audit(1, report, date(2026, 12, 26))

    assert status == 0
    assert "TEMPORARY SECURITY EXCEPTION" in message


def test_any_additional_dependency_vulnerability_remains_blocking():
    report = _report(
        [
            {
                "name": "pillow",
                "version": "13.0.0",
                "vulns": [{"id": "GHSA-rr9w-vmjp-9cg9", "fix_versions": []}],
            },
            {
                "name": "example",
                "version": "1.0.0",
                "vulns": [{"id": "GHSA-example", "fix_versions": ["1.0.1"]}],
            },
        ]
    )

    status, message = evaluate_audit(1, report, date(2026, 12, 26))

    assert status == 1
    assert "example 1.0.0" in message


def test_pillow_exception_fails_for_different_version_or_fixed_release():
    wrong_version = _report(
        [
            {
                "name": "pillow",
                "version": "12.0.0",
                "vulns": [{"id": "GHSA-rr9w-vmjp-9cg9", "fix_versions": []}],
            }
        ]
    )
    fixed_available = _report(
        [
            {
                "name": "pillow",
                "version": "13.0.0",
                "vulns": [{"id": "GHSA-rr9w-vmjp-9cg9", "fix_versions": ["13.1.0"]}],
            }
        ]
    )

    assert evaluate_audit(1, wrong_version, date(2026, 12, 26))[0] == 1
    assert evaluate_audit(1, fixed_available, date(2026, 12, 26))[0] == 1


def test_pillow_exception_expires_and_audit_execution_errors_fail():
    report = _report(
        [
            {
                "name": "pillow",
                "version": "13.0.0",
                "vulns": [{"id": "GHSA-rr9w-vmjp-9cg9", "fix_versions": []}],
            }
        ]
    )

    assert evaluate_audit(1, report, date(2027, 1, 10))[0] == 1
    assert evaluate_audit(2, "", date(2026, 12, 26))[0] == 2


def test_clean_dependency_audit_passes():
    assert evaluate_audit(0, '{"dependencies": []}', date(2026, 12, 26))[0] == 0


def test_pillow_exception_is_disabled_if_runtime_code_references_imagemath(tmp_path):
    from scripts.pip_audit_gate import find_imagemath_usage

    (tmp_path / "app").mkdir()
    (tmp_path / "backend").mkdir()
    (tmp_path / "app" / "image_ops.py").write_text(
        "from PIL import ImageMath\\n", encoding="utf-8"
    )

    assert find_imagemath_usage(tmp_path) == ["app/image_ops.py"]
