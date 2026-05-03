from bridge.anki_connect_client import AnkiConnectClient
from bridge.note_type_setup import ensure_note_type


async def check_readiness(client: AnkiConnectClient, target_deck: str) -> dict:
    result = {
        "anki_connect": "unreachable",
        "note_type": "unknown",
        "deck": "unknown",
        "ready": False,
    }
    try:
        decks = await client.deck_names()
        result["anki_connect"] = "reachable"

        result["note_type"] = await ensure_note_type(client)

        if target_deck in decks:
            result["deck"] = "exists"
        else:
            await client.create_deck(target_deck)
            result["deck"] = "created"

        result["ready"] = result["note_type"] in {"exists", "created"}
    except ConnectionError as exc:
        result["error"] = str(exc)
    return result
