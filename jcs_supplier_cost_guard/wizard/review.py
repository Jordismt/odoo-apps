from odoo import fields, models


class CostReview(models.TransientModel):
    _name = 'jcs.cost.review'
    _description = 'Review purchase costs'

    order_id = fields.Many2one('purchase.order', required=True, readonly=True)
    reason = fields.Text(required=True)

    def action_approve(self):
        self.ensure_one()
        self.check_access('read')
        return self.order_id._jcs_decide('approved', self.reason)

    def action_reject(self):
        self.ensure_one()
        self.check_access('read')
        return self.order_id._jcs_decide('rejected', self.reason)
