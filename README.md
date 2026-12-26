# No Claude Tracker

Independent tracker of Hugging Face dataset licenses that restrict Anthropic. Source available under MITNC-1.0. Dataset owners retain their original rights.

## Method

Each refresh inspects file manifests and recognized root license and README files for every new or modified public Hub repository in its time window, regardless of metadata keywords. It also searches dataset cards for MITNC and exclusion language. There is no recurring full metadata pass. The scanner inspects matching repositories and earlier candidates at specific commits. It checks root license, terms, notice and README files. Explicit MITNC license metadata and indexed additional license declarations paired with a listed LICENSE-MITNC file count as card evidence. Missing evidence preserves previous labels with a recheck flag and excludes those rows from current totals. A first observation is not a license-change date. A catalog pass counts metadata entries, not full file reviews. The search may miss nonstandard clauses, nested files and private data. Downloads are rolling 30-day repository counts, not evidence of training use.

## Run

Use Node 22+ and npm install, then npm run dev. GET /api/data returns rows, history, observations and coverage. The storage field distinguishes the bundled snapshot from PostgreSQL. Rows contain identifier, license category (0 unconfirmed, 1 MITNC, 2 custom), likes, file, observed time, recheck flag, downloads, revision, license file count README count and evidence type (index 10). Count only rows with a nonzero category and a false recheck flag. Times use Unix milliseconds.

Configure DATABASE_URL for Neon in production. Set the trusted GitHub repository ID and deployment audience in pages/api/data.js for your own installation. Use a complete, cursor-free starting snapshot. The first authenticated GET initializes an empty database from the deployment snapshot. The published source contains an older sample. Live results are served by the API only.

Both jobs run in this repository. The incremental directory refresh is scheduled at minute 17 of each hour. GitHub may delay scheduled starts.

Run python3 scanner/scan.py in .github/workflows/refresh.yml on main via schedule or workflow_dispatch with contents: read and id-token: write. Set TRACKER_URL to the HTTPS origin of the deployment. GitHub Actions provides the short-lived identity. Keep database credentials on the server. The public response omits the catalog cursor and pending repository IDs. coverage.incremental reports attempts, readable manifests, files and failures. The refresh uses a five-minute overlap, retries inaccessible items up to three times after the pass, and advances coverage.delta only after draining the window. The first checkpoint is saved after 20 attempts and subsequent batches contain up to 100. A later run resumes an unfinished window before starting a new one.

## Repository license scan

The independent audit.yml workflow checks public repositories in descending creation order without a keyword filter. Each segment resumes its database checkpoint for up to 330 minutes. A separate job dispatches the next segment immediately after success and disables audit.yml once the catalog is exhausted. A six-hour recovery schedule covers failed runs until completion. The audit has a separate concurrency group and cannot cancel an incremental refresh. It uses GitHub OIDC for /api/audit. The public endpoint returns aggregate progress only. The hourly refresh fetches potential matches privately and checks them again before inclusion. No result files are committed by either job.

A processed entry is a repository attempt. A listed entry has a readable file manifest. The scan reads matching root license, copying, terms notice and README files at a specific SHA, skipping files above 600 KB and LFS pointers. Unavailable manifests and unread files are tracked separately. Catalog changes can affect counts. The last full metadata pass provides an approximate denominator. The finish estimate uses elapsed time including scheduler gaps.

Run tests with python3 -m unittest discover -s scanner.

The expanded pass keeps the previous license-only checkpoint privately and carries forward candidates. It starts a new progress counter because previously visited repositories still need README review. Never sum the two counters. A failed repository is retried after 100, 500 and 1,500 further entries respectively, or during final queue drainage. The API exposes retryPending, retried, unverified (repositories still missing a manifest or at least one file after retries), noDocs (no recognized root files) and cards (readable READMEs). A repository can have both positive evidence and unread files. Incremental statistics cover only the current window. Rules recognize selected explicit English and Chinese restrictions. A restriction stated on a card can apply to software distributed through a dataset repository.
