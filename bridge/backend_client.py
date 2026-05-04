import httpx
from typing import cast

from bridge.config import bridge_settings


class BackendClient:
    def __init__(self):
        self.base_url: str = bridge_settings.backend_url
        self.token: str = bridge_settings.bridge_token
        self._headers: dict[str, str] = {"Authorization": f"Bearer {self.token}"}

    @staticmethod
    def _safe_json(resp: httpx.Response, context: str) -> dict[str, object]:
        try:
            return cast(dict[str, object], resp.json())
        except ValueError as exc:
            raise RuntimeError(
                f"{context} failed: invalid JSON response (HTTP {resp.status_code}) — {resp.text[:200]}"
            ) from exc

    async def report_readiness(self, readiness: dict[str, object]) -> dict[str, object]:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.base_url}/api/v1/bridge/readiness",
                json=readiness,
                headers=self._headers,
            )
        if resp.status_code != 200:
            raise RuntimeError(f"report_readiness failed: HTTP {resp.status_code} — {resp.text[:200]}")
        return self._safe_json(resp, "report_readiness")

    async def claim_records(self, bridge_id: str, max_records: int = 10) -> list[dict[str, object]]:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.base_url}/api/v1/bridge/claims",
                json={"bridge_id": bridge_id, "max_records": max_records},
                headers=self._headers,
            )
        if resp.status_code != 200:
            raise RuntimeError(f"claim_records failed: HTTP {resp.status_code} — {resp.text[:200]}")
        payload = self._safe_json(resp, "claim_records")
        records = payload.get("records", [])
        if not isinstance(records, list):
            raise RuntimeError(f"claim_records failed: expected records list, got {type(records).__name__}")
        return cast(list[dict[str, object]], records)

    async def report_result(
        self,
        delivery_id: str,
        outcome: str,
        stable_id: str,
        error: str | None = None,
    ) -> dict[str, object]:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.base_url}/api/v1/bridge/results",
                json={"delivery_id": delivery_id, "outcome": outcome, "stable_id": stable_id, "error": error},
                headers=self._headers,
            )
        if resp.status_code != 200:
            raise RuntimeError(f"report_result failed: HTTP {resp.status_code} — {resp.text[:200]}")
        return self._safe_json(resp, "report_result")
