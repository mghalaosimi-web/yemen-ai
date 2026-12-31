"""Fail-closed client for the separately hosted cyber execution worker."""
from __future__ import annotations

import os

import httpx


class CyberExecutorUnavailable(RuntimeError):
    pass


def run_offline_scenario(*, scenario_id: str, actor_id: str) -> dict:
    base_url = os.getenv("CYBER_EXECUTOR_URL", "").strip().rstrip("/")
    token = os.getenv("CYBER_EXECUTOR_TOKEN", "").strip()
    if not base_url or not token:
        raise CyberExecutorUnavailable(
            "The isolated cyber executor is not configured; no command was run."
        )

    try:
        response = httpx.post(
            f"{base_url}/v1/jobs",
            json={"scenario_id": scenario_id, "actor_id": actor_id},
            headers={"Authorization": f"Bearer {token}"},
            timeout=httpx.Timeout(180.0, connect=3.0),
        )
        response.raise_for_status()
        payload = response.json()
    except httpx.TimeoutException as exc:
        raise TimeoutError("The isolated executor timed out; check its job status before retrying.") from exc
    except httpx.HTTPError as exc:
        raise CyberExecutorUnavailable("The isolated executor could not accept the job.") from exc

    if (
        not isinstance(payload, dict)
        or payload.get("scenario_id") != scenario_id
        or payload.get("status") not in {"completed", "timed_out", "worker_misconfigured", "failed"}
        or not isinstance(payload.get("evidence_report"), dict)
        or not isinstance(payload.get("commands"), list)
    ):
        raise CyberExecutorUnavailable("The executor returned an invalid or incomplete result.")
    return payload


def run_isolated_lab_scenario(*, scenario_id: str, actor_id: str) -> dict:
    """Submit only a product-owned scenario ID; callers cannot provide a target."""
    target_by_scenario = {
        "juice_shop_guided_sqli": "lab:juice-shop-01",
        "juice_shop_rest_security_audit": "lab:juice-shop-01",
        "webgoat_lab_readiness": "lab:webgoat-01",
        "webgoat_lesson_catalog_probe": "lab:webgoat-01",
    }
    expected_target = target_by_scenario.get(scenario_id)
    if expected_target is None:
        raise ValueError("The requested isolated lab scenario is not allowlisted.")
    base_url = os.getenv("CYBER_EXECUTOR_URL", "").strip().rstrip("/")
    token = os.getenv("CYBER_EXECUTOR_TOKEN", "").strip()
    if not base_url or not token:
        raise CyberExecutorUnavailable(
            "The isolated cyber executor is not configured; no command was run."
        )

    try:
        response = httpx.post(
            f"{base_url}/v1/labs/jobs",
            json={"scenario_id": scenario_id, "actor_id": actor_id},
            headers={"Authorization": f"Bearer {token}"},
            timeout=httpx.Timeout(150.0, connect=3.0),
        )
        response.raise_for_status()
        payload = response.json()
    except httpx.TimeoutException as exc:
        raise TimeoutError("The isolated lab timed out; inspect its state before retrying.") from exc
    except httpx.HTTPError as exc:
        raise CyberExecutorUnavailable("The isolated lab executor could not accept the job.") from exc

    if (
        not isinstance(payload, dict)
        or payload.get("scenario_id") != scenario_id
        or payload.get("target_id") != expected_target
        or payload.get("status") not in {"completed", "timed_out", "failed"}
        or not isinstance(payload.get("evidence_report"), dict)
        or not isinstance(payload.get("commands"), list)
    ):
        raise CyberExecutorUnavailable("The isolated lab returned an invalid or incomplete result.")
    return payload
