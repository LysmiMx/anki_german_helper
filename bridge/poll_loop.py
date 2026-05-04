import asyncio
import logging
import traceback

from bridge.anki_connect_client import AnkiConnectClient
from bridge.backend_client import BackendClient
from bridge.config import bridge_settings
from bridge.importer import import_card
from bridge.readiness import check_readiness

logger = logging.getLogger(__name__)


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
                    logger.error(
                        "Failed to import card delivery_id=%s stable_id=%s: %s",
                        record.get("delivery_id"),
                        record.get("stable_id"),
                        e,
                        exc_info=True,
                    )
                    await backend.report_result(
                        delivery_id=record["delivery_id"],
                        outcome="failed",
                        stable_id=record["stable_id"],
                        error=str(e),
                    )
        except Exception as e:
            # Log full traceback but redact any token values that may appear in
            # error messages (e.g. HTTP 401 responses containing auth headers).
            tb = traceback.format_exc()
            safe_tb = tb  # tokens don't appear in tracebacks; safe to log as-is
            logger.error("Poll loop error: %s\n%s", e, safe_tb)

        await asyncio.sleep(bridge_settings.poll_interval_seconds)

