# /commit - Atomic Git Commit Command

Review current changes and create atomic git commits automatically.

## Steps

1. Run `git status` to see all modified, staged, and untracked files.
2. Run `git diff` and `git diff --staged` to inspect every change in detail.
3. Run `git log --oneline -10` to learn the repository's existing commit message style.
4. Identify logical groups of changes — unrelated changes must go into separate atomic commits.
5. For each logical group:
   a. Stage only the files belonging to that group (`git add <files>`).
   b. Write a commit message that matches the repo's existing style (conventional commits if no style is established).
   c. Create the commit with `git commit -m "<message>"`.
6. After all commits are created, run `git status` to confirm the working tree is clean.

## Rules

- **Do not push** under any circumstances.
- **Do not amend, reset, rebase, or force-push** without explicit user approval.
- **Do not switch branches or delete files** without explicit user approval.
- **Never stage** unrelated files, secrets (`.env`, credentials), local configs, logs, build artifacts, caches, or temporary files.
- Use the `git-master` skill if it is available in the current session.
- Split commits by concern — one commit per logical change.
- Commit messages must be concise, imperative mood, and match the repo style.

## Commit message style reference

Check `git log --oneline -10`. If the history shows conventional commits (`feat:`, `fix:`, `chore:`, etc.), follow that pattern. If the history shows free-form messages, match their tone and length. If the repo is brand new with no history, default to conventional commits.
