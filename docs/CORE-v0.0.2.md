# RESERVE Core — v0.0.2 deployment brief

Status: implementation and Pi acceptance testing required. The existing v0.0.1 is a browser-local prototype, not the production financial database.

## Goal
Host RESERVE on the existing shopbrain Pi alongside FORGE, independently of it. Preserve the workbook-first annual/monthly reconciliation workflow, not a generic budgeting app. Keep actual financial data, exports, credentials and backups out of Git (the repository is currently public). Make the repo private before production if possible; do not use GitHub Pages for the private instance.

## Architecture and isolation
- Lightweight Python API + SQLite, static mobile-first web UI. Reuse the present index.html functionality as a baseline, not a rewrite of the accounting workflow. Use only a modest footprint on the Pi 3B.
- Dedicated unprivileged service/user or explicitly isolated service account, checkout/release directories, data directory, environment file, logs, systemd services and timers. Inspect FORGE configuration first; do not modify its processes, ports, database, Google credentials or tunnel configuration.
- Store the authoritative reserve.db outside the git checkout, with directory mode 0700, restricted file permissions, WAL/busy timeout and transactional writes. Schema migrations must be versioned and tested; use integer cents for financial values; preserve null vs 0.
- Bind backend to loopback only; use existing Tailscale Serve HTTPS on an unused port (8443 is only a candidate). Never enable Funnel, public ingress or router forwarding. Verify the tailnet access policy restricts this service to intended users/devices. No public unauthenticated financial API. Verify HTTPS origin, CSRF protection and authorization for writes; restrict Host/Origin and no permissive CORS. No data in URL query strings or logs; no external assets/analytics. No-cache private responses.
- One source of truth: Pi database. Browser cache is not authoritative. Use revision-aware mutations or If-Match, atomic writes, validation, stable record IDs and explicit conflict handling; never silently overwrite newer data. No demo data in live database by default. Explicit import from existing v0.0.1 local backup only. No auto-copy from browser storage.
- App version and database revision are separate. Display deployed version in settings and visible footer. Server health/status should report only nonsensitive operational information.

## Persistence and backups
- Live DB remains on Pi storage. Identify the actual external 3 TB disk UUID, mount path, ownership, filesystem and available capacity with the user; do not assume a path or reformat anything.
- SQLite online backup API (not copying a live WAL database) to timestamped snapshots, atomic rename, verify integrity_check and restore into a temporary location. Nightly backups with a proposed 7 daily / 4 weekly / 6 monthly retention; also pre-update and pre-import backup. Restrict access, encrypt off-device copies if applicable.
- Backup target must be verified as mounted and match intended device; if disconnected, report failure and retain recent local snapshot. Never write to an unmounted mountpoint or delete unrelated files. Do not prune last verified good backup. Secondary encrypted copy on another physical device is recommended; a disk attached to same Pi is not off-site disaster protection.
- Restore instructions and a tested restore are acceptance requirements.

## Automatic software delivery
- Follow FORGE's proven pattern: separate systemd timer checking GitHub main about every 60 seconds. Use read-only deploy key for a private repo, no shared secrets in Git.
- Release staging in a separate worktree/directory; acquire lock, fetch only, verify commit, run tests and dependency validation, snapshot DB before migrations, atomically switch current release, restart only reserve.service, health check and roll back on failure. Avoid resetting dirty live checkout or changing FORGE.
- Publish version/build manifest from deployed commit, cache busting/no-cache version poll, update banner or safe automatic reload when no editor or unsaved changes are active. Preserve state, avoid replaying mutations on refresh. Record deployed commit and revision. Keep last known-good release.
- Updates must work when Mac is offline; no Codex running continuously required for routine version updates. Codex is needed for initial installation and future engineering, not runtime polling.

## Ledger and accounting contract
- Month view and twelve-column annual matrix with frozen labels, month/year controls and instant edit of line item amount/status/notes. Preserve historical 2020–2027 structure; multiple paychecks/supplemental income, annual renewals, per-month variable amounts and due dates, line-item histories, debt accounts, averages. Never infer a bank balance from After Bill Pay.
- Statuses: unmarked; paid in full & cleared; partially paid; paid in full & pending; moved to second account; forecast. Distinguish forecast from actual, blank from zero, scheduled from actually cleared. Optional amount paid is separate from scheduled amount.
- Gross Bills counts each included expense once. Apple subscriptions charged directly to checking are independent expenses included by default alongside Apple Card payments. Exclude a detail entry only when explicitly identified as not an independent cash outflow. Total Debt is a subset, not an additional deduction. Gross Pay = recorded income; After Bill Pay = income minus gross bills. Annual sums use 12 months. Preserve source historical snapshots and flag formula inconsistencies rather than quietly rewriting them.
- No real bank connection or automatic payment actions.

## Calendar export and AirPrint
- Generate an actual PDF (not only a browser print dialog) on the Pi with landscape US Letter layout, month/year header, name + amount inside each date, multiple lines stacked, status labels/legend, due-date exceptions section and totals. Avoid clipping; use additional pages or continuation rows if necessary. Unknown amounts shown as unknown, forecast shown as estimate. No account balances or account identifiers by default. No public download URLs; stream private PDF response with no-store.
- iPhone Safari: tap Export PDF, open native PDF viewer, Share → Print → select AirPrint printer. Verify on iPhone; printer must be reachable. Keep ICS and agenda view optional.
- PDF output should be readable in grayscale and retain every applicable scheduled line item. Paid rows remain visible. Test busy months, annual renewals, invalid dates, leap year.

## Import/export and historical migration
- CSV import: support long format year,month,name,kind,amount,due_day,status,annual_month,include_in_gross_bills,debt,notes; offer downloadable blank template. Preview/validate, map column names, show errors and duplicate conflicts, require explicit commit, transactionally apply and return counts. Never import invalid values silently. Preserve blank vs 0 and avoid duplicate rows on replay. Support JSON backup from prototype.
- Workbook's annual tabs use wide matrix formats, and older years differ; CSV does not retain cell fill colors, notes, formulas or multiple sheets. Prefer one-time local XLSX export from Google Sheets for full fidelity: parse per-year month headers, values, status colors, notes, annual date rules, CC Tracker and Averages; preserve historical snapshots and flag mismatches. Never include workbook in repo. No automatic changes to existing Google Sheet. Migration preview and pre-import backup required.
- XLSX or CSV export for human-readable recovery; JSON full-fidelity backup. Database is authoritative after user-approved cutover; do not maintain two writable masters.

## RESERVE Link / Stray
- Separate private Google Sheets mailbox, not the financial database, modeled on FORGE Link. Tabs Commands, Receipts, Status; reuse proven polling/authentication pattern only, with separately scoped credentials and service account access. No Mac dependency or publicly exposed Pi endpoint.
- Commands carry stable UUID/idempotency key, schema version, action, validated payload, expected database revision, submitted timestamp. Allowlisted read/update actions only. Resolve unambiguous year/month/record ID; no arbitrary SQL, shell, payments, account transfers, or deletion by default.
- Process each command atomically, record command ID and outcome with DB revision/record ID; retries return same receipt. Reject stale revisions, ambiguous matches, malformed commands. Receipts include status, revision, record ID, error if any. Provide status heartbeat. Minimize sensitive data in mailbox and receipts; avoid storing full financial history or private exports there. Read requests return only requested scope if enabled. Explicit user permission before configuring/sharing mailbox. Document actual columns and protocol for Stray, verified acceptance command and duplicate replay.
- Start with update amount/status and add bill (explicit fields). Expand read-only summary/calendar requests later. Never make up a successful receipt.

## Interface identity
- Distinct from EXPO graphite/amber and FORGE forest/sage. Proposed blackberry/plum base #211A2D, elevated #30253E, warm pearl #F4EDE8, muted rose #D7A3B6, lavender #B9AEDB. Status colors remain semantically distinct with readable text/labels. Light mode uses pearl with plum ink and rose accents.
- Use familiar EXPO/FORGE interaction patterns: clear page titles, predictable navigation, compact controls, quick editing, accessible touch targets, clear status, visible version, no unnecessary confirmation for ordinary edits. Retain monthly ledger, annual matrix, calendar, debt, trends, data/settings.
- Icon direction: simple ledger/R monogram in blackberry with pearl and rose. See assets/reserve-icon.svg. Generate 180px Apple touch icon and 192/512px PNG maskable PWA icons from vector; add manifest and iOS metadata, verify home-screen install and safe-area layout. Do not store sensitive data in service-worker cache.

## Acceptance before live import
1. FORGE still healthy, RESERVE private HTTPS accessible from authorized devices only, no public endpoint.
2. Create fictional record on phone; Mac reads identical record; refresh and service reboot retain it; conflicting updates detected.
3. Correct totals including direct Apple subscriptions, statuses, null/zero, historical year and annual scheduling.
4. PDF download and iPhone Share/Print verified; no clipping or omitted lines.
5. Import preview, validation, duplicate replay, rollback and export tested with fictional data.
6. Backup target verified, snapshot integrity and restore tested. Missing external disk handled safely.
7. Test automatic deployment with harmless version bump, health check, rollback and no data loss; no impact on FORGE.
8. Stray Link accepted receipt with database revision, stable record ID and duplicate replay; user-controlled private sheet.
9. Show exact private URL, deployed version/commit, DB location (no secrets), services/timers, backup location and any blockers. Only then import real workbook.
