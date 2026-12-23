# Supplier Cost Guard

An Odoo 19 Purchase extension by Jordi Casanova. See the extra cost of a quotation while editing it, inspect the reference order and review exceptions before confirming. The history, supplier comparison, margin calculator and reporting use local Odoo data.

## Installation and upgrades

1. Back up the target database and filestore before deployment. Test the upgrade in staging. Keep the directory name `jcs_supplier_cost_guard` in an existing addons path.
2. Install Odoo 19 Community with its standard Python requirements, including XlsxWriter. The official image used for validation includes it. PDF generation needs the usual Odoo wkhtmltopdf setup and an HTTP address reachable from the Odoo worker.
3. Restart the Odoo workers with the new Python code. In developer mode update the Apps list. Remove the Apps filter, search for **Supplier Cost Guard**, then install. For an existing installation use **Upgrade** in a maintenance window. Keep all workers on the same release and refresh browser assets.
4. Assign Purchase User or Purchase Administrator to internal users. Open **Purchase → Supplier Cost Guard**. Load Spanish in Odoo and select it in user preferences for the translated interface.
5. Confirm a reference purchase in staging. Create a second RFQ for the same company, supplier, variant and quantity. Change the price and leave the cell. Check the reference, variation and total before saving. Test an approval policy with a buyer and a manager before enabling it in production.

On Odoo.sh, use the normal custom-addon delivery process and verify dependencies, report routing, outgoing mail and the staging build before promotion. No external API or activation key is needed. This is a Python add-on for an installation that accepts server code.

## First use

No policies, approval requirements, email delivery or scheduled backfill are enabled at installation. The live comparison reads earlier confirmed purchases immediately. For historical analytics, a manager can use **Purchase cost history → Reconstruct 100 orders** repeatedly or enable the scheduled action described in the manual. New confirmations populate history automatically.

- [Configuration and buyer manual](docs/USER_GUIDE.md)
- [Guía de configuración y uso en español](docs/GUIA_ES.md)
- [Architecture, test commands and maintenance](docs/TECHNICAL.md)
- [Release validation](docs/VALIDATION.md)
- [FAQ and support](docs/SUPPORT.md)
- [Release notes](CHANGELOG.md)
- [License](LICENSE)

## Compatibility

Validated on Odoo 19 Community, PostgreSQL 15 and the official Odoo Docker image. Depends on Purchase. Enterprise and Odoo.sh have not been tested. Odoo Online does not support installing this Python add-on. Verify custom record rules, currencies, tax customizations and third-party purchase workflows in staging.

The module is distributed under OPL-1. Screenshots were captured from Odoo using test purchases. They illustrate the workflow and do not represent customer results.
