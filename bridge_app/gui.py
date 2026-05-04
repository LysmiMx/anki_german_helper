"""
gui.py — tkinter-based UI for German Anki Helper Bridge.

Provides:
  - SetupWizard: first-run dialog to enter backend URL, token, deck, interval.
  - StatusWindow: main operational window showing status, logs, self-test, settings.
  - SystemTrayIcon: minimal Windows tray icon (pystray if available, else none).
"""
from __future__ import annotations

import logging
import queue
import sys
import threading
import tkinter as tk
import tkinter.scrolledtext as scrolledtext
from tkinter import messagebox, ttk
from typing import Callable

from bridge_app.autostart import disable_autostart, enable_autostart, is_autostart_enabled
from bridge_app.config_manager import CONFIG_PATH, load_config, save_config
from bridge_app.self_test import run_all_tests

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Colours / theme
# ---------------------------------------------------------------------------
BG = "#1e1e2e"
FG = "#cdd6f4"
ACCENT = "#89b4fa"
SUCCESS = "#a6e3a1"
ERROR = "#f38ba8"
WARN = "#fab387"
ENTRY_BG = "#313244"
FONT_MONO = ("Consolas", 9)
FONT_NORMAL = ("Segoe UI", 10)
FONT_TITLE = ("Segoe UI", 13, "bold")


def _apply_dark(widget):
    """Recursively apply dark theme to a widget tree."""
    try:
        widget.configure(bg=BG, fg=FG)
    except tk.TclError:
        pass
    for child in widget.winfo_children():
        _apply_dark(child)


# ---------------------------------------------------------------------------
# Setup Wizard
# ---------------------------------------------------------------------------

class SetupWizard(tk.Toplevel):
    """Modal dialog shown on first run to collect backend URL and token."""

    def __init__(self, parent: tk.Tk, on_save: Callable[[dict], None]):
        super().__init__(parent)
        self.on_save = on_save
        self.result: dict | None = None

        self.title("German Anki Helper — Bridge Setup")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self._cancel)

        cfg = load_config()
        self._build(cfg)
        self._center(parent)

    def _build(self, cfg: dict):
        pad = {"padx": 16, "pady": 6}

        tk.Label(self, text="Bridge Setup", font=FONT_TITLE, bg=BG, fg=ACCENT).grid(
            row=0, column=0, columnspan=2, pady=(20, 10)
        )

        fields = [
            ("Backend URL", "backend_url", False,
             "e.g. https://anki.example.com"),
            ("Bridge Token", "bridge_token", True,
             "Token provided by the card sender"),
            ("Target Deck", "target_deck", False,
             "Deck name in Anki (will be created if missing)"),
            ("Poll Interval (seconds)", "poll_interval_seconds", False,
             "How often to check for new cards (min 10)"),
        ]

        self._vars: dict[str, tk.StringVar] = {}
        for i, (label, key, secret, hint) in enumerate(fields, start=1):
            tk.Label(self, text=label, font=FONT_NORMAL, bg=BG, fg=FG, anchor="w").grid(
                row=i * 2 - 1, column=0, columnspan=2, sticky="w", **pad
            )
            var = tk.StringVar(value=str(cfg.get(key, "")))
            self._vars[key] = var
            show = "*" if secret else ""
            entry = tk.Entry(
                self, textvariable=var, show=show,
                font=FONT_NORMAL, bg=ENTRY_BG, fg=FG,
                insertbackground=FG, relief="flat", width=48,
            )
            entry.grid(row=i * 2, column=0, columnspan=2, sticky="ew", **pad)
            tk.Label(self, text=hint, font=("Segoe UI", 8), bg=BG, fg="#6c7086").grid(
                row=i * 2, column=0, columnspan=2, sticky="w", padx=16
            )

        # Buttons
        btn_frame = tk.Frame(self, bg=BG)
        btn_frame.grid(row=20, column=0, columnspan=2, pady=16)
        tk.Button(
            btn_frame, text="Save & Test", command=self._save,
            bg=ACCENT, fg="#1e1e2e", font=FONT_NORMAL, relief="flat",
            padx=12, pady=6, cursor="hand2",
        ).pack(side="left", padx=8)
        tk.Button(
            btn_frame, text="Cancel", command=self._cancel,
            bg=ENTRY_BG, fg=FG, font=FONT_NORMAL, relief="flat",
            padx=12, pady=6, cursor="hand2",
        ).pack(side="left", padx=8)

    def _center(self, parent):
        self.update_idletasks()
        pw, ph = parent.winfo_width(), parent.winfo_height()
        px, py = parent.winfo_rootx(), parent.winfo_rooty()
        w, h = self.winfo_width(), self.winfo_height()
        x = px + (pw - w) // 2
        y = py + (ph - h) // 2
        self.geometry(f"+{x}+{y}")

    def _save(self):
        cfg = load_config()
        cfg["backend_url"] = self._vars["backend_url"].get().strip().rstrip("/")
        cfg["bridge_token"] = self._vars["bridge_token"].get().strip()
        cfg["target_deck"] = self._vars["target_deck"].get().strip()
        try:
            interval = int(self._vars["poll_interval_seconds"].get())
            cfg["poll_interval_seconds"] = max(10, interval)
        except ValueError:
            cfg["poll_interval_seconds"] = 30

        if not cfg["backend_url"]:
            messagebox.showerror("Missing field", "Backend URL is required.", parent=self)
            return
        if not cfg["bridge_token"]:
            messagebox.showerror("Missing field", "Bridge Token is required.", parent=self)
            return

        save_config(cfg)
        self.result = cfg
        self.on_save(cfg)
        self.destroy()

    def _cancel(self):
        self.destroy()


# ---------------------------------------------------------------------------
# Self-test panel (embedded in StatusWindow)
# ---------------------------------------------------------------------------

class SelfTestPanel(tk.Frame):
    def __init__(self, parent, cfg_getter: Callable[[], dict], **kwargs):
        super().__init__(parent, bg=BG, **kwargs)
        self._cfg_getter = cfg_getter
        self._build()

    def _build(self):
        tk.Label(self, text="Connection Tests", font=FONT_TITLE, bg=BG, fg=ACCENT).pack(
            anchor="w", padx=12, pady=(12, 4)
        )

        self._result_frame = tk.Frame(self, bg=BG)
        self._result_frame.pack(fill="x", padx=12)

        tk.Button(
            self, text="Run Tests",
            command=self._run, bg=ACCENT, fg="#1e1e2e",
            font=FONT_NORMAL, relief="flat", padx=10, pady=4, cursor="hand2",
        ).pack(anchor="w", padx=12, pady=8)

        self._status_label = tk.Label(self, text="", font=FONT_NORMAL, bg=BG, fg=FG)
        self._status_label.pack(anchor="w", padx=12)

    def _run(self):
        self._status_label.configure(text="Running tests…", fg=WARN)
        self._clear_results()
        self.after(50, self._do_run)

    def _do_run(self):
        cfg = self._cfg_getter()
        results = run_all_tests(cfg)
        self._clear_results()
        for r in results:
            colour = SUCCESS if r["ok"] else ERROR
            icon = "✓" if r["ok"] else "✗"
            row = tk.Frame(self._result_frame, bg=BG)
            row.pack(fill="x", pady=2)
            tk.Label(row, text=f"{icon} {r['name']}", font=FONT_NORMAL,
                     bg=BG, fg=colour, width=22, anchor="w").pack(side="left")
            tk.Label(row, text=r["message"], font=("Segoe UI", 9),
                     bg=BG, fg=FG, anchor="w", justify="left",
                     wraplength=400).pack(side="left", padx=8)

        all_ok = all(r["ok"] for r in results)
        if all_ok:
            self._status_label.configure(text="All tests passed.", fg=SUCCESS)
        else:
            failed = sum(1 for r in results if not r["ok"])
            self._status_label.configure(
                text=f"{failed} test(s) failed — check details above.", fg=ERROR
            )
        logger.info("Self-test complete: %d/%d passed", sum(r["ok"] for r in results), len(results))

    def _clear_results(self):
        for child in self._result_frame.winfo_children():
            child.destroy()


# ---------------------------------------------------------------------------
# Log viewer (tail of bridge.log)
# ---------------------------------------------------------------------------

class LogPanel(tk.Frame):
    def __init__(self, parent, log_queue: queue.Queue, **kwargs):
        super().__init__(parent, bg=BG, **kwargs)
        self._queue = log_queue
        self._build()
        self._poll()

    def _build(self):
        hdr = tk.Frame(self, bg=BG)
        hdr.pack(fill="x", padx=12, pady=(12, 0))
        tk.Label(hdr, text="Live Log", font=FONT_TITLE, bg=BG, fg=ACCENT).pack(side="left")
        tk.Button(
            hdr, text="Clear", command=self._clear,
            bg=ENTRY_BG, fg=FG, font=("Segoe UI", 9), relief="flat",
            padx=6, pady=2, cursor="hand2",
        ).pack(side="right")

        self._text = scrolledtext.ScrolledText(
            self, font=FONT_MONO, bg="#181825", fg=FG,
            state="disabled", wrap="word", height=14,
        )
        self._text.pack(fill="both", expand=True, padx=12, pady=6)
        self._text.tag_configure("ERROR", foreground=ERROR)
        self._text.tag_configure("WARNING", foreground=WARN)
        self._text.tag_configure("INFO", foreground=FG)

    def _poll(self):
        try:
            while True:
                record: logging.LogRecord = self._queue.get_nowait()
                self._append(record)
        except queue.Empty:
            pass
        self.after(300, self._poll)

    def _append(self, record: logging.LogRecord):
        tag = record.levelname if record.levelname in ("ERROR", "WARNING") else "INFO"
        msg = f"[{record.levelname[0]}] {record.getMessage()}\n"
        self._text.configure(state="normal")
        self._text.insert("end", msg, tag)
        self._text.see("end")
        self._text.configure(state="disabled")

    def _clear(self):
        self._text.configure(state="normal")
        self._text.delete("1.0", "end")
        self._text.configure(state="disabled")


# ---------------------------------------------------------------------------
# Main status window
# ---------------------------------------------------------------------------

class StatusWindow:
    """
    Main application window.

    Parameters
    ----------
    on_start_bridge  : called (cfg) → None when user wants to start polling
    on_stop_bridge   : called () → None when user stops polling
    on_config_change : called (new_cfg) → None after settings save
    log_queue        : Queue fed by a QueueHandler so we can tail logs in-GUI
    """

    def __init__(
        self,
        on_start_bridge: Callable,
        on_stop_bridge: Callable,
        on_config_change: Callable,
        log_queue: queue.Queue,
    ):
        self._on_start = on_start_bridge
        self._on_stop = on_stop_bridge
        self._on_config_change = on_config_change
        self._log_queue = log_queue
        self._running = False

        self.root = tk.Tk()
        self.root.title("German Anki Helper Bridge")
        self.root.configure(bg=BG)
        self.root.geometry("680x600")
        self.root.resizable(True, True)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self._build()
        self._refresh_status()

    # ------------------------------------------------------------------
    # Build

    def _build(self):
        notebook = ttk.Notebook(self.root)
        # Dark-ish style for notebook tabs
        style = ttk.Style()
        style.theme_use("default")
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background=ENTRY_BG, foreground=FG,
                        padding=[12, 6], font=FONT_NORMAL)
        style.map("TNotebook.Tab",
                  background=[("selected", ACCENT)],
                  foreground=[("selected", "#1e1e2e")])

        # --- Status tab ---
        status_tab = tk.Frame(notebook, bg=BG)
        notebook.add(status_tab, text="Status")
        self._build_status_tab(status_tab)

        # --- Tests tab ---
        test_tab = tk.Frame(notebook, bg=BG)
        notebook.add(test_tab, text="Connection Tests")
        self._test_panel = SelfTestPanel(test_tab, cfg_getter=load_config)
        self._test_panel.pack(fill="both", expand=True)

        # --- Log tab ---
        log_tab = tk.Frame(notebook, bg=BG)
        notebook.add(log_tab, text="Log")
        self._log_panel = LogPanel(log_tab, self._log_queue)
        self._log_panel.pack(fill="both", expand=True)

        # --- Settings tab ---
        settings_tab = tk.Frame(notebook, bg=BG)
        notebook.add(settings_tab, text="Settings")
        self._build_settings_tab(settings_tab)

        notebook.pack(fill="both", expand=True, padx=8, pady=8)

    def _build_status_tab(self, parent: tk.Frame):
        tk.Label(parent, text="German Anki Helper Bridge",
                 font=FONT_TITLE, bg=BG, fg=ACCENT).pack(pady=(20, 4))

        self._status_label = tk.Label(
            parent, text="Stopped", font=("Segoe UI", 12), bg=BG, fg=WARN
        )
        self._status_label.pack(pady=4)

        self._cards_label = tk.Label(
            parent, text="Cards imported this session: 0",
            font=FONT_NORMAL, bg=BG, fg=FG
        )
        self._cards_label.pack(pady=2)

        self._last_sync_label = tk.Label(
            parent, text="Last sync: —", font=FONT_NORMAL, bg=BG, fg=FG
        )
        self._last_sync_label.pack(pady=2)

        btn_frame = tk.Frame(parent, bg=BG)
        btn_frame.pack(pady=16)

        self._start_btn = tk.Button(
            btn_frame, text="▶  Start Bridge",
            command=self._start,
            bg=SUCCESS, fg="#1e1e2e", font=FONT_NORMAL,
            relief="flat", padx=14, pady=8, cursor="hand2",
        )
        self._start_btn.pack(side="left", padx=8)

        self._stop_btn = tk.Button(
            btn_frame, text="■  Stop",
            command=self._stop,
            bg=ENTRY_BG, fg=FG, font=FONT_NORMAL,
            relief="flat", padx=14, pady=8, cursor="hand2",
            state="disabled",
        )
        self._stop_btn.pack(side="left", padx=8)

        # Config summary
        info_frame = tk.LabelFrame(
            parent, text="Current Config", bg=BG, fg=ACCENT,
            font=FONT_NORMAL, relief="flat", bd=1, highlightthickness=1,
            highlightcolor=ENTRY_BG,
        )
        info_frame.pack(fill="x", padx=20, pady=10)
        self._config_info = tk.Label(
            info_frame, text="", font=FONT_MONO, bg=BG, fg=FG,
            justify="left", anchor="w",
        )
        self._config_info.pack(padx=10, pady=6, anchor="w")

    def _build_settings_tab(self, parent: tk.Frame):
        tk.Label(parent, text="Settings", font=FONT_TITLE, bg=BG, fg=ACCENT).pack(
            anchor="w", padx=16, pady=(16, 6)
        )

        # Re-use wizard fields inline
        cfg = load_config()
        self._s_vars: dict[str, tk.StringVar] = {}
        fields = [
            ("Backend URL", "backend_url", False),
            ("Bridge Token", "bridge_token", True),
            ("Target Deck", "target_deck", False),
            ("Poll Interval (s)", "poll_interval_seconds", False),
        ]
        for label, key, secret in fields:
            row = tk.Frame(parent, bg=BG)
            row.pack(fill="x", padx=16, pady=4)
            tk.Label(row, text=label, font=FONT_NORMAL, bg=BG, fg=FG, width=22, anchor="w").pack(side="left")
            var = tk.StringVar(value=str(cfg.get(key, "")))
            self._s_vars[key] = var
            entry = tk.Entry(
                row, textvariable=var, show="*" if secret else "",
                font=FONT_NORMAL, bg=ENTRY_BG, fg=FG,
                insertbackground=FG, relief="flat", width=36,
            )
            entry.pack(side="left", padx=4)

        # Autostart toggle
        autostart_frame = tk.Frame(parent, bg=BG)
        autostart_frame.pack(fill="x", padx=16, pady=10)
        self._autostart_var = tk.BooleanVar(value=is_autostart_enabled())
        tk.Checkbutton(
            autostart_frame, text="Start Bridge automatically at Windows login",
            variable=self._autostart_var, command=self._toggle_autostart,
            bg=BG, fg=FG, selectcolor=ENTRY_BG, activebackground=BG,
            font=FONT_NORMAL,
        ).pack(anchor="w")

        # Log file path
        log_frame = tk.Frame(parent, bg=BG)
        log_frame.pack(fill="x", padx=16, pady=4)
        tk.Label(log_frame, text="Log file:", font=FONT_NORMAL, bg=BG, fg=FG).pack(side="left")
        from bridge_app.logger_setup import get_log_path
        tk.Label(log_frame, text=str(get_log_path()),
                 font=FONT_MONO, bg=BG, fg=ACCENT).pack(side="left", padx=6)

        # Config file path
        cfg_frame = tk.Frame(parent, bg=BG)
        cfg_frame.pack(fill="x", padx=16, pady=4)
        tk.Label(cfg_frame, text="Config file:", font=FONT_NORMAL, bg=BG, fg=FG).pack(side="left")
        tk.Label(cfg_frame, text=str(CONFIG_PATH), font=FONT_MONO, bg=BG, fg=ACCENT).pack(side="left", padx=6)

        # Save button
        tk.Button(
            parent, text="Save Settings",
            command=self._save_settings,
            bg=ACCENT, fg="#1e1e2e", font=FONT_NORMAL,
            relief="flat", padx=12, pady=6, cursor="hand2",
        ).pack(anchor="w", padx=16, pady=12)

    # ------------------------------------------------------------------
    # Callbacks

    def _start(self):
        cfg = load_config()
        if not cfg.get("backend_url") or not cfg.get("bridge_token"):
            messagebox.showwarning(
                "Setup required",
                "Please configure Backend URL and Bridge Token in Settings first.",
                parent=self.root,
            )
            return
        self._running = True
        self._refresh_status()
        self._on_start(cfg)

    def _stop(self):
        self._running = False
        self._refresh_status()
        self._on_stop()

    def _refresh_status(self):
        if self._running:
            self._status_label.configure(text="● Running", fg=SUCCESS)
            self._start_btn.configure(state="disabled")
            self._stop_btn.configure(state="normal")
        else:
            self._status_label.configure(text="○ Stopped", fg=WARN)
            self._start_btn.configure(state="normal")
            self._stop_btn.configure(state="disabled")
        self._update_config_summary()

    def _update_config_summary(self):
        cfg = load_config()
        token = cfg.get("bridge_token", "")
        masked = token[:4] + "****" + token[-2:] if len(token) > 6 else "****"
        text = (
            f"Backend: {cfg.get('backend_url', '—')}\n"
            f"Token:   {masked}\n"
            f"Deck:    {cfg.get('target_deck', '—')}\n"
            f"Interval: every {cfg.get('poll_interval_seconds', 30)}s"
        )
        self._config_info.configure(text=text)

    def _save_settings(self):
        cfg = load_config()
        cfg["backend_url"] = self._s_vars["backend_url"].get().strip().rstrip("/")
        cfg["bridge_token"] = self._s_vars["bridge_token"].get().strip()
        cfg["target_deck"] = self._s_vars["target_deck"].get().strip()
        try:
            cfg["poll_interval_seconds"] = max(10, int(self._s_vars["poll_interval_seconds"].get()))
        except ValueError:
            cfg["poll_interval_seconds"] = 30
        save_config(cfg)
        self._update_config_summary()
        self._on_config_change(cfg)
        messagebox.showinfo("Saved", "Settings saved.\nRestart the Bridge to apply changes.", parent=self.root)

    def _toggle_autostart(self):
        enabled = self._autostart_var.get()
        if enabled:
            exe = sys.executable
            ok = enable_autostart(exe)
            if not ok:
                messagebox.showerror("Error", "Could not enable autostart.", parent=self.root)
                self._autostart_var.set(False)
        else:
            disable_autostart()

    def _on_close(self):
        if self._running:
            if not messagebox.askyesno(
                "Quit", "The Bridge is running. Stop it and exit?", parent=self.root
            ):
                return
            self._on_stop()
        self.root.destroy()

    # ------------------------------------------------------------------
    # Public helpers

    def update_last_sync(self, timestamp: str, cards: int):
        """Called from the polling thread via root.after."""
        self._last_sync_label.configure(text=f"Last sync: {timestamp}")
        self._cards_label.configure(text=f"Cards imported this session: {cards}")

    def show_error_popup(self, title: str, message: str):
        messagebox.showerror(title, message, parent=self.root)

    def run(self):
        self.root.mainloop()


# ---------------------------------------------------------------------------
# System tray icon (optional — requires pystray)
# ---------------------------------------------------------------------------

def start_tray_icon(root: tk.Tk, on_show: Callable, on_quit: Callable):
    """
    Starts a Windows system-tray icon in a daemon thread.
    Silently skipped if pystray is not installed.
    """
    try:
        import pystray  # noqa: PLC0415
        from PIL import Image, ImageDraw  # noqa: PLC0415
    except ImportError:
        return  # pystray not available — that is fine

    # Draw a simple 64×64 icon
    img = Image.new("RGB", (64, 64), color=(30, 30, 46))
    draw = ImageDraw.Draw(img)
    draw.ellipse([8, 8, 56, 56], fill=(137, 180, 250))
    draw.text((18, 18), "A", fill=(30, 30, 46))

    menu = pystray.Menu(
        pystray.MenuItem("Show", lambda icon, item: root.after(0, on_show)),
        pystray.MenuItem("Quit", lambda icon, item: root.after(0, on_quit)),
    )
    icon = pystray.Icon("GermanAnkiBridge", img, "German Anki Bridge", menu)

    t = threading.Thread(target=icon.run, daemon=True)
    t.start()
    return icon
