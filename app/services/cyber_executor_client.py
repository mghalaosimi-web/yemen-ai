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
            timeout=httpx.Timeout(90.0, connect=3.0),
        )
        response.raise_for_status()
        payload = response.json()
    except httpx.TimeoutException as exc:
        raise TimeoutError("The isolated executor timed out; check its job status before retrying.") from exc
    except httpx.HTTPError as exc:
        raise CyberExecutorUnavailable("The isolated executor could not accept the job.") from exc

    if not isinstance(payload, dict) or payload.get("status") != "completed":
        raise CyberExecutorUnavailable("The executor returned an invalid or incomplete result.")
    return payload
