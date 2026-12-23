from odoo import Command, fields
from odoo.tests import Form, TransactionCase, tagged
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install')
class TestGuard(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.vendor = cls.env['res.partner'].create({'name': 'Guard QA'})
        cls.product = cls.env['product.product'].create({'name': 'Reel'})
        cls.unit = cls.product.uom_id
        cls.company = cls.env.company

    def make(self, price, qty=10, unit=None, product=None, vendor=None, currency=None, **extra):
        vals = {'product_id': (product or self.product).id, 'product_qty': qty,
                'price_unit': price, 'product_uom_id': (unit or self.unit).id,
                'tax_ids': [Command.clear()], **extra}
        return self.env['purchase.order'].create({
            'partner_id': (vendor or self.vendor).id,
            'currency_id': (currency or self.company.currency_id).id,
            'order_line': [Command.create(vals)],
        })

    def test_live(self):
        base, draft = self.make(10), self.make(15)
        self.assertEqual(draft.order_line.jcs_cost_status, 'no_history')
        self.assertEqual(draft.jcs_total_extra_cost, 0)
        base.button_confirm()
        self.assertEqual(draft.jcs_total_extra_cost, 50)
        form = Form(draft)
        with form.order_line.edit(0) as line:
            line.price_unit = 18
            self.assertEqual(line.jcs_extra_cost, 80)
        self.assertEqual(form.jcs_total_extra_cost, 80)
        self.assertEqual(draft.state, 'draft')
        draft.order_line.price_unit = 8
        self.assertEqual(draft.order_line.jcs_cost_status, 'decrease')
        draft.order_line.price_unit = 10
        self.assertEqual(draft.order_line.jcs_cost_status, 'stable')
        draft.action_jcs_recalculate()
        self.assertEqual(draft.order_line.jcs_previous_order_id, base)

    def test_units_and_discount(self):
        pack = self.env['uom.uom'].create({'name': 'Ten', 'relative_uom_id': self.unit.id, 'relative_factor': 10})
        self.make(20, discount=50).button_confirm()
        self.assertEqual(self.make(120, 1, pack).jcs_total_extra_cost, 20)
        self.assertEqual(self.make(20, 9).order_line.jcs_cost_status, 'quantity')
        self.assertEqual(self.make(20, 0).order_line.jcs_cost_status, 'invalid')

    def test_zero(self):
        self.make(0).button_confirm()
        draft = self.make(3)
        self.assertEqual(draft.order_line.jcs_cost_status, 'zero')
        self.assertEqual(draft.jcs_total_extra_cost, 30)

    def test_revision_and_cancel(self):
        order = self.make(8)
        order.button_confirm()
        self.assertEqual(len(order.jcs_history_ids), 1)
        order.order_line.price_unit = 9
        self.assertEqual(set(order.jcs_history_ids.mapped('state')), {'current', 'replaced'})
        order.order_line.price_unit = 9
        self.assertEqual(len(order.jcs_history_ids), 2)
        order.button_cancel()
        self.assertEqual(set(order.jcs_history_ids.mapped('state')), {'cancel', 'replaced'})
        self.assertEqual(self.make(9).order_line.jcs_cost_status, 'no_history')

    def test_fx_and_taxes(self):
        tax = self.env['account.tax'].create(dict(name='Guard included', amount=20,
            type_tax_use='purchase', price_include_override='tax_included'))
        self.make(12, tax_ids=[Command.set(tax.ids)]).button_confirm()
        self.assertEqual(self.make(11).jcs_total_extra_cost, 10)
        currency = self.env['res.currency'].create(dict(name='QAZ', symbol='Q'))
        draft = self.make(22, currency=currency)
        self.assertEqual(draft.order_line.jcs_cost_status, 'rate')
        self.env['res.currency.rate'].create(dict(currency_id=currency.id, rate=2,
            company_id=self.company.id, name=fields.Date.today()))
        draft.action_jcs_recalculate()
        self.assertAlmostEqual(draft.jcs_total_extra_cost, 20)

    def test_approval_and_alerts(self):
        buyer = new_test_user(self.env, context={'no_reset_password': True}, login='guardbuyer', groups='purchase.group_purchase_user')
        manager = new_test_user(self.env, context={'no_reset_password': True}, login='guardmanager', groups='purchase.group_purchase_manager')
        self.make(10).button_confirm()
        policy = self.env['jcs.cost.rule'].create(dict(name='Company', percent=10, approval=True,
                                                      activity=True, user_id=manager.id))
        draft = self.make(12).with_user(buyer)
        draft.action_jcs_recalculate()
        alerts = self.env['jcs.cost.alert'].search([('order_id', '=', draft.id)])
        self.assertEqual(len(alerts), 1)
        self.assertTrue(alerts.activity_id)
        self.assertFalse(self.env['mail.mail'].search_count([('subject', '=', 'Supplier Cost Guard')]))
        with self.assertRaises(AccessError):
            alerts.with_user(buyer).action_reviewed()
        with self.assertRaises(AccessError):
            policy.with_user(buyer).write({'approval': False})
        with self.assertRaises(AccessError):
            draft.write({'jcs_review_state': 'approved'})
        with self.assertRaises(UserError):
            draft.with_context(_jcs_parent=True).write({'state': 'purchase'})
        draft.action_jcs_request()
        wizard = self.env['jcs.cost.review'].with_user(manager).create({'order_id': draft.id, 'reason': 'Negotiate'})
        with self.assertRaises(AccessError):
            wizard.with_user(buyer).action_approve()
        wizard.action_reject()
        self.assertEqual(draft.jcs_review_state, 'rejected')
        with self.assertRaises(UserError):
            draft.button_confirm()
        draft.action_jcs_request()
        wizard.reason = 'Contract'
        wizard.action_approve()
        draft.order_line.price_unit = 15
        self.assertEqual(draft.jcs_review_state, 'none')
        with self.assertRaises(UserError):
            draft.button_approve()
        draft.action_jcs_request()
        wizard.action_approve()
        draft.button_confirm()
        self.assertEqual(draft.state, 'purchase')
        self.assertEqual(draft.jcs_decision_ids[0].user_id, manager)
        with self.assertRaises(AccessError):
            draft.jcs_history_ids.write({'price': 0})
        with self.assertRaises(AccessError):
            draft.jcs_decision_ids.unlink()

    def test_company(self):
        other = self.env['res.company'].create({'name': 'QA company'})
        buyer = new_test_user(self.env, context={'no_reset_password': True}, login='guardother', groups='purchase.group_purchase_user',
                              company_id=other.id, company_ids=[Command.set(other.ids)])
        order = self.make(17)
        order.button_confirm()
        with self.assertRaises(AccessError):
            order.jcs_history_ids.with_user(buyer).read(['price'])
        self.assertFalse(self.env['jcs.cost.history'].with_user(buyer).search([]))
        with self.assertRaises(AccessError):
            order.with_user(buyer).action_jcs_recalculate()

    def test_rebuild(self):
        order = self.make(17)
        order.button_confirm()
        order.jcs_history_ids.sudo().unlink()
        ledger = self.env['jcs.cost.history']
        ledger._backfill()
        ledger._backfill()
        self.assertEqual(order.jcs_history_ids.origin, 'rebuilt')
        self.assertFalse(order.jcs_history_ids.user_id)

    def test_analysis(self):
        self.make(8).button_confirm()
        self.make(10).button_confirm()
        supplier = self.env['res.partner'].create({'name': 'Second'})
        self.make(7, vendor=supplier).button_confirm()
        history = self.env['jcs.cost.history']
        data = history.dashboard({'product_id': self.product.id})
        self.assertEqual(data['total'], 20)
        self.assertEqual(data['products'], 1)
        self.assertEqual(data['vendors'], 1)
        self.assertEqual(data['trend'][0]['spend'], 250)
        self.assertEqual(history.search_count(data['ranking'][0]['domain']), 1)
        with self.assertRaises(ValidationError):
            history.dashboard({'partner_id': ['|']})
        wizard = self.env['jcs.cost.compare'].create({
            'product_id': self.product.id, 'unit_id': self.unit.id, 'quantity': 10,
            'partner_id': self.vendor.id, 'sale': 20, 'margin': 50})
        wizard.action_compare()
        low, high = wizard.results
        self.assertEqual(low.savings, 30)
        self.assertEqual(high.average, 9)
        self.assertEqual(high.gross, 50)
        self.assertEqual(high.impact, -10)
        self.assertEqual(high.suggested, 20)
        self.assertEqual(history.search_count(high.action_sources()['domain']), 2)

    def test_exports(self):
        from io import BytesIO
        from zipfile import ZipFile
        self.vendor.name = '=1+2'
        order = self.make(8)
        order.button_confirm()
        rows = order.jcs_history_ids
        self.assertIn(b"'=1+2", rows._export_costs('csv'))
        sheet = ZipFile(BytesIO(rows._export_costs('xlsx')))
        self.assertNotIn(b'<f>', sheet.read('xl/worksheets/sheet1.xml'))
        self.assertIn('download=true', rows.action_cost_export('csv')['url'])
        html, kind = self.env['ir.actions.report']._render_qweb_html(
            'jcs_supplier_cost_guard.print_costs', rows.ids)
        self.assertEqual(kind, 'html')
        self.assertIn(rows.source.encode(), html)

    def test_variants_and_ambiguous_orders(self):
        attribute = self.env['product.attribute'].create({
            'name': 'Surface', 'value_ids': [Command.create({'name': name}) for name in ['Matte', 'Gloss']]})
        template = self.env['product.template'].create({
            'name': 'Card', 'attribute_line_ids': [Command.create({
                'attribute_id': attribute.id, 'value_ids': [Command.set(attribute.value_ids.ids)]})]})
        matte, gloss = template.product_variant_ids
        self.make(8, product=matte).button_confirm()
        self.assertEqual(self.make(9, product=gloss).order_line.jcs_cost_status, 'no_history')
        base = self.make(8)
        base.order_line.copy({'order_id': base.id, 'price_unit': 9})
        base.button_confirm()
        self.assertEqual(self.make(10).order_line.jcs_cost_status, 'ambiguous')

    def test_rule_scope_and_delivery(self):
        manager = new_test_user(self.env, context={'no_reset_password': True}, login='guarddelivery',
                                groups='purchase.group_purchase_manager')
        self.make(10).button_confirm()
        category = self.env['product.category'].create({'name': 'Test scope'})
        self.product.categ_id = category
        domain = [('subject', '=', 'Supplier Cost Guard')]
        before = self.env['mail.mail'].search_count(domain)
        rules = self.env['jcs.cost.rule']
        for values in [
            dict(name='Threshold', percent=10),
            dict(name='Unit', amount=0.9, product_id=self.product.id, email=True),
            dict(name='Order', total=9, partner_id=self.vendor.id, category_id=category.id),
            dict(name='Unrelated', percent=1, partner_id=manager.partner_id.id),
        ]:
            rules.create(dict(user_id=manager.id, **values))
        draft = self.make(11)
        draft.action_jcs_recalculate()
        alerts = self.env['jcs.cost.alert'].search([('order_id', '=', draft.id)])
        self.assertEqual(set(alerts.rule_id.mapped('name')), {'Unit', 'Order'})
        self.assertEqual(self.env['mail.mail'].search_count(domain), before + 1)
        alerts.with_user(manager).action_reviewed()
        draft.action_jcs_recalculate()
        self.assertEqual(set(alerts.mapped('state')), {'done'})

    def test_access_boundaries(self):
        buyer = new_test_user(self.env, context={'no_reset_password': True}, login='guardlimited',
                              groups='purchase.group_purchase_user')
        staff = new_test_user(self.env, context={'no_reset_password': True}, login='guardstaff')
        self.make(3).button_confirm()
        ledger = self.env['jcs.cost.history']
        with self.assertRaises(AccessError):
            ledger.with_user(staff).dashboard({})
        with self.assertRaises(AccessError):
            ledger.with_user(buyer).search([], limit=1).action_cost_export('csv')
        with self.assertRaises(AccessError):
            ledger.with_user(buyer).action_backfill()
        order = self.make(5).with_user(buyer)
        with self.assertRaises(AccessError):
            order.copy({'jcs_review_state': 'approved'})
        self.env['jcs.cost.rule'].create(dict(name='First', percent=5, approval=True, user_id=self.env.ref('base.user_admin').id))
        with self.assertRaises(UserError):
            order.with_context(default_jcs_review_state='approved').copy({
                'state': 'purchase', 'date_approve': fields.Datetime.now()})
        with self.assertRaises(UserError):
            order.with_context(skip_approval=True, _jcs_parent=True).write({
                'state': 'purchase', 'order_line': [Command.update(order.order_line.id, {'price_unit': 1})]})
        with self.assertRaises(UserError):
            order.with_context(active_test=False).button_confirm()

    def test_volume(self):
        # 250 variants, five comparable purchases each and a 250-line open RFQ.
        import logging
        products = self.env['product.product'].create([{'name': 'Roll %03d' % i} for i in range(250)])
        def batch(price):
            return self.env['purchase.order'].create({
                'partner_id': self.vendor.id, 'order_line': [Command.create({
                    'product_id': product.id, 'product_qty': 10, 'price_unit': price,
                    'product_uom_id': self.unit.id, 'tax_ids': [Command.clear()],
                }) for product in products]})
        for price in range(10, 15):
            base = batch(price)
            base.button_confirm()
        draft = batch(15)
        self.env.flush_all()
        self.env.invalidate_all()
        start = self.env.cr.sql_log_count
        self.assertEqual(draft.jcs_total_extra_cost, 2500)
        queries = self.env.cr.sql_log_count - start
        logging.getLogger(__name__).info('Guard cold compute: 250 lines, 1250 historical lines, %s queries', queries)
        self.assertLess(queries, 80)
        self.assertEqual(self.env['jcs.cost.history'].dashboard({'partner_id': self.vendor.id})['total'], 10000)

    def test_api_guards_and_reassessment(self):
        manager = self.env.ref('base.user_admin')
        first = self.make(8)
        first.button_confirm()
        self.env['jcs.cost.rule'].create(dict(name='Guard', percent=5, user_id=manager.id, approval=True))
        order = self.make(10)
        with self.assertRaises(ValidationError):
            order.order_line.write({'is_downpayment': True})
        with self.assertRaises(AccessError):
            first.write({'date_approve': False})
        with self.assertRaises(AccessError):
            first.write({'date_approve': False, 'state': 'purchase'})
        order.action_jcs_request()
        order._jcs_decide('approved', 'Reviewed')
        order.order_line.product_qty = 12
        self.assertEqual(order.jcs_review_state, 'none')
        with self.assertRaises(UserError):
            order.button_confirm()

    def test_reverse_confirmation_order(self):
        older, newer = self.make(12), self.make(10)
        newer.button_confirm()
        older.button_confirm()
        self.assertEqual(older.order_line.jcs_previous_order_id, newer)
        self.assertEqual(older.jcs_history_ids.extra, 20)
        self.assertEqual(self.make(13).order_line.jcs_previous_order_id, older)

    def test_unsaved_rfq_and_merge(self):
        self.make(10).button_confirm()
        form = Form(self.env['purchase.order'])
        form.partner_id = self.vendor
        with form.order_line.new() as line:
            line.product_id = self.product
            line.product_qty = 10
            line.price_unit = 12
            self.assertEqual(line.jcs_extra_cost, 20, (line.jcs_cost_status, line.jcs_current_price, line.product_uom_id, form.partner_id, form.currency_id))
        self.assertEqual(form.jcs_total_extra_cost, 20)
        draft = form.save()
        another = self.env['product.product'].create({'name': 'Spare'})
        other = self.make(10, product=another)
        (draft | other).action_merge()
        merged = (draft | other).filtered(lambda o: o.state == 'draft')
        self.assertEqual(len(merged.order_line), 2)

    def test_company_target_and_uncertain_quantity(self):
        self.company.jcs_target_margin = 42
        wizard = self.env['jcs.cost.compare'].create({
            'product_id': self.product.id, 'unit_id': self.unit.id, 'quantity': 7})
        self.assertEqual(wizard.margin, 42)
        self.make(8).button_confirm()
        with self.assertRaises(UserError):
            wizard.action_compare()
        wizard.quantity = 10
        wizard.action_compare()
        self.assertAlmostEqual(wizard.results.suggested, 13.79, 2)

    def test_confirmed_edits_and_policy_deactivation(self):
        manager = self.env.ref('base.user_admin')
        self.make(8).button_confirm()
        rule = self.env['jcs.cost.rule'].create(dict(name='Guard', total=10, user_id=manager.id, approval=True))
        order = self.make(9)
        order.button_confirm()
        with self.assertRaises(UserError):
            order.order_line.price_unit = 12
        self.assertEqual(order.order_line.price_unit, 9)
        self.assertEqual(order.jcs_history_ids.price, 9)
        draft = self.make(14)
        draft.action_jcs_request()
        rule.active = False
        draft.action_jcs_recalculate()
        self.assertEqual(draft.jcs_review_state, 'none')
        self.assertFalse(self.env['jcs.cost.alert'].search_count([
            ('order_id', '=', draft.id), ('state', '=', 'open')]))

    def test_dashboard_dates_and_company(self):
        other = self.env['res.company'].create({'name': 'Different company'})
        vendor = self.env['res.partner'].create({'name': 'Unrelated'})
        self.make(10).button_confirm()
        self.make(12).button_confirm()
        self.make(20, vendor=vendor).button_confirm()
        history = self.env['jcs.cost.history']
        day = fields.Date.context_today(self.product)
        data = history.dashboard({'partner_id': self.vendor.id, 'start': str(day), 'end': str(day)})
        self.assertEqual(data['total'], 20)
        self.assertEqual(history.search_count(data['trend'][0]['domain']), 2)
        self.assertEqual(history.dashboard({'start': str(fields.Date.add(day, days=1))})['total'], 0)
        with self.assertRaises(ValidationError):
            history.dashboard({'start': 'invalid'})
        with self.assertRaises(AccessError):
            history.with_context(allowed_company_ids=[self.company.id]).dashboard({'company_id': other.id})

    def test_export_actions_and_defensive_cells(self):
        from ..wizard.export import safe_cell
        for value in ('=1+2', ' @SUM(A1)', '\t+3', '\u00a0-3', '\ufeff=1', '\n＠SUM(A1)'):
            self.assertTrue(safe_cell(value).startswith("'"))
        self.assertEqual(safe_cell(-5.3), -5.3)
        order = self.make(10)
        order.button_confirm()
        rows = order.jcs_history_ids
        action = self.env.ref('jcs_supplier_cost_guard.export_xlsx').with_context(
            active_model=rows._name, active_ids=rows.ids, active_id=rows.id).run()
        self.assertIn('costs.xlsx', action['url'])
        with self.assertRaises(UserError):
            rows.action_cost_export('other')

    def test_reference_keeps_observed_net_after_tax_change(self):
        tax = self.env['account.tax'].create(dict(name='Guard included', amount=20,
            type_tax_use='purchase', price_include_override='tax_included'))
        original = self.make(12, tax_ids=[Command.set(tax.ids)])
        original.button_confirm()
        self.assertEqual(original.jcs_history_ids.price, 10)
        tax.amount = 50
        draft = self.make(11)
        self.assertEqual(draft.jcs_total_extra_cost, 10)
        self.assertEqual(draft.order_line.jcs_previous_price, 10)
