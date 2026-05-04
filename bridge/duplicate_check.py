async def check_duplicate(client, stable_id: str, deck: str | None = None) -> bool:
    query = f'StableID:"{stable_id}"'
    if deck:
        query = f'deck:"{deck}" {query}'
    notes = await client.find_notes(query)
    return len(notes) > 0
