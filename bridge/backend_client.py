import httpx

from bridge.config import bridge_settings


class BackendClient:
    def __init__(self):
        self.base_url = bridge_settings.backend_url
        self.token = bridge_settings.bridge_token
        self._headers = {"Authorization": f"Bearer {self.token}"}

    async def report_readiness(self, readiness: dict) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.base_url}/api/v1/bridge/readiness",
                json=readiness,
                headers=self._headers,
            )
            return resp.json()

    async def claim_records(self, bridge_id: str, max_records: int = 10) -> list[dict]:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.base_url}/api/v1/bridge/claims",
                json={"bridge_id": bridge_id, "max_records": max_records},
                headers=self._headers,
            )
            return resp.json().get("records", [])

    async def report_result(
        self,
        delivery_id: str,
        outcome: str,
        stable_id: str,
        error: str | None = None,
    ) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.base_url}/api/v1/bridge/results",
                json={"delivery_id": delivery_id, "outcome": outcome, "stable_id": stable_id, "error": error},
                headers=self._headers,
            )
            return resp.json()
