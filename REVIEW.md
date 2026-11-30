# Waiting for a human check

Items stay labeled "Unverified" on the site until a person checks them and sets
`needs_review: false` in `data/manual.yaml`. Checks done by an AI agent don't
count as human review.

## Port of Brownsville, Oct 20, 2026: meeting summary

- **Entry:** `port-board-2026-10-20` in `data/manual.yaml`
- **Source:** [Oct 20 minutes (PDF, scanned)](https://www.portofbrownsville.com/wp-content/uploads/2026/11/2026-10-20-Minutes.pdf)
- **Already done:** an AI agent checked every claim against the page images on 2026-11-30. No claim was wrong, and its corrections are applied.
- **What's left (about 2 minutes):** on **page 4** of the minutes, confirm these four figures, which an AI read from the scan:
  - The second pipeline's length: **4,319 linear feet**
  - The channel crossing fee: **$1,000,000.00** for each pipeline, then **$100,000.00 a year**
  - The first pipeline's throughput estimate: **about $8,244.23 a month**
  - The second pipeline's throughput estimate: **about $164,884.57 a month**
- If all four match, set `needs_review: false` on that entry.

## FERC notice that contradicts itself

- **Entry:** `ferc-2025-22118-deadline` (CP26-31-000, the notice of application published Dec 5, 2025)
- **Problem:** the notice gives the intervention deadline as December 23, **2025** three times and December 23, **2026** twice. The fetcher chose neither date.
- **What's left:** confirm the correct date in FERC eLibrary (docket CP26-31). The date has already passed either way, so this only matters for the archive.

## Spanish copy

- All the interface text and the Spanish summaries were written by an AI. A Spanish speaker should read the page in Español before launch.
