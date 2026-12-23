# Frequently asked questions and support

**Why is an earlier purchase missing?** The reference must be dated and confirmed, with the same company, supplier and variant. Packaging must represent the same physical quantity. Cancelled orders, ambiguous equivalent lines and missing exchange rates can prevent a result. Use **Recalculate** to refresh.

**Why is the dashboard empty after installation?** RFQs read the confirmed purchase orders immediately. Analytics read the persistent cost history. Confirm a purchase or have a manager reconstruct existing history.

**How do I compare prices across companies?** Select one enabled company in the dashboard or comparison form. The history list can show several permitted companies. Use the currency column to interpret each row.

**Does a cost approval confirm the order?** The approval records a manager’s decision. Confirmation remains a separate Purchase operation and follows Odoo’s own workflow.

**How are emails sent?** An administrator must enable email on a specific rule. Odoo’s outgoing mail queue sends it to the designated internal reviewer. Use the normal **Technical → Emails** screen to troubleshoot delivery.

**Why does PDF fail while spreadsheets work?** PDF uses Odoo’s wkhtmltopdf installation and report assets. Confirm that the Odoo worker can reach the configured internal report URL and fetch the asset bundles.

**How do I ask for support?** Open a support request with Jordi Casanova through the module purchase on Odoo Apps. Include the Odoo edition and build, the module version, enabled companies, relevant roles, expected and actual output, and a sanitized example or screenshot. Remove credentials, tokens and sensitive commercial records.
