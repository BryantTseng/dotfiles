# Skills

Directory for storing AI assistant skills for **Antigravity (`agy`)** and **Claude Code (`claudecode`)**.

## Directory Structure

```text
skills/
├── agy/          # Antigravity-specific skills
├── claudecode/   # Claude Code-specific skills / commands
└── shared/       # Cross-compatible skills (standard Agent Skills format)
```

## Skill Format

Each skill should reside in its own folder containing a `SKILL.md` file:

```text
skills/<category>/<skill-name>/
├── SKILL.md          # Required: main instructions with YAML frontmatter
├── scripts/          # Optional: helper scripts
├── references/       # Optional: additional documentation
└── resources/        # Optional: templates or assets
```

### Example `SKILL.md`

```markdown
---
name: my-skill
description: Use this skill when the user wants to accomplish XYZ.
---

# My Skill

Step-by-step instructions for the agent...
```

## Global Integration

- **Antigravity (`agy`)**:
  - Symlink to `~/.gemini/config/skills/<skill-name>`
  - Or register in `~/.gemini/config/skills.json`:
    ```json
    {
      "entries": [
        { "path": "~/workspace/dotfiles/skills/agy" },
        { "path": "~/workspace/dotfiles/skills/shared" }
      ]
    }
    ```
- **Claude Code**:
  - Symlink to `~/.claude/skills/<skill-name>` or `~/.claude/commands/`

## Where each agent looks

| Agent | Global | Project |
| --- | --- | --- |
| OpenCode | `~/.config/opencode/skills/` | `.opencode/skills/` (plus compat `.claude/skills/` and `.agents/skills/`) |
| Claude Code | `~/.claude/skills/` | `.claude/skills/` |

Notes:

- **Claude Code Docker (`claude` bridge provider)** mounts this repo's
  `skills/shared/` into the container read-only at `/home/agent/.claude/skills`,
  so the skills above are available inside sandboxed runs. Override the host
  source with `BRIDGE_SKILLS_DIR=<dir>`; nothing is mounted when it resolves to
  nothing and no `skills/shared/` exists.
- **Claude Code does NOT read `.agents/skills`** — that path is for other
  agents only.
- `kanban-bridge/install.sh` symlinks every shared skill into
  `~/.config/opencode/skills/` and `~/.claude/skills/` so both tools find them
  globally on any machine.

## Vendored skills & updates

Some shared skills are **vendored** (copied verbatim) from an upstream project
rather than added by hand. They live under `skills/shared/<skill>/` and are
plain git-tracked files — **not** git submodules — so `git clone` of this repo
already includes them.

### `diagram-design`

`skills/shared/diagram-design/` is vendored from
[`cathrynlavery/diagram-design`](https://github.com/cathrynlavery/diagram-design)
(MIT). It is an agent skill for generating branded architecture, flow, chart,
and diagram HTML/SVG assets. The vendored content is kept byte-for-byte
identical to upstream, including its `LICENSE` and `assets/example-*.html`.

The exact upstream pin (repo, ref, commit SHA, skill version, vendoring date,
file count, and aggregate `content_sha256`) is recorded in
`skills/shared/diagram-design/VENDORED.json`.

Check whether the pinned copy is current:

```sh
python3 skills/shared/diagram-design/scripts/check_upstream.py
```

It prints `up to date` (exit 0), `UPDATE AVAILABLE` with a compare URL (exit 1),
or a non-fatal warning if the network/API is unavailable (exit 0). To verify the
local files still match the recorded aggregate hash:

```sh
python3 skills/shared/diagram-design/scripts/check_upstream.py --verify
```
