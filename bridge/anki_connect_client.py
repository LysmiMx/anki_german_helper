from typing import Any

import httpx


class AnkiConnectClient:
    def __init__(self, url: str = "http://localhost:8765") -> None:
        self.url = url

    async def invoke(self, action: str, **params) -> Any:
        payload = {"action": action, "version": 6, "params": params}
        async with httpx.AsyncClient(timeout=5.0) as client:
            try:
                response = await client.post(self.url, json=payload)
                response.raise_for_status()
                data = response.json()
                if data.get("error"):
                    raise ValueError(f"AnkiConnect error: {data['error']}")
                return data["result"]
            except httpx.ConnectError as exc:
                raise ConnectionError("AnkiConnect is not reachable") from exc
            except httpx.TimeoutException as exc:
                raise ConnectionError("AnkiConnect timed out") from exc

    async def find_notes(self, query: str) -> list[int]:
        return await self.invoke("findNotes", query=query)

    async def add_note(self, deck_name: str, model_name: str, fields: dict, tags: list[str]) -> int:
        return await self.invoke(
            "addNote",
            note={"deckName": deck_name, "modelName": model_name, "fields": fields, "tags": tags},
        )

    async def model_names(self) -> list[str]:
        return await self.invoke("modelNames")

    async def deck_names(self) -> list[str]:
        return await self.invoke("deckNames")

    async def create_deck(self, deck_name: str) -> int:
        return await self.invoke("createDeck", deck=deck_name)

    async def create_model(self, model_name: str, fields: list[str], templates: list[dict]) -> dict:
        return await self.invoke("createModel", modelName=model_name, inOrderFields=fields, cardTemplates=templates)
