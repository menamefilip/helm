# Helm glossary: Dev, GitHub, Live

Purpose: use the same precise words for local Git history, GitHub, and the running Live service. This is the canonical definitions page; linked from `HELM_CONTEXT.md` and `DEV_LIVE_SPLIT.md`.

## Repositories and environments

- **Dev** — the working Helm repository at `/home/filip/ObsidianVault/helm/dev`. Changes are developed and verified here first. The running Dev service is `helm-dev.service` on port `8791`, with its own database and workspace.
- **Live** — the separate checkout at `/home/filip/ObsidianVault/helm/live`, used by `helm-live.service` on port `8790`. It has its own database and workspace. Do not edit the Live checkout directly; update it only through the guarded deploy process.
- **Public repo** — `/home/filip/ObsidianVault/helm/public` is a separate repository and release scope. It is not implicitly part of a Dev commit or Live deployment.

## Git terms

- **Uncommitted changes / dirty working tree** — file changes not recorded in a commit. Some may be staged and others unstaged. A clean working tree has no such changes.
- **Staged changes** — selected changes prepared in Git's index for the next commit. Staging alone does not create a commit or publish anything.
- **Commit** — a snapshot of staged changes recorded in the local repository's history, normally on Dev. A commit does not by itself send changes to GitHub or update Live; other uncommitted changes may remain afterward.
- **GitHub push** — sends local commits to a named GitHub remote and branch, for example `origin/main`. It does not update the Live checkout or service.

## Live deployment

- **Live deploy** — promotes a committed Dev revision into the separate Live checkout using `scripts/deploy_live.sh`. The guarded process requires clean Dev and Live worktrees, creates and verifies a SQLite backup, updates/restarts Live, and checks `/health`.
- A Live deploy uses the local committed Dev revision; a GitHub push is not required. It does not copy Dev's database or workspace into Live.
- **“Push to Live” / “pushni na Live”** — our agreed shorthand for *Live deploy*, not a GitHub push. Prefer saying “deploy to Live” because it names the operation directly.
- **Bare “push”** without a destination is ambiguous. Ask whether the target is GitHub or Live before acting.

## Standard wording

- “Commit these changes in Dev” — create a local Git commit; no GitHub or Live update is implied.
- “Push commit `<sha>` to GitHub `<remote>/<branch>`” — publish the commit to that GitHub branch; no Live update is implied.
- “Deploy commit `<sha>` to Live” — run the guarded Live deployment and verify the resulting Live revision and health.
- “Commit and deploy the Dev changes to Live” — commit the requested, scoped Dev changes, verify them, then use the guarded deployment. This still does not imply a GitHub push.

## Scope and reporting rules

- Name the repository scope explicitly. A request concerning `/helm/dev` does not include `/helm/public` or `/helm/github-profile` unless Filip says so.
- Report the code-bearing release commit separately from each checkout's current `HEAD`; documentation-only commits can advance `HEAD` without changing the deployed application code.
- Claim Dev/Live parity only after reading both checkouts. Current SHAs and deployment status belong in the roadmap or promotion record, not in this durable glossary.
