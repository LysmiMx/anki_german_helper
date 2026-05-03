from unittest.mock import patch

import pytest


@pytest.mark.asyncio
async def test_unavailable_anki_connect_not_ready() -> None:
    from bridge.anki_connect_client import AnkiConnectClient
    from bridge.readiness import check_readiness

    client = AnkiConnectClient(url="http://localhost:9999")

    with patch.object(client, "deck_names", side_effect=ConnectionError("AnkiConnect is not reachable")):
        result = await check_readiness(client, "Deutsch::Test")

    assert result["ready"] is False
    assert result["anki_connect"] == "unreachable"


@pytest.mark.asyncio
async def test_first_import_calls_add_note_second_is_duplicate() -> None:
    from bridge.anki_connect_client import AnkiConnectClient
    from bridge.importer import import_card

    client = AnkiConnectClient()
    card = {
        "stable_id": "de_verb_rektion_warten_auf_akk",
        "front": "warten ___ + welcher Kasus?",
        "back": "warten auf + Akkusativ",
        "source": "test",
        "tags": ["german"],
    }

    with patch.object(client, "find_notes", return_value=[]) as mock_find, patch.object(
        client, "add_note", return_value=12345
    ) as mock_add:
        result1 = await import_card(client, card, "Deutsch::Test")

    assert result1["outcome"] == "imported"
    mock_find.assert_called_once()
    mock_add.assert_called_once()

    with patch.object(client, "find_notes", return_value=[12345]) as mock_find, patch.object(
        client, "add_note", return_value=None
    ) as mock_add:
        result2 = await import_card(client, card, "Deutsch::Test")

    assert result2["outcome"] == "duplicate_skipped"
    mock_find.assert_called_once()
    mock_add.assert_not_called()
