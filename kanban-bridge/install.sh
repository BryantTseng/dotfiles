#!/usr/bin/env bash
# Idempotent bootstrap for kanban-bridge from this dotfiles directory:
#   1. Links ~/workspace/kanban-bridge -> this directory (unless already present)
#   2. Creates ~/.config/kanban-bridge/env from env.example and fills generated secrets
#      (planka_stack.py init; migrates the legacy planka.env / planka/.env if present)
#   3. Installs & enables ~/.config/systemd/user/kanban-bridge.service
#   4. Links every shared skill (skills/shared/<skill>/SKILL.md) into the
#      workspace skill dirs (~/workspace/.agents & ~/workspace/.claude, when
#      present) and into the tool-global dirs ~/.config/opencode/skills
#      (OpenCode) and ~/.claude/skills (Claude Code personal), creating the
#      latter two if missing
# Planka itself is started and provisioned by the bridge on first start.
set -euo pipefail

SRC_DIR="$(cd "$(dirname "$0")" && pwd)"
DOTFILES_DIR="$(cd "$SRC_DIR/.." && pwd)"
CFG_DIR="${HOME}/.config/kanban-bridge"
SYSTEMD_USER_DIR="${HOME}/.config/systemd/user"
WORKSPACE_LINK="${HOME}/workspace/kanban-bridge"

mkdir -p "$CFG_DIR" "$SYSTEMD_USER_DIR" "${HOME}/workspace/kanban-tasks" "$SRC_DIR/repos"
chmod 700 "$CFG_DIR"

# 1. Symlink ~/workspace/kanban-bridge -> dotfiles/kanban-bridge
if [ ! -e "$WORKSPACE_LINK" ]; then
  ln -s "$SRC_DIR" "$WORKSPACE_LINK"
  echo "Linked $WORKSPACE_LINK -> $SRC_DIR"
elif [ -L "$WORKSPACE_LINK" ]; then
  echo "Symlink already exists: $WORKSPACE_LINK -> $(readlink "$WORKSPACE_LINK")"
else
  echo "Note: $WORKSPACE_LINK exists and is not a symlink; leaving it as-is."
fi

# 2. Config: one env file, generated secrets, migrated legacy values (never overwrites secrets)
python3 "$SRC_DIR/planka_stack.py" init

# 3. Install systemd user service
if ! command -v uv >/dev/null 2>&1; then
  echo "uv not found on PATH. Install it (https://docs.astral.sh/uv/) or add ~/.local/bin to PATH, then re-run." >&2
  exit 1
fi
cp "$SRC_DIR/kanban-bridge.service" "$SYSTEMD_USER_DIR/kanban-bridge.service"
systemctl --user daemon-reload
systemctl --user enable kanban-bridge.service

# 4. Link every shared skill (skills/shared/<skill>/ containing a SKILL.md) into
#    the workspace skill dirs, when those dirs exist.
if [ -d "${HOME}/workspace/.agents/skills" ]; then
  for skill_dir in "$DOTFILES_DIR"/skills/shared/*/; do
    skill_dir="${skill_dir%/}"
    [ -f "$skill_dir/SKILL.md" ] || continue
    skill="$(basename "$skill_dir")"
    ln -sfn "$skill_dir" "${HOME}/workspace/.agents/skills/$skill"
    echo "Linked ${HOME}/workspace/.agents/skills/$skill -> $skill_dir"
  done
fi
if [ -d "${HOME}/workspace/.claude/skills" ]; then
  for skill_dir in "$DOTFILES_DIR"/skills/shared/*/; do
    skill_dir="${skill_dir%/}"
    [ -f "$skill_dir/SKILL.md" ] || continue
    skill="$(basename "$skill_dir")"
    ln -sfn "../../.agents/skills/$skill" "${HOME}/workspace/.claude/skills/$skill"
  done
fi

# 4b. Link shared skills into the tool-global dirs, creating them if missing.
#     OpenCode reads ~/.config/opencode/skills; Claude Code reads ~/.claude/skills.
mkdir -p "${HOME}/.config/opencode/skills" "${HOME}/.claude/skills"
for skill_dir in "$DOTFILES_DIR"/skills/shared/*/; do
  skill_dir="${skill_dir%/}"
  [ -f "$skill_dir/SKILL.md" ] || continue
  skill="$(basename "$skill_dir")"
  ln -sfn "$skill_dir" "${HOME}/.config/opencode/skills/$skill"
  ln -sfn "$skill_dir" "${HOME}/.claude/skills/$skill"
  echo "Linked ${HOME}/.config/opencode/skills/$skill and ${HOME}/.claude/skills/$skill -> $skill_dir"
done

echo ""
echo "Bootstrap complete. Next steps:"
echo "  1. Edit ~/.config/kanban-bridge/env (the only config file):"
echo "       BRIDGE_PUBLIC_URL  the address you open in a browser (default http://localhost:8787)"
echo "       PLANKA_ADMIN_EMAIL / PLANKA_ADMIN_PASSWORD  first install only, for the Planka admin"
echo "  2. Start the bridge (it starts Planka and provisions the board):"
echo "       systemctl --user start kanban-bridge.service"
echo "  3. Check it:"
echo "       curl -sf http://127.0.0.1:8787/health"
echo "       open the console at BRIDGE_PUBLIC_URL and Planka at BRIDGE_PUBLIC_URL/board"
