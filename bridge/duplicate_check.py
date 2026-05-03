async def check_duplicate(client, stable_id: str) -> bool:
    notes = await client.find_notes(f'StableID:"{stable_id}"')
    return len(notes) > 0
