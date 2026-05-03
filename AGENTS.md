# AGENTS.md

Guidelines for AI agents working in this repository.

## Git workflow

After completing an implementation task, follow this workflow:

1. Run any relevant checks or tests that exist in the project (e.g., `pytest`, `npm test`) before committing.
2. Inspect `git status` and `git diff` to understand exactly what changed.
3. Stage **only** the files directly related to the completed task — never batch-stage everything blindly.
4. Create atomic commits automatically without asking for permission, provided the commit is safe (no push, no force operations).
5. Use the repository's existing commit message style, determined by reviewing `git log --oneline -10`.
6. If no style is established, use **conventional commits** (`feat:`, `fix:`, `chore:`, `docs:`, etc.).
7. **Never include** unrelated files, secrets, local configs (`.env`), logs, build artifacts, caches, or temporary files in any commit.
8. **Never** push, reset, rebase, amend a commit, switch branches, delete files, or force-push without **explicit user approval**.
9. Use the `git-master` skill when it is available in the current session for best results.
