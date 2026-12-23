from odoo import api, fields, models, _
from odoo.exceptions import AccessError

from .cost import MANAGER, STATUS, fx


class CostHistory(models.Model):
    _name = 'jcs.cost.history'
    _description = 'Purchase cost history'
    _order = 'date desc, confirmation_rank desc nulls last, order_id.id desc, id desc'
    _rec_name = 'source'
    _current_line = models.UniqueIndex("(line_id) WHERE state = 'current'")
    _lookup = models.Index('(company_id, product_id, partner_id, date)')

    company_id = fields.Many2one('res.company', required=True, index=True, ondelete='cascade')
    company_currency_id = fields.Many2one('res.currency', required=True)
    product_id = fields.Many2one('product.product', 'Variant', required=True, ondelete='restrict', index=True)
    template_id = fields.Many2one('product.template', 'Product', required=True, ondelete='restrict')
    category_id = fields.Many2one('product.category', index=True)
    partner_id = fields.Many2one('res.partner', 'Supplier', required=True, ondelete='restrict', index=True)
    date = fields.Datetime('Confirmed on', index=True, required=True)
    confirmation_rank = fields.Integer('Confirmation sequence', aggregator=False)
    rate_date = fields.Date('Rate date')
    order_id = fields.Many2one('purchase.order', index=True, ondelete='set null')
    line_id = fields.Many2one('purchase.order.line', index=True, ondelete='set null')
    source = fields.Char(required=True)
    reference_id = fields.Many2one('purchase.order', 'Reference order', ondelete='set null')
    reference_line_id = fields.Many2one('purchase.order.line', 'Reference line', ondelete='set null')
    user_id = fields.Many2one('res.users', 'Recorded by')
    quantity = fields.Float(digits='Product Unit', aggregator=False)
    unit_id = fields.Many2one('uom.uom', required=True, ondelete='restrict')
    discount = fields.Float('Discount (%)', aggregator=False)
    taxes = fields.Char('Taxes at purchase')
    currency_id = fields.Many2one('res.currency', required=True)
    previous = fields.Float('Previous net', min_display_digits='Product Price', aggregator=False)
    price = fields.Float('Current net', min_display_digits='Product Price', aggregator=False)
    difference = fields.Float('Unit change', min_display_digits='Product Price', aggregator=False)
    change = fields.Float('Change (%)', digits=(16, 2), aggregator=False)
    extra = fields.Monetary('Extra cost', aggregator=False)
    company_extra = fields.Monetary('Extra cost in company currency', currency_field='company_currency_id')
    company_spend = fields.Monetary('Net spend', currency_field='company_currency_id')
    converted = fields.Boolean('Exchange rate available')
    status = fields.Selection(STATUS, required=True)
    origin = fields.Selection([('live', 'Live'), ('rebuilt', 'Reconstructed')], required=True)
    state = fields.Selection([('current', 'Current'), ('cancel', 'Cancelled'), ('replaced', 'Superseded')],
                             required=True, index=True)
    signature = fields.Char()

    @api.model
    def _record_orders(self, orders, rebuilt=False):
        if not orders:
            return
        orders.check_access('read')
        # ACLs keep snapshots immutable to RPC, including purchase managers.
        ledger = self.with_context({}).sudo()
        existing = ledger.search([('order_id', 'in', orders.ids), ('state', '=', 'current')])
        by_line = {row.line_id.id: row for row in existing}
        keep, values, rates = set(), [], {}
        for order in orders.filtered(lambda po: po.state == 'purchase' and po.date_approve):
            company = order.company_id
            date = fields.Date.to_date(order.date_order)
            rate = fx(order.currency_id, company.currency_id, company, date, rates)
            for line in order.order_line:
                if not line.product_id or line.display_type or line.is_downpayment or not line.product_uom_id:
                    continue
                signature = order._jcs_signature(line)
                if line.id in by_line and by_line[line.id].signature == signature:
                    keep.add(by_line[line.id].id)
                    continue
                values.append(dict(
                    source=f'{order.name} / #{line.id}', company_id=company.id,
                    company_currency_id=company.currency_id.id, product_id=line.product_id.id,
                    template_id=line.product_id.product_tmpl_id.id, category_id=line.product_id.categ_id.id,
                    partner_id=order.partner_id.id, date=order.date_approve, rate_date=date,
                    confirmation_rank=order.jcs_confirmation_rank,
                    order_id=order.id, line_id=line.id, reference_id=line.jcs_previous_order_id.id,
                    reference_line_id=line.jcs_previous_line_id.id,
                    user_id=False if rebuilt else self.env.uid, quantity=line.product_qty,
                    unit_id=line.product_uom_id.id, discount=line.discount,
                    taxes=', '.join(line.tax_ids.mapped('name')), currency_id=order.currency_id.id,
                    previous=line.jcs_previous_price, price=line.jcs_current_price,
                    difference=line.jcs_difference, change=line.jcs_price_change, extra=line.jcs_extra_cost,
                    company_extra=line.jcs_extra_cost * (rate or 0),
                    company_spend=line.jcs_current_price * line.product_qty * (rate or 0),
                    converted=bool(rate), status=line.jcs_cost_status, signature=signature,
                    origin='rebuilt' if rebuilt else 'live', state='current'))
        obsolete = existing - ledger.browse(keep)
        cancelled = obsolete.filtered(lambda r: r.order_id.state != 'purchase')
        cancelled.write({'state': 'cancel'})
        (obsolete - cancelled).write({'state': 'replaced'})
        if values:
            obsolete.flush_recordset(['state'])
            ledger.create(values)

    @api.model
    def _backfill(self):
        domain = [('state', '=', 'purchase'), ('date_approve', '!=', False),
                  ('order_line', 'any', [('product_id', '!=', False), ('is_downpayment', '=', False),
                                         ('product_uom_id', '!=', False)]),
                  ('jcs_history_ids', 'not any', [('state', '=', 'current')])]
        orders = self.env['purchase.order'].search(domain, order='date_approve, id', limit=100)
        orders = orders.try_lock_for_update()
        self._record_orders(orders, rebuilt=True)
        return len(orders)

    def action_backfill(self):
        if not self.env.user.has_group(MANAGER):
            raise AccessError(_('Only purchase managers can reconstruct history.'))
        count = self._backfill()
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'message': _('Orders reconstructed: %s', count), 'type': 'success',
                           'next': {'type': 'ir.actions.client', 'tag': 'reload'}}}
