# Release validation for 19.0.2.0.0

## Environment and results

| Check | Result |
| --- | --- |
| Odoo 19.0-20261215 Community with PostgreSQL 15 | Official Docker services |
| Upgrade of the initial module | Applied in `jcs_guard_qa_261223` |
| Clean installation and automated suite | 22 tests passed in `jcs_guard_release_261223` |
| Module update and automated suite | 22 tests passed in `jcs_guard_ci_261223` |
| Cold RFQ analysis | 250 edited lines against 1,250 historical lines, 15 SQL queries |
| Translation catalog | 230 messages translated, validated with GNU gettext |
| PDF | HTTP 200, valid PDF, checked with `pdftotext` |
| Spreadsheet downloads | HTTP 200 for both CSV and Excel, validated file signatures |
| Browser | Chrome and Playwright on the separate test server, including desktop and 390 px mobile |

Odoo TransactionCase and Form tests cover price increases and decreases, stable prices, zero baselines, unsaved RFQs, discounts, volume breaks, compatible packaging, taxed prices, missing and available currency rates, variant isolation, simultaneous confirmation timestamps, history backfill, revisions, cancellations, purchase order merge, activity and mail queue behavior, approval and rejection, access boundaries, report rendering, export text safety, dashboard filters and representative volume.

Chrome validated an existing quotation before and after a price edit, the manager approval and Odoo confirmation workflow, and a new unsaved quotation in English and Spanish. The new quotation showed 240.00 in estimated extra cost on the reference purchase of 120 units. The dashboard opened source rows from a bar and ranking and responded to its supplier filter. The supplier comparison displayed source counts, the latest net price, margins and savings. The pivot opened with product and supplier grouping.

## Findings corrected during testing

- Cached totals could still show zero when a reference purchase was confirmed after the draft had first been read. Confirmation and economic writes now refresh computed results.
- New RFQs could omit the order line UoM when the UoM setting was disabled. The form now includes the value invisibly for those users.
- The history partial unique index required flushing the status change before inserting a replacement version.
- QWeb fields needed to be rendered inside table cells. The transactional suite checks HTML while the HTTP test exercises wkhtmltopdf.
- The chart originally rendered equal bar widths and exceeded the width of a mobile viewport. Both were corrected and reviewed against real browser captures.
- Confirmation timestamps may be identical during rapid operations. A separate confirmation sequence records the order of new confirmations.
- The comparison uses the original observed reference net after a later tax configuration change.

Enterprise, Odoo.sh, and interaction with custom third-party Purchase overrides remain unverified. Email was verified through creation of a queue entry, without delivering test mail via SMTP. The final package uses an initial manifest price of €89 and does not include customer data or test databases.
