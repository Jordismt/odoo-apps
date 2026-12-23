from datetime import date, datetime, time, timedelta

import pytz
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, ValidationError
from odoo.tools import format_date

from .cost import BUYER


class Dashboard(models.Model):
    _inherit = 'jcs.cost.history'

    @api.model
    def dashboard(self, filters):
        if not self.env.user.has_group(BUYER):
            raise AccessError(_('Purchase access required.'))
        keys = {'company_id', 'partner_id', 'product_id', 'category_id'}
        if not isinstance(filters, dict) or set(filters) - keys - {'start', 'end'}:
            raise ValidationError(_('Invalid filters.'))
        for key in keys & filters.keys():
            if type(filters[key]) is not int or not 0 < filters[key] < 2**31:
                raise ValidationError(_('Invalid filters.'))
        company = self.env['res.company'].browse(filters.get('company_id', self.env.company.id))
        if company not in self.env.companies:
            raise AccessError(_('Company not enabled.'))
        try:
            start, end = [date.fromisoformat(filters[key]) if key in filters else None for key in ('start', 'end')]
            if start and end and start > end or end == date.max:
                raise ValueError()
        except (ValueError, TypeError):
            raise ValidationError(_('Check the date range.')) from None
        zone = pytz.timezone(self.env.user.tz or 'UTC')

        def midnight(day):
            value = zone.localize(datetime.combine(day, time.min)).astimezone(pytz.utc)
            return fields.Datetime.to_string(value.replace(tzinfo=None))

        dates = []
        if start:
            dates.append(('date', '>=', midnight(start)))
        if end:
            dates.append(('date', '<', midnight(end + timedelta(days=1))))
        history = [('company_id', '=', company.id), ('state', '=', 'current')] + dates
        order = [('company_id', '=', company.id)]
        if filters.get('partner_id'):
            order.append(('partner_id', '=', filters['partner_id']))
        lines = []
        for field in ('partner_id', 'product_id', 'category_id'):
            if field in filters:
                history.append((field, '=', filters[field]))
                if field != 'partner_id':
                    lines.append(('product_id.categ_id' if field == 'category_id' else field, '=', filters[field]))
        if lines:
            order.append(('order_line', 'any', lines))
        alerts = [('state', '=', 'open'), ('order_id', 'any', order)]
        alerts += [('create_date', op, value) for _, op, value in dates]
        pending = order + [('jcs_review_state', '=', 'pending'), ('state', 'in', ['draft', 'sent', 'to approve'])]
        pending += [('date_order', op, value) for _, op, value in dates]
        valid = history + [('converted', '=', True), ('company_currency_id', '=', company.currency_id.id)]
        increases = history + [('extra', '>', 0)]
        priced = valid + [('extra', '>', 0)]
        products, vendors = self._read_group(increases, [], ['product_id:count_distinct', 'partner_id:count_distinct'])[0]
        total, count = self._read_group(valid, [], ['company_extra:sum', '__count'])[0]

        def ranking(field, domain):
            rows = self._read_group(domain, [field], ['company_extra:sum', 'company_spend:sum', '__count'],
                                    order='company_extra:sum DESC', limit=8)
            return [dict(id=record.id, name=record.display_name, extra=extra, spend=spend, count=n,
                         domain=domain + [(field, '=', record.id)]) for record, extra, spend, n in rows]

        trend = []
        months = self.with_context(tz=zone.zone)._read_group(
            valid, ['date:month'], ['company_spend:sum', 'company_extra:sum'], order='date:month DESC', limit=12)
        for month, spend, extra in reversed(months):
            first = fields.Date.to_date(month).replace(day=1)
            trend.append(dict(label=format_date(self.env, first, date_format='MMM y'), spend=spend, extra=extra,
                              domain=valid + [('date', '>=', midnight(first)),
                                              ('date', '<', midnight(first + relativedelta(months=1)))]))
        return dict(company=company.id, currency=company.currency_id.id,
                    companies=[dict(id=c.id, name=c.name) for c in self.env.companies],
                    history=history, priced=priced, increases=increases, alerts=alerts, pending=pending,
                    total=total or 0, missing=self.search_count(history) - count, products=products, vendors=vendors,
                    open_count=self.env['jcs.cost.alert'].search_count(alerts),
                    pending_count=self.env['purchase.order'].search_count(pending),
                    trend=trend, ranking=ranking('product_id', priced), suppliers=ranking('partner_id', valid))
