#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
postgresql=0
identity=0
for arg in "$@"; do
  case "$arg" in
    --postgresql) postgresql=1 ;;
    --identity) identity=1 ;;
    --all) postgresql=1; identity=1 ;;
    *)
      echo "Usage: sh scripts/verify.sh [--postgresql] [--identity] [--all]" >&2
      exit 2
      ;;
  esac
done
(
  cd web
  npm ci
  npm run check
  npm run build
  if [ -z "${BROWSER_CHANNEL:-}" ]; then
    ./node_modules/.bin/playwright install chromium --only-shell
  fi
)
if [ "$postgresql" = 1 ]; then
  export PATH="$(pg_config --bindir):$PATH"
  sh ./mvnw -B -Ppostgresql clean verify
  python3 scripts/postgresql.py
fi
if [ "$identity" = 1 ]; then
  sh ./mvnw -B -Pidentity clean verify
  python3 scripts/identity.py
fi
sh ./mvnw -B clean verify
first_hash=$(python3 -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest())' target/exhibit-catalog.jar)
sh ./mvnw -B -q -DskipTests clean package
second_hash=$(python3 -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest())' target/exhibit-catalog.jar)
if [ "$first_hash" != "$second_hash" ]; then
  echo "Clean builds produced different JAR bytes" >&2
  exit 1
fi
python3 scripts/smoke.py --browser
