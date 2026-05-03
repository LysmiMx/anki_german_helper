NOTE_TYPE_NAME = "GermanAnkiHelperBasic"
NOTE_FIELDS = ["StableID", "Front", "Back", "Source", "Tags"]


async def ensure_note_type(client) -> str:
    try:
        models = await client.model_names()
        if NOTE_TYPE_NAME in models:
            return "exists"
        await client.create_model(
            model_name=NOTE_TYPE_NAME,
            fields=NOTE_FIELDS,
            templates=[{"Name": "Card 1", "Front": "{{Front}}", "Back": "{{FrontSide}}<hr id=answer>{{Back}}"}],
        )
        return "created"
    except ConnectionError:
        return "anki_connect_unavailable"
