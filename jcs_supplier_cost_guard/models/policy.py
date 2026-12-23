import math

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, ValidationError
from markupsafe import escape

from .cost import BUYER, MANAGER, fx


class CostRule(models.Model):
    _name = 'jcs.cost.rule'
    _description = 'Supplier cost rule'
    _check_company_auto = True

    name = fields.Char(required=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company, required=True, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    partner_id = fields.Many2one('res.partner', 'Supplier', check_company=True, ondelete='restrict')
    product_id = fields.Many2one('product.product', 'Variant', check_company=True, ondelete='restrict')
    category_id = fields.Many2one('product.category', ondelete='restrict')
    percent = fields.Float('Increase above (%)')
    amount = fields.Monetary('Unit increase above')
    total = fields.Monetary('Order extra cost above')
    approval = fields.Boolean('Require approval')
    notify = fields.Boolean('Internal alert', default=True)
    activity = fields.Boolean('Schedule activity')
    email = fields.Boolean('Queue email')
    user_id = fields.Many2one('res.users', 'Reviewer', check_company=True, required=True,
                             default=lambda self: self.env.user, domain=[('share', '=', False)])

    @api.constrains('amount', 'percent', 'total', 'user_id', 'company_id', 'approval', 'activity', 'notify', 'email')
    def _check_policy(self):
        for rule in self:
            values = [rule.amount, rule.percent, rule.total]
            if not any(values) or any(x < 0 or not math.isfinite(x) for x in values):
                raise ValidationError(_('Set at least one positive threshold. Zero disables a threshold.'))
            if not (rule.approval or rule.notify or rule.activity or rule.email):
                raise ValidationError(_('Select at least one action.'))
            if not rule._recipient_valid():
                raise ValidationError(_('Select an active purchase manager with access to the company.'))

    def _recipient_valid(self):
        user = self.user_id.sudo()
        return (user and user.active and not user.share and self.company_id in user.company_ids
                and user.has_group(MANAGER) and (not self.email or user.email))

    def _matches(self, order, rates):
        if self.partner_id and self.partner_id != order.partner_id:
            return False
        lines = order.order_line.filtered(lambda l: l.product_id and not l.is_downpayment
                                          and (not self.product_id or self.product_id == l.product_id)
                                          and (not self.category_id or self.category_id == l.product_id.categ_id))
        if not lines:
            return False
        if self.approval and any(l.jcs_cost_status in ('limit', 'rate', 'ambiguous', 'invalid', 'quantity') for l in lines):
            return True
        if self.percent and any(l.jcs_price_change > self.percent for l in lines):
            return True
        if not (self.amount or self.total):
            return False
        rate = fx(order.currency_id, self.currency_id, order.company_id, order.date_order, rates)
        if not rate:
            return self.approval
        return bool((self.total and self.currency_id.compare_amounts(
            order.jcs_total_extra_cost * rate, self.total) > 0) or (
            self.amount and any(self.currency_id.compare_amounts(
                line.jcs_difference * rate, self.amount) > 0 for line in lines)))


class CostAlert(models.Model):
    _name = 'jcs.cost.alert'
    _description = 'Supplier cost alert'
    _order = 'id desc'
    _rec_name = 'order_id'
    _event = models.UniqueIndex('(order_id, rule_id, signature)')

    order_id = fields.Many2one('purchase.order', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one('res.company', required=True, index=True)
    rule_id = fields.Many2one('jcs.cost.rule', required=True, ondelete='restrict')
    user_id = fields.Many2one('res.users', 'Reviewer')
    currency_id = fields.Many2one('res.currency')
    extra = fields.Monetary('Extra cost', aggregator=False)
    signature = fields.Char(required=True)
    activity_id = fields.Many2one('mail.activity', ondelete='set null')
    state = fields.Selection([('open', 'Pending'), ('done', 'Reviewed'), ('closed', 'Obsolete')], required=True)

    def _close(self, state):
        self.sudo().activity_id.unlink()
        self.sudo().write({'state': state})

    def action_reviewed(self):
        self.check_access('read')
        if not self.env.user.has_group(MANAGER):
            raise AccessError(_('Only purchase managers can close alerts.'))
        self.filtered(lambda alert: alert.state == 'open')._close('done')

    @api.model
    def _sync(self, order, rules):
        alerts = self.with_context({}).sudo()
        domain = [('order_id', '=', order.id)]
        if not rules:
            alerts.search(domain + [('state', '=', 'open')])._close('closed')
            return
        signature = order._jcs_signature()
        existing = alerts.search(domain + ['|', ('state', '=', 'open'), ('signature', '=', signature)])
        active = existing.filtered(lambda a: a.signature == signature and a.rule_id in rules)
        (existing - active).filtered(lambda a: a.state == 'open')._close('closed')
        active.filtered(lambda a: a.state == 'closed').write({'state': 'open'})
        for rule in rules - active.rule_id:
            if not (rule.notify or rule.activity or rule.email) or not rule._recipient_valid():
                continue
            user = rule.user_id
            if not order.with_user(user).with_context(allowed_company_ids=[order.company_id.id]).has_access('read'):
                continue
            alert = alerts.create(dict(order_id=order.id, company_id=order.company_id.id,
                                       rule_id=rule.id, user_id=user.id, signature=signature,
                                       currency_id=order.currency_id.id, extra=order.jcs_total_extra_cost, state='open'))
            message = rule.with_context(lang=user.lang).env._('Review purchase costs for %s', order.name)
            if rule.notify:
                user.partner_id._bus_send('simple_notification', {
                    'type': 'warning', 'title': 'Supplier Cost Guard', 'message': message})
            if rule.activity:
                alert.activity_id = order.with_context(mail_activity_quick_update=True).activity_schedule(
                    'mail.mail_activity_data_todo', user_id=user.id, summary=message)
            if rule.email:
                # The sole destination is the validated internal manager, never the vendor.
                self.env['mail.mail'].with_context({}).sudo().create({
                    'email_to': user.email, 'subject': 'Supplier Cost Guard', 'body_html': escape(message),
                    'auto_delete': True})


class CostDecision(models.Model):
    _name = 'jcs.cost.decision'
    _description = 'Cost review log'
    _order = 'id desc'
    _rec_name = 'source'

    company_id = fields.Many2one('res.company', required=True, index=True)
    order_id = fields.Many2one('purchase.order', ondelete='set null', index=True)
    source = fields.Char(required=True)
    user_id = fields.Many2one('res.users', required=True)
    reason = fields.Text(required=True)
    signature = fields.Char(required=True)
    state = fields.Selection([('pending', 'Requested'), ('approved', 'Approved'),
                              ('rejected', 'Rejected'), ('void', 'Invalidated')], required=True)
