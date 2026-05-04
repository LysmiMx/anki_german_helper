from bridge.duplicate_check import check_duplicate
from bridge.note_type_setup import NOTE_TYPE_NAME


async def import_card(client, card: dict, target_deck: str) -> dict:
    stable_id = card["stable_id"]
    if await check_duplicate(client, stable_id, deck=target_deck):
        return {"outcome": "duplicate_skipped", "stable_id": stable_id}

    await client.add_note(
        deck_name=target_deck,
        model_name=NOTE_TYPE_NAME,
        fields={
            "StableID": stable_id,
            "Front": card["front"],
            "Back": card["back"],
            "Source": card.get("source", ""),
            "Tags": " ".join(card.get("tags", [])),
        },
        tags=card.get("tags", []),
    )
    return {"outcome": "imported", "stable_id": stable_id}
