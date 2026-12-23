import base64
import csv
import re
from io import BytesIO, StringIO

import xlsxwriter

from odoo import api, fields, models, _, Command
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_datetime, formatLang


def safe_cell(value):
    if isinstance(value, str) and re.match(r'^[\s\x00-\x1f\ufeff]*[=+@＝＋－＠-]', value):
        return "'" + value
    return value


class HistoryExport(models.Model):
    _inherit = 'jcs.cost.history'

    def export_data(self, fields_to_export):
        data = super().export_data(fields_to_export)
        data['datas'] = [[safe_cell(cell) for cell in row] for row in data['datas']]
        return data

    def _check_export(self):
        self.check_access('read')
        if not (self.env.is_admin() or self.env.user.has_group('base.group_allow_export')):
            raise AccessError(_('Export permission required.'))
        if not self or len(self) > 10000:
            raise UserError(_('Select between 1 and 10,000 rows.'))

    def action_cost_export(self, kind):
        self._check_export()
        if kind not in ('xlsx', 'csv'):
            raise UserError(_('Unknown file type.'))
        download = self.env['jcs.cost.export'].create({'kind': kind, 'history_ids': [Command.set(self.ids)]})
        return {'type': 'ir.actions.act_url', 'target': 'download',
                'url': f'/web/content/jcs.cost.export/{download.id}/content/costs.{kind}?download=true'}

    def _export_costs(self, kind):
        self._check_export()
        names = ['company_id', 'source', 'date', 'partner_id', 'product_id', 'quantity', 'unit_id',
                 'discount', 'taxes', 'currency_id', 'reference_id', 'previous', 'price', 'difference',
                 'change', 'extra', 'company_currency_id', 'company_extra', 'status', 'origin', 'state']
        meta = self.fields_get(names, ['string', 'selection'])
        rows = [[meta[key]['string'] for key in names]]
        for row in self:
            values = []
            for key in names:
                value = row[key]
                if key == 'company_extra' and not row.converted:
                    value = ''
                elif key in ('change', 'previous', 'difference') and row.status not in (
                        'increase', 'decrease', 'stable') and not (row.status == 'zero' and key != 'change'):
                    value = ''
                elif key == 'date':
                    value = format_datetime(self.env, value)
                elif isinstance(value, models.BaseModel):
                    value = value.display_name or ''
                elif 'selection' in meta[key]:
                    value = dict(meta[key]['selection']).get(value, '')
                elif isinstance(value, float) and kind == 'csv':
                    precision = row.currency_id.decimal_places if key == 'extra' else (
                        row.company_currency_id.decimal_places if key == 'company_extra' else 6)
                    value = formatLang(self.env, value, digits=precision, grouping=False)
                else:
                    value = value if value is not False else ''
                values.append(safe_cell(value) if isinstance(row[key], (str, models.BaseModel)) else value)
            rows.append(values)
        if kind == 'csv':
            buf = StringIO()
            csv.writer(buf, delimiter=';', quoting=csv.QUOTE_ALL).writerows(rows)
            return buf.getvalue().encode('utf-8-sig')
        buf = BytesIO()
        with xlsxwriter.Workbook(buf, {'in_memory': True, 'strings_to_formulas': False,
                                       'strings_to_urls': False}) as book:
            sheet = book.add_worksheet('Supplier Cost Guard')
            style = book.add_format({'bold': True, 'bg_color': '#16464A', 'font_color': '#FFFFFF'})
            sheet.freeze_panes(1, 2)
            sheet.set_column(0, len(names) - 1, 24)
            for i, values in enumerate(rows):
                sheet.write_row(i, 0, values, None if i else style)
            sheet.autofilter(0, 0, len(rows) - 1, len(names) - 1)
        return buf.getvalue()


class CostExport(models.TransientModel):
    _name = 'jcs.cost.export'
    _description = 'Download purchase costs'

    history_ids = fields.Many2many('jcs.cost.history', required=True)
    kind = fields.Selection([('csv', 'CSV'), ('xlsx', 'Excel')], required=True)
    content = fields.Binary(compute='_compute_file', compute_sudo=False, attachment=False)

    @api.depends('history_ids', 'kind')
    def _compute_file(self):
        for wizard in self:
            wizard.check_access('read')
            wizard.content = base64.b64encode(wizard.history_ids._export_costs(wizard.kind))
