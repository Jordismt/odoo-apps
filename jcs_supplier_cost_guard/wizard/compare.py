from collections import defaultdict
from math import isfinite

from odoo import api, fields, models, _, Command
from odoo.exceptions import AccessError, UserError

from ..models.cost import equivalent, fx


class CostCompare(models.TransientModel):
    _name = 'jcs.cost.compare'
    _description = 'Compare suppliers and simulate margins'
    _rec_name = 'product_id'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    product_id = fields.Many2one('product.product', 'Variant', required=True, check_company=True)
    quantity = fields.Float(required=True, default=1, digits='Product Unit')
    unit_id = fields.Many2one('uom.uom', required=True)
    date = fields.Date('Valuation date', required=True, default=fields.Date.context_today)
    partner_id = fields.Many2one('res.partner', 'Savings compared with', check_company=True)
    sale = fields.Monetary('Net selling price per unit')
    margin = fields.Float('Target margin (%)', default=lambda self: self.env.company.jcs_target_margin,
                          required=True)
    excluded = fields.Integer('Excluded lines', readonly=True)
    results = fields.One2many('jcs.cost.result', 'wizard_id', readonly=True)

    @api.onchange('company_id')
    def _onchange_company(self):
        if self.company_id:
            self.margin = self.company_id.jcs_target_margin

    @api.onchange('product_id')
    def _onchange_product(self):
        self.unit_id = self.product_id.uom_id

    @api.onchange('company_id', 'product_id', 'quantity', 'unit_id', 'date', 'partner_id', 'sale', 'margin')
    def _clear_results(self):
        self.results = [Command.clear()]
        self.excluded = 0

    def action_compare(self):
        self.ensure_one()
        self.check_access('write')
        if self.company_id not in self.env.companies:
            raise AccessError(_('Company not enabled.'))
        if (not all(map(isfinite, (self.margin, self.sale, self.quantity))) or not 0 <= self.margin < 100
                or self.quantity <= 0 or self.sale < 0):
            raise UserError(_('Use a positive quantity, a nonnegative sale price and a margin below 100%.'))
        history = self.env['jcs.cost.history'].search([
            ('company_id', '=', self.company_id.id), ('product_id', '=', self.product_id.id),
            ('state', '=', 'current'), ('date', '<', fields.Date.add(self.date, days=1)),
        ], limit=5001)
        if len(history) > 5000:
            raise UserError(_('More than 5,000 purchases. Select an earlier valuation date.'))
        prices, rates = defaultdict(list), {}
        for row in history:
            if row.price <= 0 or not equivalent(row.quantity, row.unit_id, self.quantity, self.unit_id):
                continue
            rate = fx(row.currency_id, self.currency_id, self.company_id, self.date, rates)
            if rate:
                prices[row.partner_id.id].append((row, row.unit_id._compute_price(row.price, self.unit_id) * rate))
        # Two prices for the same quantity in one order have no reliable ordering.
        ambiguous = {row.order_id.id for values in prices.values() for (row, _p), (other, _q)
                     in zip(values, values[1:]) if row.order_id == other.order_id}
        prices = {key: [(row, price) for row, price in values if row.order_id.id not in ambiguous]
                  for key, values in prices.items()}
        prices = {key: values for key, values in prices.items() if values}
        if not prices:
            raise UserError(_('No unambiguous positive prices for this quantity, date and unit.'))
        baseline = prices.get(self.partner_id.id)
        commands = [Command.clear()]
        for supplier, values in prices.items():
            source, current = values[0]
            series = [price for row, price in values]
            previous = series[1] if len(series) > 1 else None
            commands.append(Command.create(dict(
                partner_id=supplier, currency_id=self.currency_id.id, source_id=source.id,
                count=len(series), latest=current, average=sum(series) / len(series),
                low=min(series), high=max(series), change=(current / previous - 1) * 100 if previous else 0,
                savings=max(0, baseline[0][1] - current) * self.quantity if baseline else 0,
                has_baseline=bool(baseline), has_sale=bool(self.sale),
                gross=(1 - current / self.sale) * 100 if self.sale else 0,
                impact=(previous - current) / self.sale * 100 if previous and self.sale else 0,
                suggested=current / (1 - self.margin / 100),
                history_ids=[Command.set([row.id for row, price in values])])))
        self.write({'results': commands, 'excluded': len(history) - sum(map(len, prices.values()))})
        return {'type': 'ir.actions.act_window', 'name': _('Supplier comparison and margins'), 'res_model': self._name,
                'views': [(False, 'form')], 'res_id': self.id, 'target': 'current'}


class CostResult(models.TransientModel):
    _name = 'jcs.cost.result'
    _description = 'Comparable supplier costs'
    _order = 'latest, id'

    wizard_id = fields.Many2one('jcs.cost.compare', required=True, ondelete='cascade')
    partner_id = fields.Many2one('res.partner', 'Supplier')
    currency_id = fields.Many2one('res.currency')
    source_id = fields.Many2one('jcs.cost.history', 'Latest purchase')
    date = fields.Datetime(related='source_id.date')
    history_ids = fields.Many2many('jcs.cost.history')
    count = fields.Integer('Samples')
    latest = fields.Float('Last net', digits=(16, 4))
    average = fields.Float('Mean', digits=(16, 4))
    low = fields.Float('Minimum', digits=(16, 4))
    high = fields.Float('Maximum', digits=(16, 4))
    change = fields.Float('Change (%)', digits=(16, 2))
    has_baseline = fields.Boolean()
    has_sale = fields.Boolean()
    savings = fields.Monetary('Potential savings')
    gross = fields.Float('Margin (%)', digits=(16, 2))
    impact = fields.Float('Impact (pp)', digits=(16, 2))
    suggested = fields.Monetary('Target sale price')

    def action_sources(self):
        self.ensure_one()
        self.check_access('read')
        self.history_ids.check_access('read')
        return {'type': 'ir.actions.act_window', 'name': _('Source purchases'),
                'res_model': 'jcs.cost.history', 'views': [(False, 'list'), (False, 'form')],
                'domain': [('id', 'in', self.history_ids.ids)]}
