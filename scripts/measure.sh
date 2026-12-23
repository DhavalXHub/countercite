#!/bin/sh
# Lighthouse and autocannon against a LOCAL production build with the mock model.
# Never point this at a deployed site. Start first: scripts/run_local.py and `npm start` in web/.
set -e
out="${1:-data/measure}"
mkdir -p "$out"
for path in "" library search compare; do
  npx -y lighthouse@13 "http://localhost:3000/$path" --quiet --chrome-flags="--headless=new" \
    --only-categories=performance,accessibility,best-practices,seo \
    --output=json --output-path="$out/lighthouse-${path:-ask}.json" || true
done
node -e '
const fs = require("fs"), dir = process.argv[1];
for (const f of fs.readdirSync(dir).filter((n) => n.startsWith("lighthouse-"))) {
  const c = JSON.parse(fs.readFileSync(`${dir}/${f}`)).categories;
  console.log(f, Object.values(c).map((x) => `${x.id}=${Math.round(x.score * 100)}`).join(" "));
}' "$out"
for url in / /api/library /api/health; do
  echo "== autocannon $url (10 connections, 15 s)"
  npx -y autocannon@8 -c 10 -d 15 "http://localhost:3000$url"
done
