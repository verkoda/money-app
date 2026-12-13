# RESERVE — v0.0.1

Ledger-first household finance prototype. Built around the existing annual workbook workflow, not a generic budgeting workflow.

## Launch

Open `index.html` in a modern browser. To host on GitHub Pages, choose Settings → Pages → Deploy from a branch → main → / (root).

## Workflow

- Ledger: edit a month’s amount, reconciliation status, optional paid amount, due-day override and notes.
- Annual: twelve month columns, annual totals, income rows and monthly summary calculations.
- Calendar: month/agenda, named line items and amounts, payment statuses, landscape browser print/PDF and monthly ICS export. Unschedulable items remain listed separately.
- Debt: manually maintain balances, payment amounts, limits and APR.
- Trends: annual averages across populated months, including forecast values.
- Data: local browser storage, JSON backup/import, blank-ledger mode and light/dark appearance.

## Accounting rules

Gross pay = recorded income; Gross Bills = included expense lines; After Bill Pay = gross pay less Gross Bills. Debt payments are a subset of included expenses, never an extra deduction. After Bill Pay is not an available account balance. Apple subscriptions that are charged directly to checking are independent bills and must be included even when there is also an Apple Card payment. Exclude a detail line only when explicitly intended to prevent actual double counting. Blank amounts remain unknown; zero is an explicit numeric amount. Forecasts are distinguished from confirmed payment statuses. Annual renewals appear only in their scheduled month. Annual totals cover all twelve months. Preserve historical source values and flag source formula inconsistencies during migration, rather than silently rewriting them.

Status vocabulary: unmarked; paid in full and cleared; partially paid; paid in full and pending; moved to second account; forecasted amount.

## Privacy and prototype boundaries

This public repository contains fictional examples only. No actual workbook data, credentials, bank connection or remote database. User-entered values remain in browser storage; exported backups, PDFs and ICS files may contain private financial data. Browser storage is not encrypted or shared between devices. Do not commit personal data to this repository.

0.0.1 does not yet import the source workbook, synchronize household devices, provide full debt-payoff projections, or calculate actual remaining balance for partially paid bills. The calendar's not-cleared figure represents full scheduled amounts, not an unpaid-balance calculation. Browser printing may use extra pages for busy calendars. Calendar entries without valid dates are omitted from ICS and shown separately in the app/print view. Manual browser and device testing is still required.

## Version

0.0.1 — initial ledger-first prototype.
