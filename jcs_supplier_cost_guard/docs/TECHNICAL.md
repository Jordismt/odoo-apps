# Technical maintenance

## Design

- The Purchase models expose computed analysis for unsaved and persisted RFQs. The dependencies include line inputs and order context. The price uses Odoo’s tax base computation. Same-root UoM conversion preserves physical quantity. Rates require real entries at or before the order date for foreign currencies.
- The reference search groups lines per order and examines at most 500 recent candidate orders. A confirmation sequence breaks ties in Odoo’s second-resolution timestamp for new confirmations. Reconstructed purchases with identical timestamps use the persisted order ID when sequence data is absent.
- The ledger and decision models are read-only to purchase users and managers. The ledger records current, superseded and cancelled versions. A partial unique index admits one current row per line. Alert deduplication uses order, rule and purchase-condition signature.
- Approval is checked at server confirmation and at direct state transitions. Field and line mutations are checked independently of the view. Review decisions include a digest of relevant inputs and the comparison. Odoo row locks serialize decisions shared by the same purchase order.
- Global record rules limit cost data by enabled companies. The dashboard aggregates with the requesting user’s ORM environment. Privilege elevation is limited to recording backend events, verifying recipients and enforcing protected policies on standard non-purchase operations. The rule editor is restricted to Purchase Administrators.
- QWeb escapes displayed values. Binary downloads live on transient records and enforce access when rendered. Native history exports and custom spreadsheet exports protect free text from formula interpretation. Custom Excel explicitly disables automatic formulas and hyperlinks.
- The module is transaction-bound. No external service, direct SQL string construction or modification of core is required. Explicit opt-in email uses Odoo’s configured outgoing SMTP service. The ordinary Odoo supplier autocomplete can use the separate IAP service if enabled in the host instance.

## Limits

| Operation | Limit |
| --- | --- |
| Candidate orders per analysis | 500 |
| Historical purchase lines per supplier simulation | 5,000 per selected variant and company up to the valuation date |
| Backfill per run | 100 orders |
| User exports | 10,000 rows |
| PDF | 1,000 rows |
| Dashboard | One company, up to 12 months and 8 rows per ranking |

Purchase history captures observed costs, including the commonly supported case of tax-included prices. It cannot infer retroactive tier rules, freight, rebates outside the line or prior data lost before installation. Backfill treats the currently recorded line inputs and exchange rates as the available historical evidence. Amounts in company currency are frozen in snapshots, so maintain exchange rates before reconstructing. Trend spend is historical net spend. It is affected by purchased quantities and mix. Use the supplier comparison for comparable net unit costs.

Auditing uses standard database transactions and access rules. Database administrators and Odoo superusers must be trusted. Test any third-party replacement of Purchase workflow, record rules or tax calculation before production.

## Run the suite in an isolated database

From the repository root, choose a new unique database name. Use the existing PostgreSQL service.

```bash
docker compose exec -T db createdb -U odoo supplier_guard_test
docker compose run --rm --no-deps -T odoo odoo \
  -d supplier_guard_test --db-filter='^supplier_guard_test$' \
  --max-cron-threads=0 --stop-after-init --without-demo --load-language=es_ES \
  -i jcs_supplier_cost_guard --test-tags=/jcs_supplier_cost_guard
docker compose run --rm --no-deps -T odoo odoo \
  -d supplier_guard_test --db-filter='^supplier_guard_test$' \
  --max-cron-threads=0 --stop-after-init \
  -u jcs_supplier_cost_guard --test-tags=/jcs_supplier_cost_guard
```

The Python suite uses standard Odoo `TransactionCase` and `Form`. PDF content is tested as QWeb HTML in the transaction suite. Exercise the actual PDF via a running test server, where wkhtmltopdf can load assets outside the test transaction.

## References

- [Odoo 19 ORM](https://www.odoo.com/documentation/19.0/developer/reference/backend/orm.html)
- [Odoo 19 access control](https://www.odoo.com/documentation/19.0/developer/reference/backend/security.html)
- [Odoo 19 automated testing](https://www.odoo.com/documentation/19.0/developer/reference/backend/testing.html)
- [Odoo 19 QWeb reports](https://www.odoo.com/documentation/19.0/developer/reference/addons/reports.html)
- [Odoo 19 licenses](https://www.odoo.com/documentation/19.0/legal/licenses.html)
- [Odoo Apps vendor guidelines](https://apps.odoo.com/apps/vendor-guidelines)
