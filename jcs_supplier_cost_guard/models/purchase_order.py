import hashlib
import json

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError

from .cost import BUYER, MANAGER, NESTED

ECONOMIC = {"partner_id", "company_id", "currency_id", "date_order", "order_line", "fiscal_position_id", "payment_term_id"}


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    jcs_total_extra_cost = fields.Monetary('Estimated extra cost', compute='_compute_jcs_order_analysis', groups=BUYER)
    jcs_increased_products = fields.Integer('Lines with increases', compute='_compute_jcs_order_analysis', groups=BUYER)

    @api.depends('order_line.jcs_extra_cost', 'order_line.jcs_cost_status',
                 'order_line.price_unit', 'order_line.discount', 'order_line.tax_ids',
                 'order_line.product_qty', 'order_line.product_uom_id', 'order_line.product_id',
                 'partner_id', 'currency_id', 'company_id', 'date_order', 'state')
    def _compute_jcs_order_analysis(self):
        for order in self:
            amounts = order.order_line.mapped('jcs_extra_cost')
            order.jcs_total_extra_cost = sum(amounts)
            order.jcs_increased_products = sum(value > 0 for value in amounts)

    def _jcs_refresh(self):
        lines = self.env['purchase.order.line']
        lines.invalidate_model([name for name in lines._fields if name.startswith('jcs_')])
        self.invalidate_model(['jcs_total_extra_cost', 'jcs_increased_products', 'jcs_requires_review'])

    # Odoo's confirmation timestamp has second resolution. The RFQ id does
    # not define confirmation order when two buyers confirm in the same second.
    jcs_confirmation_rank = fields.Integer('Confirmation sequence', readonly=True, copy=False)
    jcs_history_ids = fields.One2many('jcs.cost.history', 'order_id', groups=BUYER, copy=False)
    jcs_decision_ids = fields.One2many('jcs.cost.decision', 'order_id', groups=BUYER, copy=False)
    jcs_review_state = fields.Selection([
        ('none', 'No request'), ('pending', 'Pending'), ('approved', 'Approved'), ('rejected', 'Rejected')],
        string='Cost review', default='none', readonly=True, copy=False, index=True, groups=BUYER)
    jcs_signature = fields.Char(copy=False, readonly=True, groups=BUYER)
    jcs_requires_review = fields.Boolean('Approval required', compute='_compute_jcs_required', groups=BUYER)

    def _jcs_signature(self, lines=None):
        data = [self.company_id.id, self.partner_id.id, self.currency_id.id, str(self.date_order),
                self.payment_term_id.id, self.fiscal_position_id.id]
        for line in (self.order_line if lines is None else lines).sorted('id'):
            if not line.display_type:
                data.append([line.id, line.product_id.id, line.product_qty, line.product_uom_id.id,
                             line.price_unit, line.discount, sorted(line.tax_ids.ids), line.is_downpayment,
                             round(line.jcs_current_price, 10), line.jcs_previous_line_id.id, round(line.jcs_previous_price, 10),
                             line.jcs_cost_status])
        return hashlib.sha256(json.dumps(data).encode()).hexdigest()

    def _jcs_rules(self):
        return self.env['jcs.cost.rule'].with_context(active_test=True).search([
            ('company_id', '=', self.company_id.id), ('active', '=', True)])

    def _jcs_matching(self, rules):
        rates = {}
        return rules.filtered(lambda rule: rule._matches(self, rates))

    @api.depends('jcs_total_extra_cost', 'order_line.jcs_cost_status', 'state', 'partner_id')
    def _compute_jcs_required(self):
        for company, orders in self.grouped('company_id').items():
            rules = orders[:1]._jcs_rules().filtered('approval') if company else self.env['jcs.cost.rule']
            for order in orders:
                order.jcs_requires_review = order.state not in ('purchase', 'cancel') and bool(order._jcs_matching(rules))

    def _jcs_lock(self):
        self.check_access('write')
        if len(self.try_lock_for_update(allow_referencing=True)) != len(self):
            raise UserError(_('This purchase is being edited. Reload and retry.'))

    def _jcs_log(self, state, reason):
        signature = self._jcs_signature() if state != 'void' else self.jcs_signature
        self.env['jcs.cost.decision'].with_context({}).sudo().create({
            'company_id': self.company_id.id, 'order_id': self.id, 'source': self.name,
            'user_id': self.env.uid, 'reason': reason, 'signature': signature, 'state': state})
        super(PurchaseOrder, self).write({
            'jcs_review_state': 'none' if state == 'void' else state,
            'jcs_signature': False if state == 'void' else signature})

    def _jcs_decide(self, state, reason):
        self.ensure_one()
        self._jcs_lock()
        if not self.env.user.has_group(BUYER) or (state != 'pending' and not self.env.user.has_group(MANAGER)):
            raise AccessError(_('You cannot make this cost decision.'))
        if not isinstance(reason, str) or not reason.strip() or len(reason) > 2000:
            raise UserError(_('Provide a reason of up to 2,000 characters.'))
        self._jcs_refresh()
        if self.state not in ('draft', 'sent', 'to approve') or not self._jcs_matching(self._jcs_rules().filtered('approval')):
            raise UserError(_('This order does not require a cost review.'))
        if state == 'pending':
            if self.jcs_review_state in ('pending', 'approved') and self.jcs_signature == self._jcs_signature():
                raise UserError(_('The current order has already been submitted.'))
        elif self.jcs_review_state != 'pending' or self.jcs_signature != self._jcs_signature():
            raise UserError(_('Submit the current purchase conditions for review first.'))
        self._jcs_log(state, reason.strip())
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    def action_jcs_request(self):
        return self._jcs_decide('pending', _('Cost approval requested'))

    def _jcs_check_confirmation(self):
        self._jcs_lock()
        if not self.env.su and not self.env.user.has_group(BUYER):
            return self.sudo()._jcs_check_confirmation()
        self._jcs_refresh()
        for order in self:
            required = order._jcs_matching(order._jcs_rules().filtered('approval'))
            if required and (order.jcs_review_state != 'approved' or order.jcs_signature != order._jcs_signature()):
                raise UserError(_('Cost approval is required for the current purchase conditions.'))

    def _jcs_sync(self, changed=False, history=False):
        if not self:
            return
        if not self.env.su and not self.env.user.has_group(BUYER):
            # Accounting may create POs and down payments. Read the protected policy
            # only after the parent purchase operation and company access succeeded.
            self.check_access('write')
            return self.sudo()._jcs_sync(changed=changed, history=history)
        self._jcs_refresh()
        policies = {company.id: orders[:1]._jcs_rules() for company, orders in self.grouped('company_id').items()}
        for order in self:
            rules = policies[order.company_id.id]
            matches = order._jcs_matching(rules) if order.state != 'cancel' else rules.browse()
            required = matches.filtered('approval')
            if order.jcs_review_state != 'none' and (
                    order.state == 'cancel' or (order.state != 'purchase' and not required)
                    or (changed and order.jcs_signature != order._jcs_signature())):
                order._jcs_log('void', _('Purchase conditions changed or order cancelled'))
            if changed and order.state == 'purchase' and required and (
                    order.jcs_review_state != 'approved' or order.jcs_signature != order._jcs_signature()):
                raise UserError(_('Cancel and reopen this order to review the new costs.'))
            self.env['jcs.cost.alert']._sync(order, matches)
        if history:
            self.env['jcs.cost.history']._record_orders(self)

    def action_jcs_recalculate(self):
        self.ensure_one()
        self._jcs_lock()
        if not self.env.user.has_group(BUYER):
            raise AccessError(_('Purchase access required.'))
        self._jcs_sync(changed=self.state != 'purchase')
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if any(key.startswith('jcs_') for key in vals):
                raise AccessError(_('Cost review fields are managed by Supplier Cost Guard.'))
            vals['jcs_confirmation_rank'] = 0
            # Never inherit approval data from RPC context defaults.
            if self.env.su or self.env.user.has_group(BUYER):
                vals.update(jcs_review_state='none', jcs_signature=False)
        nested = self.with_context(_jcs_parent=NESTED, _jcs_orders=None)
        orders = super(PurchaseOrder, nested).create(vals_list).with_env(self.env)
        confirmed = orders.filtered(lambda o: o.state == 'purchase')
        if confirmed:
            if confirmed.filtered(lambda o: not o.date_approve or o.sudo()._jcs_rules().filtered('approval')):
                raise UserError(_('Create an RFQ and confirm it through the review workflow.'))
        orders._jcs_sync(history=bool(confirmed))
        return orders

    def write(self, vals):
        if any(key.startswith('jcs_') for key in vals):
            raise AccessError(_('Cost review fields are managed by Supplier Cost Guard.'))
        if not (set(vals) & (ECONOMIC | {'state', 'date_approve'})):
            return super().write(vals)
        self._jcs_lock()
        confirming = vals.get('state') == 'purchase'
        economic = bool(ECONOMIC.intersection(vals))
        if 'date_approve' in vals and (not confirming or any(o.state == 'purchase' for o in self)):
            raise AccessError(_('The confirmation date is set at confirmation.'))
        if confirming:
            if economic:
                raise UserError(_('Save economic changes before confirmation.'))
            self.filtered(lambda o: o.state != 'purchase')._jcs_check_confirmation()
            if any(o.state != 'purchase' for o in self):
                if len(self) > 1:
                    for order in self:
                        order.write(vals)
                    return True
                rank = self.env.ref('jcs_supplier_cost_guard.confirmation_sequence').next_by_id()
                vals = dict(vals, date_approve=fields.Datetime.now(), jcs_confirmation_rank=int(rank))
        was_purchase = any(o.state == 'purchase' for o in self)
        if 'company_id' in vals and any(o.company_id.id != vals['company_id'] and (
                o.sudo().jcs_review_state != 'none' or o.sudo().jcs_history_ids) for o in self):
            raise UserError(_('Create a new RFQ to change the company after review.'))
        nested = self.with_context(_jcs_parent=NESTED, _jcs_orders=tuple(self.ids))
        result = super(PurchaseOrder, nested).write(vals)
        self._jcs_sync(changed=economic or vals.get('state') == 'draft', history=was_purchase or confirming)
        return result

    def button_confirm(self):
        self.filtered(lambda o: o.state in ('draft', 'sent'))._jcs_check_confirmation()
        return super().button_confirm()
