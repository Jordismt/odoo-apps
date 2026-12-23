# Configuration and buyer manual

## Read an RFQ

Open **Purchase → Orders → Requests for Quotation**. Select the supplier and variant, then set the quantity, unit, price, taxes and discount. Leave the edited cell. The summary shows the sum of positive increases and the number of affected lines. Lower prices do not offset increases. Use the list settings to show current net price and unit change. The reference column links back to a confirmed order. The line form also displays the comparison.

**Recalculate** saves pending edits through the standard object-button flow and refreshes the comparison and applicable alerts. Use it after an exchange rate, policy or another purchase changes while the form is open. An idle browser does not receive live changes from other sessions. Confirmation rechecks the current conditions on the server.

For example, a net price of 12 on ten units previously bought at 10 gives a 20% rise and an estimated extra cost of 20 in order currency. The calculation excludes line taxes and includes line discounts. It does not allocate freight, rebates outside the line or other landed costs.

| Result | How to interpret it |
| --- | --- |
| Price increase, price decrease or stable | The difference for the full quantity is rounded in the order currency. |
| No history | There is no confirmed dated purchase in the comparison scope. |
| Different quantity or unit | No equivalent physical quantity was found. Check packaging and volume breaks. |
| Zero baseline | The absolute increase is available. There is no defined percentage. |
| Multiple reference lines | Two or more equivalent lines occur on the latest matching order. Review them individually. |
| Missing exchange rate | Add a valid dated rate and recalculate. No estimate is made with a speculative rate. |
| Search limit reached | A complete comparison could not be established within the lookback window. |
| Invalid price or quantity | Check nonpositive quantities, missing units and negative net prices. |
| Not applicable | Sections, notes, down payments, cancelled documents or incomplete input. |

A zero extra cost alone never establishes that a line is safe. Check the status as well.

## Set cost rules

A Purchase Administrator opens **Purchase → Supplier Cost Guard → Cost rules** and creates a named rule. Select a company and an active internal purchase manager who can access that company. The reviewer receives optional notifications. Any authorized Purchase Administrator with access to the order can decide a pending request.

- Leave the supplier, variant and category empty for a general policy. Filled conditions must all match the same line. Category means the exact category. All matching policies apply independently.
- Set one or more strictly positive thresholds. A zero value disables that test. Exceeding any threshold triggers the rule. The percentage uses the comparable net unit price. The monetary unit increase uses the ordered unit and company currency. The total uses the entire order’s positive extra cost when the scope matches.
- **Internal alert** records a review item and sends an Odoo bus notification to the active reviewer. **Schedule activity** assigns a To Do on the order with automatic email notification suppressed. **Queue email** explicitly adds a message for the reviewer to Odoo’s outgoing queue. Verify the reviewer's email address and SMTP configuration first. No vendor is selected by this module.
- **Require approval** blocks confirmation on a threshold breach. It also covers missing conversion data, different quantities, invalid or ambiguous comparisons and exhausted search windows. First purchases have no price comparison. A zero baseline needs an absolute threshold to detect the increase.
- Archive a rule to disable it. Existing open forms and alerts are evaluated again on the next economic edit or manual recalculation. For an already queued email, use Odoo’s normal mail queue administration.

## Review a purchase

Save the RFQ and select **Request approval**. A manager opens **Pending cost approvals**, reviews the evidence and chooses **Review costs**. Enter the reason and approve or reject. The **Cost decisions** tab records the actor, time, reason and invalidation events. A rejected request can be submitted again. A material edit invalidates the signed conditions. Recalculate and resubmit if a previously approved reference changed.

Approval leaves the document in Odoo’s usual purchase workflow. The buyer still confirms, and Odoo’s own double validation may still apply. If editing a confirmed purchase would require a new authorization, follow the standard cancellation and reopening process where Odoo permits it. Never cancel a received or invoiced order just to bypass a warning. A manager can mark a cost alert reviewed independently of purchase approval.

## History and dashboard

Each confirmed product line has one current snapshot. Economically different versions supersede the previous record. Cancelled and superseded records remain available by removing the **Current** filter. The original source label remains if the order is later deleted. Historical backfill reads currently confirmed, dated orders in batches of 100. It cannot recover prior edits, removed lines or past users. Rebuilt rows have a distinct origin and no inferred actor.

To automate backfill, an administrator can enable **Supplier Cost Guard · Reconstruct purchases** under **Settings → Technical → Scheduled Actions**. It runs one batch per hour by default. Disable it after migration if desired. The interactive history button works on eligible orders in the enabled companies, independently of the visible history selection.

**Cost overview** shows current snapshots for one enabled company. Filter by supplier, variant, category and dates. Dates use the user time zone and refer to confirmation, alert creation or RFQ order date according to the measure. Counts of variants and suppliers are distinct. Unconvertible records are counted separately from money. The monthly chart displays up to 12 months with purchases. Product and supplier rankings show up to eight entries. Select a value, bar, product or supplier to see its source lines. Supplier totals depend on the product mix and quantity.

**Increases by variant and supplier** uses the first enabled company and includes only current, converted increases. Switch between graph, pivot and list. Net spend here covers the increased lines only.

## Compare suppliers and estimate margins

Open **Supplier comparison and margins**. Select a variant, quantity, unit, company and valuation date. Choose the supplier to measure savings against, if relevant. Enter an optional net sale price per selected unit in company currency. The company target defaults to 30% and can be changed under **Purchase → Configuration → Settings**. Change the input for an individual simulation without changing the default.

Choose **Compare costs**. Each supplier row includes the date and sample count. Use the column selector for minimum and maximum. **Sources** opens the underlying purchases, with their original prices, currencies, discounts and quantities. A missing savings comparison or second observation leaves the corresponding value blank. Negative margin movement is highlighted. The target sale price uses gross margin on sales, not markup on cost. Check freight, terms, lead times and quality independently. These simulations do not change product prices, inventory valuation, invoices or accounting entries.

## Export and print

Filter the cost history or open it from a dashboard result. Select rows, including all matching rows if appropriate. In **Actions**, choose **Cost history · Excel** or **Cost history · CSV**. Odoo export permission is required. Each download is limited to 10,000 rows. CSV uses UTF-8 with a BOM, semicolons and localized numeric formatting. Excel stores quantities and amounts as numbers.

Use **Print → Cost changes by product and supplier** for a PDF of up to 1,000 selected records, grouped by company, currency, variant and supplier. Totals exclude cancelled and superseded entries and rows with missing conversion rates.
