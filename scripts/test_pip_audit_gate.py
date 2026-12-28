# ruff: noqa: S101 -- pytest assertions are the test contract
"""Focused regression tests for the dependency audit gate."""

from datetime import date
import json

from pip_audit_gate import AUDIT_PROFILES, EXCEPTION_EXPIRES, evaluate_audit


def _pillow_report(*, version="13.0.0", advisory="GHSA-rr9w-vmjp-9cg9", fixes=None):
    return json.dumps(
        {
            "dependencies": [
                {
                    "name": "Pillow",
                    "version": version,
                    "vulns": [
                        {
                            "id": advisory,
                            "fix_versions": fixes or [],
                        }
                    ],
                }
            ]
        }
    )


def test_successful_audit_is_accepted():
    assert evaluate_audit(0, "", date(2026, 12, 28)) == (
        0,
        "Dependency audit passed.",
    )


def test_invalid_audit_output_fails_closed():
    status, message = evaluate_audit(1, "not-json", date(2026, 12, 28))
    assert status == 1
    assert "valid JSON" in message


def test_only_the_exact_unfixed_pillow_advisory_is_temporarily_allowed():
    status, message = evaluate_audit(
        1, _pillow_report(), date(2026, 12, 28)
    )
    assert status == 0
    assert "TEMPORARY SECURITY EXCEPTION" in message


def test_pillow_exception_does_not_allow_other_versions_or_fixed_advisories():
    for report in (
        _pillow_report(version="12.0.0"),
        _pillow_report(fixes=["13.0.1"]),
        _pillow_report(advisory="GHSA-not-the-allowlisted-advisory"),
    ):
        assert evaluate_audit(1, report, date(2026, 12, 28))[0] == 1


def test_pillow_exception_expires_on_the_declared_date():
    status, message = evaluate_audit(
        1, _pillow_report(), EXCEPTION_EXPIRES
    )
    assert status == 1
    assert "expired" in message


def test_every_optional_profile_is_included_and_audited_separately():
    assert AUDIT_PROFILES == (
        ("runtime + E2E", ("requirements.txt", "requirements-e2e.txt")),
        ("automation tools", ("requirements-tools-automation.txt",)),
        ("geospatial tools", ("requirements-tools-geospatial.txt",)),
        ("media tools", ("requirements-tools-media.txt",)),
    )
