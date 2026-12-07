#!/usr/bin/env bash
# One-time setup for every team member after cloning Kothok.
# Run from anywhere inside the repo:  bash scripts/setup-git.sh
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

git config commit.template .gitmessage   # opens the template on `git commit`
git config core.hooksPath .githooks      # enables the commit-msg checker
git config pull.rebase true              # `git pull` rebases instead of merging
git config fetch.prune true              # remove deleted remote branches
git config push.autoSetupRemote true     # first push sets upstream automatically

chmod +x .githooks/* scripts/*.sh

echo "✓ Git configured for Kothok:"
echo "  - commit template: .gitmessage"
echo "  - commit-msg check: .githooks/commit-msg"
echo "  - pull uses rebase; remote branches pruned"
echo ""
echo "Check your identity (used in every commit):"
echo "  name : $(git config user.name || echo '<not set>  → git config --global user.name \"Your Name\"')"
echo "  email: $(git config user.email || echo '<not set>  → git config --global user.email \"you@example.com\"')"
