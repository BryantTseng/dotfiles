# Kanban Bridge (`~/workspace/kanban-bridge/`)

Operational notes for AI agents (`agy`, `claudecode`, etc.) working in this repository.

## Safety Guardrails
- **Trigger label (`BRIDGE_TRIGGER_LABEL`, e.g. `agy` or `claude`)** starts real, quota-consuming headless agent sessions (cards in **Backlog** stay parked until moved out). Never apply it unless explicitly asked.
- **Never touch session metadata** (`<!-- <provider>-session:<uuid> -->` at the end of Planka card descriptions).
- **Never grant `access:*` labels or approve `/access` links** — access approvals belong strictly to the user.
- **Never print secrets** from `~/.config/kanban-bridge/env` or `~/.config/kanban-bridge/planka.env`.

## Active Board (Planka v2)
- **URL & IDs:** Read `PLANKA_URL` and `BRIDGE_TRIGGER_LABEL` from `~/.config/kanban-bridge/env` (or run `kanban.py board`) — never hardcode machine-specific board/list/label IDs in shared docs/code.
- **Columns:** `Backlog` *(parked/ignored)*, `To-Do`, `Need Action`, `Doing`, `Pending`, `Auditing`, `Done` *(closed)*, `Flagged`
- **Labels:** `<BRIDGE_TRIGGER_LABEL>` (e.g. `agy`/`claude`), `plan-first` / `direct` *(new cards default to `plan-first`)*, `orchestrator` *(on by default)*, `just-do-it` *(the only escape hatch: `direct` + `worktree` + orchestrator off)*, `worktree` / `scratch`, `repo:<name>`, `model:<model-name>` (auto-attached). Legacy `in-place` cards still resolve.
- **Done & Audit policy:** Cards **never** move to **Done** automatically — finished runs and clean audits land in **Pending** until the user drags the card to **Done** or comments `done` / `mark done` / `move to done` / `close` (0 tokens). Audits run **only** when the user explicitly moves a card into **Auditing** (covering both parent + spawned subagents and appending a `💰 Estimated Cost` breakdown to the audit comment).

## Architecture
- `bridge.py`: Core orchestrator (queueing, 2-slot cap, Backlog parking, `/setup` intake, `plan-first` gate, git worktrees, two-way Planka attachment sync with Docker workdir remapping, subagent-aware audits, access flow, `BRIDGE_NOTIFY`, auth proxy, graceful/forced shutdown, auto-reload via exit code `3`).
- `console/`: Multi-page web console (stdlib-only, no build step) that replaced the old single embedded `DASHBOARD_HTML` string. `console/__init__.py` holds the page registry + `render(name)` (and re-exports `DASHBOARD_HTML`); `console/layout.py` renders the shared HTML shell (head, nav, header, per-page scripts); `console/pages/*.py` hold one page each (overview, boards, tools, tasks, settings, logs); `console/assets.py::resolve_static` is a traversal-safe `/static/...` resolver; `console/static/` holds `console.css`, `common.js`, and `pages/*.js`. `bridge.py` serves pages + static assets and exposes slimmer per-page JSON endpoints.
- `ui.py`: Web UI backend helpers (env settings read/update, OpenRouter pricing, session logs, task-dir sizes/deletion) plus the back-compat `DASHBOARD_HTML` import; `report_ui.py`: report rendering and Q&A helpers.
- `providers/__init__.py`: `BoardProvider` and `AgentProvider` interfaces (`agent_workdir`, `extract_subagent_audits`), loader (`planka`, `agy`, `claude`), and proxy token registry.
- `tools/__init__.py`: `AccessTool` base class and loader (`BRIDGE_TOOLS` filter + `available()` checks). One module per access item: `tools/gh.py`, `tools/azure.py`, `tools/aws.py` (`aws`, `aws-elevated`). The agent prompt's access list and workflow hints are generated from the enabled tools.
- `providers/planka.py`: Planka v2 backend (live WebSocket UI, `X-Api-Key`, board `editor` bot user for moves/checklists/labels/attachments/comments, provider-specific description session tag, webhooks).
- `providers/agy.py`: Host `agy --sandbox` backend (`stream-json`, immediate session capture, live `Subagents & Tasks` checklist emission, subagent transcript audit extraction, host audit log, read-only `--mode plan` auditor).
- `providers/claude.py`: Claude Code backend (isolated `kanban-agent:latest` Docker containers + `:8788` OAuth proxy, or `BRIDGE_CLAUDE_MODE=host`, container workdir mapping, live `Subagents & Tasks` checklist emission, subagent audit extraction, plus host read-only `--allowedTools Read,Grep,Glob` auditor).
- `agent/Dockerfile`: Debian bookworm-slim image for containerized Claude Code runs (`claude`, `gh`, `aws`, `az>=2.70`, `uv`, `git`, `ripgrep`, `nodejs`, optional gitignored `ca-bundle.pem`).
- `swiftbar/kanban.30s.py`: Optional macOS SwiftBar menu-bar plugin.

## Running & Checking
- **Linux (`systemd`):** `~/.config/systemd/user/kanban-bridge.service` (`systemctl --user status kanban-bridge`, `journalctl --user -u kanban-bridge -f`).
- **macOS (`run.sh`):** `~/workspace/kanban-bridge/run.sh` (pairs with `swiftbar/kanban.30s.py` and `BRIDGE_NOTIFY=off`).
- Check liveness: `lsof -iTCP:8787 -sTCP:LISTEN` and `curl -sf http://127.0.0.1:8787/health`.
