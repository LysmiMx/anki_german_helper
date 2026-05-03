import asyncio

from bridge.anki_connect_client import AnkiConnectClient
from bridge.backend_client import BackendClient
from bridge.config import bridge_settings
from bridge.importer import import_card
from bridge.readiness import check_readiness


async def run_poll_loop():
    backend = BackendClient()
    anki = AnkiConnectClient(url=bridge_settings.anki_connect_url)

    while True:
        try:
            readiness = await check_readiness(anki, bridge_settings.target_deck)
            await backend.report_readiness({**readiness, "bridge_id": bridge_settings.bridge_id})

            if not readiness.get("ready"):
                await asyncio.sleep(bridge_settings.poll_interval_seconds)
                continue

            records = await backend.claim_records(bridge_settings.bridge_id)

            for record in records:
                try:
                    result = await import_card(anki, record, bridge_settings.target_deck)
                    await backend.report_result(
                        delivery_id=record["delivery_id"],
                        outcome=result["outcome"],
                        stable_id=record["stable_id"],
                    )
                except Exception as e:
                    await backend.report_result(
                        delivery_id=record["delivery_id"],
                        outcome="failed",
                        stable_id=record["stable_id"],
                        error=str(e),
                    )
        except Exception:
            pass

        await asyncio.sleep(bridge_settings.poll_interval_seconds)
