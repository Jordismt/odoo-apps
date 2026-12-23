from odoo import api, models, _
from odoo.exceptions import UserError


class CostReport(models.AbstractModel):
    _name = 'report.jcs_supplier_cost_guard.cost_report'
    _description = 'Cost changes by product and supplier'

    @api.model
    def _get_report_values(self, docids, data=None):
        rows = self.env['jcs.cost.history'].browse(docids)
        rows.check_access('read')
        if not rows or len(rows) > 1000:
            raise UserError(_('Select between 1 and 1,000 cost records.'))
        groups = rows.grouped(lambda r: (r.company_id, r.company_currency_id, r.product_id, r.partner_id))
        return dict(doc_ids=rows.ids, doc_model=rows._name, docs=rows, groups=groups)
