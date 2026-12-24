# Deployment

1. Push this folder to a GitHub repository with `main` as its default branch.
2. In **Settings → Pages**, set the source to **GitHub Actions**.
3. In **Settings → Actions → General**, allow workflows to have read and write permissions, so new reports can be committed.
4. Run the **Publish** workflow, or push to `main`.

No secrets are needed. The site path is detected, so project pages and custom domains both work.

## What runs

Every six hours, the workflow refreshes FAA conditions, checks BTS for a new month, builds any new reports, commits them, and deploys. Most runs find no new month, which is expected: BTS publishes about six weeks after each month ends.

To backfill, run **Publish** manually with months such as `2025-11 2025-12`. Backfilled winners take the next free issue numbers; nothing is renumbered.

If a branch rule blocks direct pushes to `main`, allow `github-actions[bot]` or the commit step will fail.

## Size

| | Size | Kept |
|---|---|---|
| Daily reports | about 18 KB a day, 7 MB a year | Forever, in the repository |
| Issue ledger and indexes | under 1 MB a year | Forever, in the repository |
| Every-flight lookup | about 8 MB a day | Newest 31 days, in the build only |

GitHub Pages sites are limited to 1 GB. The lookup is the only part that grows quickly, and it is pruned on every run. A visitor looking up one flight downloads one shard, averaging about 135 KB before compression and 300 KB at most.

## Optional AeroAPI

Read the licence note in [data-sources.md](data-sources.md) first. Then add the secret `AEROAPI_KEY`, the variable `AEROAPI_LICENSE_CONFIRMED` set to `yes`, and optionally `AEROAPI_AIRPORTS` (ICAO codes, comma-separated). The key is used only inside the workflow and never reaches the site.

The result is cached by date, so it is fetched once a day: at most 30 result sets, about $4.50 a month at the price above. Set a spending limit in your FlightAware account as well.
