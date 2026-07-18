#!/usr/bin/env bash
# cro-review installer — Claude Code and/or Codex CLI
#
# Local:  ./install.sh [--claude|--codex]     (auto-detects both when no flag)
# Remote: curl -fsSL https://raw.githubusercontent.com/upnorthmedia/cro-review/main/install.sh | bash
#         (append `-s -- --claude` or `-s -- --codex` to target one tool)
set -euo pipefail

REPO="upnorthmedia/cro-review"
PKG_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
TARGET="${1:-auto}"

# Piped via curl (or run outside the package)? Fetch the repo tarball.
if [ ! -d "$PKG_DIR/agents" ]; then
  echo "==> Downloading $REPO..."
  TMP="$(mktemp -d)"
  trap 'rm -rf "$TMP"' EXIT
  curl -fsSL "https://github.com/$REPO/archive/refs/heads/main.tar.gz" | tar -xz -C "$TMP"
  PKG_DIR="$TMP/cro-review-main"
fi

install_claude() {
  local root="$HOME/.claude"
  echo "==> Installing for Claude Code ($root)"
  mkdir -p "$root/agents" "$root/skills"
  cp "$PKG_DIR"/agents/cro-*.md "$root/agents/"
  mkdir -p "$root/skills/cro-review/scripts"
  cp "$PKG_DIR/skills/cro-review/SKILL.md" "$root/skills/cro-review/"
  cp "$PKG_DIR/skills/cro-review/scripts/convert_report.py" "$root/skills/cro-review/scripts/"
  # Screenshot dependency: only vendor it in if the seo suite isn't present
  if [ ! -f "$root/skills/seo/scripts/capture_screenshot.py" ]; then
    mkdir -p "$root/skills/seo/scripts"
    cp "$PKG_DIR"/vendor/seo-scripts/capture_screenshot.py \
       "$PKG_DIR"/vendor/seo-scripts/url_safety.py \
       "$root/skills/seo/scripts/"
    echo "    vendored capture_screenshot.py (seo suite not found)"
  else
    echo "    seo suite found — using its capture_screenshot.py"
  fi
  echo "    done. Restart Claude Code so the agents register, then run: /cro-review <url>"
}

install_codex() {
  # Codex discovers skills in ~/.agents/skills (custom prompts are deprecated).
  # The skill runs the five analyses as parallel subagents and needs its
  # scripts inside the skill directory.
  local root="$HOME/.agents/skills/cro-review"
  echo "==> Installing for Codex CLI ($root)"
  mkdir -p "$root/scripts"
  cp "$PKG_DIR/codex/cro-review/SKILL.md" "$root/SKILL.md"
  cp "$PKG_DIR"/vendor/seo-scripts/capture_screenshot.py \
     "$PKG_DIR"/vendor/seo-scripts/url_safety.py \
     "$PKG_DIR/skills/cro-review/scripts/convert_report.py" \
     "$root/scripts/"
  echo "    done. Run: \$cro-review <url>  (or just ask Codex for a CRO review of the URL)"
}

found=0
case "$TARGET" in
  --claude) install_claude; found=1 ;;
  --codex)  install_codex;  found=1 ;;
  auto)
    if [ -d "$HOME/.claude" ]; then install_claude; found=1; fi
    if [ -d "$HOME/.codex" ];  then install_codex;  found=1; fi
    if [ "$found" -eq 0 ]; then
      echo "Neither ~/.claude nor ~/.codex found."
      echo "Run with --claude or --codex to install anyway." >&2
      exit 1
    fi
    ;;
  *) echo "Usage: ./install.sh [--claude|--codex]" >&2; exit 1 ;;
esac

echo "==> Optional runtime for screenshots/PDF: pip install requests playwright && playwright install chromium"
echo "    (without these the review degrades gracefully to HTML-only)"
