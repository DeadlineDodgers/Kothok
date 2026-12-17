#!/usr/bin/env bash
# Checks that signed file links work and expire (ADR-0017). Run: make check-storage
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

set -a; source .env; set +a
: "${S3_BUCKET:?set S3_BUCKET in .env}"
: "${S3_ENDPOINT:?set S3_ENDPOINT in .env}"
: "${S3_PUBLIC_ENDPOINT:?set S3_PUBLIC_ENDPOINT in .env}"

EXPIRES=5
KEY="_checks/signed-url-test.txt"
CONTENT="kothok storage check $(date +%s)"

ok()   { echo "  ✓ $1"; }
fail() { echo "  ✗ $1" >&2; exit 1; }

aws_in_docker() {
  docker compose run --rm -T --entrypoint /bin/sh storage-check -c \
    "aws configure set default.s3.addressing_style path >/dev/null && $1"
}

echo "Checking file storage (SeaweedFS, S3 API)…"

aws_in_docker "aws --endpoint-url '$S3_ENDPOINT' s3api head-bucket --bucket '$S3_BUCKET' 2>/dev/null \
  || aws --endpoint-url '$S3_ENDPOINT' s3api create-bucket --bucket '$S3_BUCKET' >/dev/null"
ok "bucket '$S3_BUCKET' exists"

aws_in_docker "printf '%s' '$CONTENT' | aws --endpoint-url '$S3_ENDPOINT' s3 cp - 's3://$S3_BUCKET/$KEY' >/dev/null"
ok "uploaded test file inside Docker ($S3_ENDPOINT)"

URL="$(aws_in_docker "aws --endpoint-url '$S3_PUBLIC_ENDPOINT' s3 presign 's3://$S3_BUCKET/$KEY' --expires-in $EXPIRES" | tr -d '\r')"
ok "signed a link for $S3_PUBLIC_ENDPOINT, valid ${EXPIRES}s"

GOT="$(curl -fsS "$URL")" || fail "the signed link did not download (is port 8333 published? see docker-compose.override.yml)"
[[ "$GOT" == "$CONTENT" ]] || fail "downloaded content does not match"
ok "signed link works from the laptop"

CODE="$(curl -s -o /dev/null -w '%{http_code}' "$S3_PUBLIC_ENDPOINT/$S3_BUCKET/$KEY")"
[[ "$CODE" == "403" ]] || fail "the file is readable WITHOUT a signature (HTTP $CODE)"
ok "the same file without a signature is refused (HTTP 403)"

sleep $((EXPIRES + 2))
CODE="$(curl -s -o /dev/null -w '%{http_code}' "$URL")"
[[ "$CODE" == "403" ]] || fail "the link still works after it expired (HTTP $CODE)"
ok "the expired link is refused (HTTP 403)"

aws_in_docker "aws --endpoint-url '$S3_ENDPOINT' s3 rm 's3://$S3_BUCKET/$KEY' >/dev/null"
ok "removed the test file"

echo "✓ File storage check passed."
