import os


FORBIDDEN_PATTERNS = [
    "classroom",
    "teacher",
    "student_role",
    "marketplace",
    "ankiweb_password",
    "ankiweb_login",
    "native_mobile",
    "quick_capture",
    "apkg_export",
    "csv_export",
    "duden_verify",
    "wiktionary_verify",
]

SCAN_DIRS = ["backend", "bridge", "frontend/src"]


def test_no_forbidden_scope_markers():
    """Verify no forbidden MVP scope features were introduced."""
    found = []
    for scan_dir in SCAN_DIRS:
        if not os.path.exists(scan_dir):
            continue
        for root, dirs, files in os.walk(scan_dir):
            dirs[:] = [d for d in dirs if d not in ("__pycache__", "node_modules", ".git")]
            for fname in files:
                if fname.endswith((".py", ".ts", ".tsx")):
                    fpath = os.path.join(root, fname)
                    if "test_scope_check" in fpath:
                        continue
                    try:
                        content = open(fpath, encoding="utf-8", errors="ignore").read().lower()
                        for pattern in FORBIDDEN_PATTERNS:
                            if pattern in content:
                                found.append(f"{fpath}: '{pattern}'")
                    except Exception:
                        pass
    assert found == [], "Forbidden scope markers found:\n" + "\n".join(found)
