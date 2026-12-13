#!/usr/bin/env bash
# Rebuild the site locally from data/raw_posts.json.
set -euo pipefail
cd "$(dirname "$0")"; mkdir -p work
python3 scripts/build_articles.py data/raw_posts.json work/articles.json
python3 scripts/categorize.py work/articles.json work/tagged.json
python3 scripts/export_site_data.py work/tagged.json data/translations.json docs
