#!/usr/bin/env bash
# Build gated Flutter Web and publish to https://zub165.github.io/book-keeping/
# (GitHub Pages serves the `main` branch of zub165/book-keeping).
#   WEB_BUILD_DIR=/path/to/build/web  reuse an existing build instead of rebuilding
#   REMOVE_WEB_APP=1                  delete /app/ instead of publishing it
set -euo pipefail

APP_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REPO_ROOT="$(cd "$APP_ROOT/.." && pwd)"
PAGES_REPO="https://github.com/zub165/book-keeping.git"
PAGES_BRANCH="main"
PAGES_DIR="${PAGES_DIR:-/tmp/bk-pages}"
VERSION="$(grep '^version:' "$APP_ROOT/pubspec.yaml" | awk '{print $2}')"

cd "$APP_ROOT"
if [ -z "${WEB_BUILD_DIR:-}" ]; then
  flutter build web --release --base-href=/book-keeping/app/
  WEB_BUILD_DIR="$APP_ROOT/build/web"
fi
grep -q "/pay.html?demo=used" "$WEB_BUILD_DIR/index.html" || {
  echo "ERROR: web build is missing the PayPal gate" >&2; exit 1; }

if [ ! -d "$PAGES_DIR/.git" ]; then
  git clone -q -b "$PAGES_BRANCH" "$PAGES_REPO" "$PAGES_DIR"
fi
git -C "$PAGES_DIR" pull -q --ff-only origin "$PAGES_BRANCH"

cp "$APP_ROOT/website/pay.html" "$APP_ROOT/website/paypal-config.js" \
  "$APP_ROOT/website/flyer.html" "$APP_ROOT/website/flyer.jpg" "$PAGES_DIR/"
cp "$REPO_ROOT/index.html" "$PAGES_DIR/index.html"
cp "$REPO_ROOT/privacy.html" "$REPO_ROOT/delete.html" "$REPO_ROOT/support.html" "$PAGES_DIR/"
cp "$APP_ROOT/web/favicon.png" "$PAGES_DIR/favicon.png"
touch "$PAGES_DIR/.nojekyll"

rm -rf "$PAGES_DIR/app"
if [ "${REMOVE_WEB_APP:-0}" != "1" ]; then
  cp -R "$WEB_BUILD_DIR" "$PAGES_DIR/app"
fi

cd "$PAGES_DIR"
git add -A
if git diff --cached --quiet; then
  echo "Nothing to deploy."
else
  git commit -q -m "Deploy Family Bookkeeping web $VERSION"
  git push -q origin "$PAGES_BRANCH"
fi
echo "Deployed: https://zub165.github.io/book-keeping/pay.html -> /book-keeping/app/"
