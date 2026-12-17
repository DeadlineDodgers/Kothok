#!/usr/bin/env bash
# Validates a commit message (or PR title) against Kothok's Conventional
# Commits rules (CONTRIBUTING.md §4).
# Usage: scripts/check-commit-msg.sh <file-containing-the-message>
# Used by .githooks/commit-msg (locally) and the PR title check (CI).
set -euo pipefail

TYPES="feat|fix|docs|test|refactor|perf|chore|build|ci|revert"
SCOPES="auth|workspaces|sources|facts|agents|answer-engine|verification|conversations|handoffs|widgets|voice|providers|verticals|core|db|frontend|widget|docker|ci|docs|adr|srs|deps|benchmark|deploy"
MAX_LEN=72

msg_file="${1:?usage: check-commit-msg.sh <message-file>}"

# First non-comment, non-empty line is the header.
header="$(grep -v '^#' "$msg_file" | sed '/^[[:space:]]*$/d' | head -n 1 || true)"

fail() {
  {
    echo ""
    echo "✗ Commit message rejected: $1"
    echo ""
    echo "  Your header: ${header:-<empty>}"
    echo ""
    echo "  Expected:    <type>(<scope>): <subject>"
    echo "  Example:     feat(sources): parse Bangla PDFs with PyMuPDF"
    echo ""
    echo "  Types:  ${TYPES//|/, }"
    echo "  Scopes: ${SCOPES//|/, }"
    echo "  Rules:  CONTRIBUTING.md §4"
    echo ""
  } >&2
  exit 1
}

[[ -n "$header" ]] || fail "the message is empty"

# No AI attribution anywhere in the message (AGENTS.md §3 rule 17).
# The member who commits is the only author.
ai_line="$(grep -v '^#' "$msg_file" | grep -iE \
  '^[[:space:]]*co-authored-by:.*(claude|anthropic|copilot|openai|chatgpt|gpt|gemini|cursor|codeium|\[bot\]|noreply@anthropic)|generated (with|by) .*(claude|copilot|chatgpt|gpt|gemini|cursor)|generated (with|by)(.*[^a-z])?ai([^a-z]|$)|🤖' \
  | head -n 1 || true)"
if [[ -n "$ai_line" ]]; then
  {
    echo ""
    echo "✗ Commit message rejected: it credits an AI assistant."
    echo ""
    echo "  Found: $ai_line"
    echo ""
    echo "  Delete that line. You are the author of this commit."
    echo "  Rules: AGENTS.md §3 rule 17, CONTRIBUTING.md §12"
    echo ""
  } >&2
  exit 1
fi

# Messages Git creates itself are allowed.
if [[ "$header" =~ ^(Merge\ |Revert\ \"|fixup!\ |squash!\ |amend!\ ) ]]; then
  exit 0
fi

(( ${#header} <= MAX_LEN )) || fail "the first line is ${#header} characters (max $MAX_LEN)"

pattern="^($TYPES)(\(([a-z0-9-]+)\))?(!)?: (.+)$"
[[ "$header" =~ $pattern ]] || fail "the first line does not match <type>(<scope>): <subject>"

scope="${BASH_REMATCH[3]}"
subject="${BASH_REMATCH[5]}"

if [[ -n "$scope" && ! "$scope" =~ ^($SCOPES)$ ]]; then
  fail "unknown scope '$scope'"
fi

[[ "$subject" =~ ^[a-z0-9] ]] || fail "the subject must start with a lowercase letter or digit"
[[ "$subject" != *. ]] || fail "the subject must not end with a period"
[[ ! "$subject" =~ ^(added|adds|adding|fixed|fixes|fixing|updated|updates|updating|removed|removes|changed|changes)\  ]] \
  || fail "use the imperative mood: 'add', 'fix', 'update', not 'added'/'adds'"

exit 0
