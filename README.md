# Dr Mohammad Akram Nadwi — article archive

Searchable archive of the Telegram channel t.me/DrAkramNadwi in English, Arabic and Urdu.

- `docs/` — the website (GitHub Pages)
- `data/raw_posts.json` — every channel post
- `data/translations.json` — translations (machine translations are flagged until reviewed)
- `scripts/` — fetch new posts, stitch articles, tag topics, translate, export site data
- `.github/workflows/site.yml` — runs nightly: fetch → build → translate → publish

Translation needs a repository secret `ANTHROPIC_API_KEY`. Optional variables: `TRANSLATE_BUDGET_CHARS` (default 300000 per night), `TRANSLATE_MODEL`.
