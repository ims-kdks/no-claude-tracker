# No Claude Tracker

Independent tracker of Hugging Face dataset licenses that restrict Anthropic. Source available under MITNC-1.0. Dataset owners retain their original rights.

## Method

Each run checks recently modified Hub records, searches dataset cards for MITNC and exclusion language, and advances a saved catalog cursor in batches of up to 40,000 metadata entries. The scanner inspects matching repositories and earlier candidates at specific commits. It checks root license, terms, notice and README files. Explicit MITNC license metadata and indexed additional license declarations paired with a listed LICENSE-MITNC file count as card evidence. Missing evidence preserves previous labels with a recheck flag and excludes those rows from current totals. A first observation is not a license-change date. A catalog pass counts metadata entries, not full file reviews. The search may miss nonstandard clauses, nested files and private data. Downloads are rolling 30-day repository counts, not evidence of training use.

## Run

Use Node 22+ and npm install, then npm run dev. GET /api/data returns rows, history, observations and coverage. The storage field distinguishes the bundled snapshot from PostgreSQL. Rows contain identifier, license category (0 unconfirmed, 1 MITNC, 2 custom), likes, file, observed time, recheck flag, downloads, revision, license file count README count and evidence type (index 10). Count only rows with a nonzero category and a false recheck flag. Times use Unix milliseconds.

Configure DATABASE_URL for Neon in production. Set the trusted GitHub repository ID and deployment audience in pages/api/data.js for your own installation. Use a complete, cursor-free starting snapshot. The first authenticated GET initializes an empty database from the deployment snapshot. The published source contains an older sample. Live results are served by the API only.

Run python3 scanner/scan.py in .github/workflows/refresh.yml on main via schedule or workflow_dispatch with contents: read and id-token: write. Set TRACKER_URL to the HTTPS origin of the deployment. GitHub Actions provides the short-lived identity. Keep database credentials on the server. The public response omits the catalog cursor.
