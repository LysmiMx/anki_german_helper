"""
bridge_app/main.py — Entry point for the standalone Windows Bridge executable.

Responsibilities:
  1. Set up logging (file + GUI queue handler).
  2. Show first-run wizard if config is missing.
  3. Launch the StatusWindow (tkinter main loop on main thread).
  4. Run the poll loop on a background asyncio thread.
  5. Expose only outbound HTTP connections — no local server is started.
"""
from __future__ import annotations

import asyncio
import logging
import queue
import threading
import time
from datetime import datetime
from typing import Any

from bridge_app.config_manager import is_first_run, load_config, save_config
from bridge_app.gui import SetupWizard, StatusWindow, start_tray_icon
from bridge_app.logger_setup import setup_logging

# Import bridge logic (shared package)
from bridge.anki_connect_client import AnkiConnectClient
from bridge.backend_client import BackendClient
from bridge.importer import import_card
from bridge.readiness import check_readiness

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Queue handler — feeds log records to the GUI log panel
# ---------------------------------------------------------------------------

_log_queue: queue.Queue = queue.Queue(maxsize=2000)


class _QueueHandler(logging.Handler):
    def __init__(self, q: queue.Queue):
        super().__init__()
        self._q = q

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._q.put_nowait(record)
        except queue.Full:
            pass


# ---------------------------------------------------------------------------
# Poll loop (runs in a background thread with its own asyncio event loop)
# ---------------------------------------------------------------------------

class _BridgeRunner:
    def __init__(self):
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._cfg: dict[str, Any] = {}
        self._cards_imported: int = 0
        self._status_window: StatusWindow | None = None

    def set_status_window(self, sw: StatusWindow):
        self._status_window = sw

    def start(self, cfg: dict[str, Any]):
        if self._thread and self._thread.is_alive():
            return
        self._cfg = cfg
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name="bridge-poll")
        self._thread.start()
        logger.info("Bridge started. Backend: %s  Deck: %s", cfg.get("backend_url"), cfg.get("target_deck"))

    def stop(self):
        self._stop_event.set()
        logger.info("Bridge stop requested.")

    def _run(self):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(self._poll_loop())
        except Exception as exc:
            logger.error("Bridge runner crashed: %s", exc, exc_info=True)
        finally:
            loop.close()

    async def _poll_loop(self):
        cfg = self._cfg
        backend_url = cfg.get("backend_url", "").rstrip("/")
        bridge_token = cfg.get("bridge_token", "")
        anki_url = cfg.get("anki_connect_url", "http://localhost:8765")
        target_deck = cfg.get("target_deck", "Deutsch::Aktiver_Wortschatz")
        poll_interval = int(cfg.get("poll_interval_seconds", 30))
        bridge_id = cfg.get("bridge_id", "recipient-bridge")

        # Patch bridge.config so existing bridge modules pick up our values
        import bridge.config as bridge_cfg_module  # noqa: PLC0415
        s = bridge_cfg_module.bridge_settings
        s.backend_url = backend_url
        s.bridge_token = bridge_token
        s.anki_connect_url = anki_url
        s.target_deck = target_deck
        s.poll_interval_seconds = poll_interval
        s.bridge_id = bridge_id

        anki = AnkiConnectClient(url=anki_url)
        backend = BackendClient()

        logger.info("Poll loop started (interval=%ds)", poll_interval)

        while not self._stop_event.is_set():
            try:
                readiness = await check_readiness(anki, target_deck)
                await backend.report_readiness({**readiness, "bridge_id": bridge_id})

                if not readiness.get("ready"):
                    reasons = []
                    if readiness.get("anki_connect") == "unreachable":
                        reasons.append("Anki is not running or AnkiConnect is unavailable")
                    if readiness.get("note_type") == "anki_connect_unavailable":
                        reasons.append("Note type check failed")
                    msg = "; ".join(reasons) if reasons else "Bridge not ready"
                    logger.warning("Not ready: %s", msg)
                else:
                    records = await backend.claim_records(bridge_id)
                    for record in records:
                        try:
                            result = await import_card(anki, record, target_deck)
                            await backend.report_result(
                                delivery_id=record["delivery_id"],
                                outcome=result["outcome"],
                                stable_id=record["stable_id"],
                            )
                            if result["outcome"] == "imported":
                                self._cards_imported += 1
                                logger.info("Imported card stable_id=%s", record["stable_id"])
                            elif result["outcome"] == "duplicate_skipped":
                                logger.info("Skipped duplicate stable_id=%s", record["stable_id"])
                        except Exception as exc:
                            logger.error(
                                "Failed to import card delivery_id=%s: %s",
                                record.get("delivery_id"), exc,
                            )
                            await backend.report_result(
                                delivery_id=record["delivery_id"],
                                outcome="failed",
                                stable_id=record["stable_id"],
                                error=str(exc),
                            )

                    if self._status_window:
                        ts = datetime.now().strftime("%H:%M:%S")
                        sw = self._status_window
                        sw.root.after(0, sw.update_last_sync, ts, self._cards_imported)

            except ConnectionError as exc:
                logger.error("AnkiConnect unreachable: %s", exc)
            except Exception as exc:
                logger.error("Poll loop error: %s", exc, exc_info=True)

            # Interruptible sleep
            for _ in range(poll_interval * 2):
                if self._stop_event.is_set():
                    break
                await asyncio.sleep(0.5)

        logger.info("Poll loop stopped.")


# ---------------------------------------------------------------------------
# Application entry point
# ---------------------------------------------------------------------------

def main():
    # 1. Set up logging
    setup_logging()
    qh = _QueueHandler(_log_queue)
    qh.setLevel(logging.DEBUG)
    logging.getLogger().addHandler(qh)

    logger.info("German Anki Helper Bridge starting.")

    runner = _BridgeRunner()

    # 2. Build status window first (so we have a parent Tk root)
    import tkinter as tk
    root_holder: list[StatusWindow] = []

    def _start_bridge(cfg):
        runner.start(cfg)

    def _stop_bridge():
        runner.stop()

    def _config_changed(cfg):
        # Live-update bridge settings if already running
        runner._cfg = cfg
        logger.info("Config updated. Restart Bridge to apply changes.")

    sw = StatusWindow(
        on_start_bridge=_start_bridge,
        on_stop_bridge=_stop_bridge,
        on_config_change=_config_changed,
        log_queue=_log_queue,
    )
    runner.set_status_window(sw)
    root_holder.append(sw)

    # 3. First-run wizard (shown before main loop so it's modal)
    if is_first_run():
        wizard_done = threading.Event()

        def _on_wizard_save(cfg):
            save_config(cfg)
            wizard_done.set()

        def _show_wizard():
            wiz = SetupWizard(sw.root, on_save=_on_wizard_save)
            sw.root.wait_window(wiz)

        sw.root.after(100, _show_wizard)

    # 4. Optional tray icon
    def _show_window():
        sw.root.deiconify()
        sw.root.lift()

    def _quit_app():
        runner.stop()
        sw.root.quit()

    start_tray_icon(sw.root, on_show=_show_window, on_quit=_quit_app)

    # 5. tkinter main loop (blocks until window closed)
    sw.run()
    runner.stop()
    logger.info("Bridge application exited.")


if __name__ == "__main__":
    main()
