# RESERVE Link for Stray

Disabled until Dakoda explicitly authorizes the mailbox. Do not reuse FORGE permissions. Never use the Bill Tracker as a mailbox.

## Owner setup after authorization

1. In a dedicated Google Cloud project enable Google Sheets API. Create a dedicated service account without project roles or domain delegation. Create its JSON key once on a trusted computer. Transfer it privately to the Pi and install at /etc/reserve/google.json, root mode 0600. Remove staging copies securely. Rotate or revoke it in IAM if exposed. Systemd delivers it through LoadCredential.
2. Create a restricted Google spreadsheet. Share only that file with the service account as Editor. Connect Stray using the owner's approved Google Sheets account. Every editor can submit commands and change receipts. Disable link sharing and never store credentials in cells.
3. Create Commands with A1:F1 containing id, protocol, action, payload, expected_revision, submitted_utc. Receipts A1:G1 contains id, result, revision, record_id, processed_utc, error, response. Status A1:B1 contains key, value. Set A2:A5 to protocol, state, checked_utc, revision and B2 to reserve-link/1.
4. Put SHEET_ID=<spreadsheet ID> in /etc/reserve/link.env as root mode 0600. Start reserve-link.service on the system installation. Check the Pi and Status heartbeat every 30 seconds. Treat a heartbeat older than 150 seconds as stale. Verify a health command before enabling writes. Stop the worker and revoke sharing to disconnect.
5. Pause submissions before 2,000 rows. Reconcile every receipt and archive privately, switch to an empty sheet with the same headings and limit access to the same identities. Keep the SQLite receipt history. Reconcile any gap after a restore before restarting polling.

## Command contract

Append one complete RAW row for an explicit user request. Use a fresh lowercase UUID, reserve-link/1, action, JSON payload string, current integer revision from Status, ISO 8601 UTC timestamp. Keep payload under 2048 characters. Never edit or sort previous rows. Never infer an amount, year, status or duplicate name. Do not include bank identifiers. All amounts are nonnegative integer cents. Dates are calendar year, month 1–12 and day 1–31. Names are matched case-insensitively within a year. Select exactly one of id or name where a selector is required.

|Action|Payload|
|---|---|
|health|{}|
|summary|year, month. Returns only monthly totals in cents and counts of unknowns and forecasts.|
|add_bill|year, month, name, amount, day. Creates a recurring line with only this month's amount recorded.|
|amount|year, month, selector, amount|
|due|year, month, selector, day for that month|
|status|year, month, selector, status and optionally amount|
|income|year, month, selector, amount. A new name creates an income line.|

Example fictional status payload

```json
{"year":2026,"month":12,"name":"Water","amount":8556,"status":"cleared"}
```

Statuses are unmarked, cleared, partial, pending, moved and forecast. The Pi processes up to five commands per poll. Only a matching saved receipt with record ID and revision confirms a write. A read receipt confirms a scoped response. Missing is pending. On timeout recheck both tabs and reuse the identical ID only for the identical request. SQLite returns the original outcome for a repeated ID, even after restart. Rejected rows require review and a new ID after correction. No arbitrary queries, deletion, funds movement or payment actions. Keep the sheet private because even individual amounts and summaries are sensitive.
