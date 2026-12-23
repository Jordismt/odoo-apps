from collections import defaultdict

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from .cost import BUYER, NESTED, STATUS, equivalent, fx

_COMPUTE = dict(compute='_compute_jcs_cost_analysis', compute_sudo=False, groups=BUYER)
LINE_FIELDS = {'product_id', 'product_qty', 'price_unit', 'discount', 'tax_ids',
               'product_uom_id', 'is_downpayment', 'display_type', 'order_id'}


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    jcs_previous_order_id = fields.Many2one('purchase.order', 'Reference order', **_COMPUTE)
    jcs_previous_line_id = fields.Many2one('purchase.order.line', 'Reference line', **_COMPUTE)
    jcs_previous_price = fields.Float('Previous net', min_display_digits='Product Price', **_COMPUTE)
    jcs_current_price = fields.Float('Current net', min_display_digits='Product Price', **_COMPUTE)
    jcs_difference = fields.Float('Unit change', min_display_digits='Product Price', **_COMPUTE)
    jcs_price_change = fields.Float('Change (%)', digits=(16, 2), **_COMPUTE)
    jcs_extra_cost = fields.Monetary('Extra cost', **_COMPUTE)
    jcs_cost_status = fields.Selection(STATUS, 'Cost status', **_COMPUTE)

    def _jcs_net(self):
        # Rebuild from economic inputs even for an unsaved line or a forged subtotal.
        base = self._prepare_base_line_for_taxes_computation()
        tax = self.env['account.tax']
        company = self.order_id.company_id
        tax._add_tax_details_in_base_line(base, company)
        tax._round_base_lines_tax_details([base], company)
        return base['tax_details']['total_excluded_currency'] / self.product_qty

    def _jcs_candidates(self, order):
        products = self.product_id.ids
        product_set = set(products)
        domain = [
            ('company_id', '=', order.company_id.id), ('partner_id', '=', order.partner_id.id),
            ('state', '=', 'purchase'), ('date_approve', '!=', False),
            ('id', '!=', order._origin.id or 0),
            ('order_line', 'any', [('product_id', 'in', products), ('is_downpayment', '=', False)]),
        ]
        if order.state == 'purchase' and order.date_approve:
            rank = order.jcs_confirmation_rank
            tie = (['|', ('jcs_confirmation_rank', '<', rank), ('jcs_confirmation_rank', '=', False)]
                   if rank else [('id', '<', order._origin.id)])
            domain += ['|', ('date_approve', '<', order.date_approve),
                       '&', ('date_approve', '=', order.date_approve), *tie]
        orders = self.env['purchase.order'].search(
            domain, order='date_approve desc, jcs_confirmation_rank desc nulls last, id desc', limit=501)
        by_product = defaultdict(list)
        for previous in orders[:500]:
            for line in previous.order_line:
                if line.product_id.id in product_set and not line.is_downpayment and not line.display_type:
                    by_product[line.product_id.id].append(line)
        snapshots = self.env['jcs.cost.history'].search([
            ('order_id', 'in', orders[:500].ids), ('product_id', 'in', products),
            ('state', '=', 'current'),
        ]) if orders else self.env['jcs.cost.history']
        return by_product, len(orders) > 500, {row.line_id.id: row for row in snapshots}

    @api.depends('product_id', 'product_qty', 'product_uom_id', 'price_unit', 'discount',
                 'tax_ids', 'price_subtotal', 'display_type', 'is_downpayment',
                 'order_id.partner_id', 'order_id.company_id', 'order_id.currency_id',
                 'order_id.date_order', 'order_id.state', 'order_id.date_approve')
    def _compute_jcs_cost_analysis(self):
        rates = {}
        for order, lines in self.grouped('order_id').items():
            ready = (order and order.state != 'cancel' and order.partner_id and order.company_id
                     and order.currency_id and order.date_order and lines.product_id)
            candidates, capped, snapshots = lines._jcs_candidates(order) if ready else ({}, False, {})
            for line in lines:
                line.jcs_previous_order_id = line.jcs_previous_line_id = False
                line.jcs_previous_price = line.jcs_current_price = line.jcs_difference = 0
                line.jcs_price_change = line.jcs_extra_cost = 0
                line.jcs_cost_status = 'not_applicable'
                if not ready or line.display_type or line.is_downpayment or not line.product_id:
                    continue
                if line.product_qty <= 0 or not line.product_uom_id:
                    line.jcs_cost_status = 'invalid'
                    continue
                current = line.jcs_current_price = line._jcs_net()
                if current < 0:
                    line.jcs_cost_status = 'invalid'
                    continue
                history = candidates.get(line.product_id.id, [])
                matches = []
                for ref in history:
                    if matches and matches[0].order_id != ref.order_id:
                        break
                    if equivalent(ref.product_qty, ref.product_uom_id, line.product_qty, line.product_uom_id):
                        matches.append(ref)
                if not matches:
                    line.jcs_cost_status = 'limit' if capped else ('quantity' if history else 'no_history')
                    continue
                line.jcs_previous_order_id = matches[0].order_id
                if len(matches) != 1:
                    line.jcs_cost_status = 'ambiguous'
                    continue
                ref = line.jcs_previous_line_id = matches[0]
                currency = order.currency_id
                rate = fx(ref.currency_id, currency, order.company_id, order.date_order, rates)
                if not rate:
                    line.jcs_cost_status = 'rate'
                    continue
                snapshot = snapshots.get(ref.id)
                # Retain the observed net cost after a later tax configuration change.
                historical_net = snapshot.price if snapshot else ref.price_subtotal / ref.product_qty
                previous = ref.product_uom_id._compute_price(historical_net, line.product_uom_id) * rate
                if previous < 0:
                    line.jcs_cost_status = 'invalid'
                    continue
                line.jcs_previous_price = previous
                delta = line.jcs_difference = current - previous
                extra = currency.round(delta * line.product_qty)
                line.jcs_extra_cost = max(0, extra)
                if not previous:
                    line.jcs_cost_status = 'zero'
                    continue
                line.jcs_price_change = delta * 100 / previous if extra else 0
                line.jcs_cost_status = 'increase' if extra > 0 else 'decrease' if extra < 0 else 'stable'

    def _jcs_changed(self, creating=False):
        orders = self.order_id
        if self.env.context.get('_jcs_parent') is NESTED:
            if creating and self.env.context.get('_jcs_orders') is None:
                return
            orders = orders.filtered(lambda po: po.id not in (self.env.context.get('_jcs_orders') or ()))
        if orders:
            orders._jcs_lock()
            orders._jcs_sync(changed=True, history=any(o.state == 'purchase' for o in orders))

    @api.constrains('product_id', 'product_qty', 'is_downpayment')
    def _jcs_check_down_payment(self):
        if any(line.is_downpayment and line.product_id and line.product_qty > 0 for line in self):
            raise ValidationError(self.env._('A positive product quantity cannot be marked as a down payment.'))

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines._jcs_changed(creating=True)
        return lines

    def write(self, vals):
        moved = self.env['purchase.order']
        if 'order_id' in vals:
            moved = self.order_id.filtered(lambda order: order.id != vals['order_id'])
            if moved:
                # The standard RFQ merge reassigns draft lines.
                orders = moved | self.env['purchase.order'].browse(vals['order_id'])
                orders._jcs_lock()
                if any(order.state not in ('draft', 'sent') for order in orders):
                    raise UserError(self.env._('Recreate the line on the destination order.'))
        result = super().write(vals)
        if LINE_FIELDS.intersection(vals):
            self._jcs_changed()
            moved._jcs_sync(changed=True)
        return result

    def unlink(self):
        orders = self.order_id
        result = super().unlink()
        if self.env.context.get('_jcs_parent') is not NESTED:
            orders._jcs_lock()
            orders._jcs_sync(changed=True)
        return result
