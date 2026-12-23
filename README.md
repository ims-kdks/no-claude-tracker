# No Claude Tracker

Independent tracker of Hugging Face dataset licenses that restrict Anthropic. Source available under MITNC-1.0. Dataset owners retain their original rights.

## Method

Each run checks recently modified Hub records, searches dataset cards for MITNC and exclusion language, and advances a saved catalog cursor in batches of up to 40,000 metadata entries. The scanner inspects matching repositories and earlier candidates at specific commits. It checks root license, terms, notice and README files. Missing evidence preserves previous matches with a recheck flag. A first observation is not a license-change date. A catalog pass counts metadata entries, not full file reviews. The search may miss nonstandard clauses, nested files and private data. Downloads are rolling 30-day repository counts, not evidence of training use.

## Run

Use Node 22+ and npm install, then npm run dev. GET /api/data returns rows, history, observations and coverage. The storage field distinguishes the bundled snapshot from PostgreSQL. Rows contain identifier, license category (0 unconfirmed, 1 MITNC, 2 custom), likes, file, observed time, recheck flag, downloads, revision, license file count and README count. Times use Unix milliseconds.

Configure DATABASE_URL for Neon and SCAN_SECRET for authenticated imports. Initialize via an authenticated JSON POST to /api/data using the full private snapshot with its pagination cursor. The public response omits that cursor. Run python3 scanner/scan.py with TRACKER_URL and SCAN_SECRET from a trusted scheduler. Do not put secrets in a public repository.
