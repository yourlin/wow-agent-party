#!/bin/bash
# Back up / restore the large files that are not in git.
#   scripts/s3_sync.sh push      upload local → S3
#   scripts/s3_sync.sh pull      download S3 → local
# Bucket: $WOW_S3_BUCKET (from .env). Uses your current AWS credentials; the bucket is private
# (Block Public Access on, SSE-S3, versioning on).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
[ -f "$ROOT/.env" ] && { set -a; . "$ROOT/.env"; set +a; }
: "${WOW_S3_BUCKET:?set WOW_S3_BUCKET in .env}"
B="s3://$WOW_S3_BUCKET"
# local path : s3 prefix
ITEMS=(
  "namigator/navdata:namigator/navdata"
  "namigator/build:namigator/build"
  "namigator/build-py315:namigator/build-py315"
  "data:data"
  "metrics/metrics.db:metrics/metrics.db"
)
case "${1:-}" in
  push)
    for it in "${ITEMS[@]}"; do l="${it%%:*}"; r="${it#*:}"
      if [ -d "$ROOT/$l" ]; then aws s3 sync "$ROOT/$l" "$B/$r" --only-show-errors --exclude "*.DS_Store"
      elif [ -f "$ROOT/$l" ]; then aws s3 cp "$ROOT/$l" "$B/$r" --only-show-errors; fi
      echo "pushed $l"; done ;;
  pull)
    for it in "${ITEMS[@]}"; do l="${it%%:*}"; r="${it#*:}"
      # namigator/build* hold macOS-compiled extensions; on other OSes build them locally instead.
      if [[ "$l" == namigator/build* && "$(uname -s)" != Darwin ]]; then
        echo "skipped $l (macOS build; compile locally, see namigator/README.md)"; continue; fi
      if [[ "$l" == *.db ]]; then mkdir -p "$(dirname "$ROOT/$l")"; aws s3 cp "$B/$r" "$ROOT/$l" --only-show-errors || true
      else mkdir -p "$ROOT/$l"; aws s3 sync "$B/$r" "$ROOT/$l" --only-show-errors; fi
      echo "pulled $l"; done ;;
  *) echo "usage: $0 push|pull"; exit 1 ;;
esac
