# -*- coding: utf-8 -*-
import base64
import uuid

from odoo.tests import tagged
from odoo.tests.common import SavepointCase

from odoo.addons.zi_team_bridge.controllers.v4_payment import TeamV4PaymentController


@tagged('post_install', '-at_install', 'zi_team_bridge')
class TestV4CustomerReceipt(SavepointCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.api = TeamV4PaymentController()
        payment_model = cls.env['account.payment']
        if 'requires_approval' not in payment_model._fields:
            cls.skip_reason = 'approval module is not installed'
            return
        cls.skip_reason = None
        cls.suffix = uuid.uuid4().hex[:8].upper()
        group = cls.env.ref(
            'custom_customer_payment_approval.group_payment_approval_sales_officer',
        )
        cls.user = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Receipt SO %s' % cls.suffix,
            'login': 'receipt_so_%s' % cls.suffix.lower(),
            'email': 'receipt_so_%s@example.com' % cls.suffix.lower(),
            'groups_id': [(6, 0, [
                cls.env.ref('base.group_user').id,
                group.id,
            ])],
        })
        cls.employee = cls.env['hr.employee'].create({
            'name': 'Receipt Employee %s' % cls.suffix,
            'user_id': cls.user.id,
        })
        advance = cls.env['account.account'].search([
            ('internal_type', '=', 'receivable'),
            ('company_id', '=', cls.env.user.company_id.id),
        ], limit=1)
        cls.advance = advance
        partner_vals = {
            'name': 'Receipt Customer %s' % cls.suffix,
            'customer_rank': 1,
        }
        if 'customer_advance_account_id' in cls.env['res.partner']._fields and advance:
            partner_vals['customer_advance_account_id'] = advance.id
        if 'sale.territory' in cls.env:
            territory = cls._make_territory()
            territory.so_employee_id = cls.employee
            partner_vals['sale_territory_id'] = territory.id
        cls.partner = cls.env['res.partner'].create(partner_vals)
        cls.journal = cls.env['account.journal'].search([
            ('type', 'in', ('bank', 'cash')),
            ('company_id', '=', cls.env.user.company_id.id),
            ('inbound_payment_method_ids', '!=', False),
        ], limit=1)

    @classmethod
    def _make_territory(cls):
        country = cls.env['res.country'].search([], limit=1)
        cluster = cls.env['sale.cluster'].create({
            'name': 'Cluster %s' % cls.suffix,
            'country_id': country.id,
        })
        division = cls.env['sale.division'].create({
            'name': 'Division %s' % cls.suffix,
            'country_id': country.id,
            'sale_cluster_id': cluster.id,
        })
        region = cls.env['sale.region'].create({
            'name': 'Region %s' % cls.suffix,
            'country_id': country.id,
            'sale_cluster_id': cluster.id,
            'sale_division_id': division.id,
        })
        area = cls.env['sale.area'].create({
            'name': 'Area %s' % cls.suffix,
            'country_id': country.id,
            'sale_cluster_id': cluster.id,
            'sale_division_id': division.id,
            'sale_region_id': region.id,
        })
        return cls.env['sale.territory'].create({
            'name': 'Territory %s' % cls.suffix,
            'country_id': country.id,
            'sale_cluster_id': cluster.id,
            'sale_division_id': division.id,
            'sale_region_id': region.id,
            'sale_area_id': area.id,
        })

    def setUp(self):
        super().setUp()
        if self.skip_reason:
            self.skipTest(self.skip_reason)
        if not self.journal:
            self.skipTest('no bank or cash journal')
        if not self.advance:
            self.skipTest('no receivable account')

    def _env(self):
        return self.env(user=self.user.id)

    def test_create_fills_credit_account_and_cash_to_company(self):
        result = self.api.do_create(self._env(), {
            'partner_id': self.partner.id,
            'journal_id': self.journal.id,
            'amount': 1500,
            'communication': 'Shop cash %s' % self.suffix,
        })
        self.assertEqual(result['status'], 200, result)
        body = result['response']
        self.assertEqual(body['collection_payment_method'], 'cash')
        self.assertEqual(body['cash_submission_type'], 'cash_to_company')
        self.assertEqual(body['credit_account_id'], self.advance.id)
        self.assertEqual(body['approval_state'], 'draft')
        self.assertTrue(body['can_submit'])
        self.assertTrue(body['name'])
        self.assertNotIn('payment_line_ids', body)
        payment = self.env['account.payment'].browse(body['id'])
        self.assertEqual(payment.payment_method_id, self.journal.inbound_payment_method_ids[:1])

    def test_credit_account_cannot_be_sent(self):
        result = self.api.do_create(self._env(), {
            'partner_id': self.partner.id,
            'journal_id': self.journal.id,
            'amount': 100,
            'credit_account': self.advance.id,
        })
        self.assertEqual(result['status'], 400)
        self.assertEqual(result['response'], ['credit_account'])

    def test_unknown_collection_method_rejected(self):
        result = self.api.do_create(self._env(), {
            'partner_id': self.partner.id,
            'journal_id': self.journal.id,
            'amount': 100,
            'collection_payment_method': 'card',
        })
        self.assertEqual(result['status'], 400)
        self.assertEqual(result['response'], ['collection_payment_method'])

    def test_cheque_stores_method_and_supporting_documents(self):
        datas = base64.b64encode(b'cheque-image').decode('ascii')
        result = self.api.do_create(self._env(), {
            'partner_id': self.partner.id,
            'journal_id': self.journal.id,
            'amount': 2500,
            'collection_payment_method': 'cheque',
            'cheque_images': [{
                'name': 'cheque.jpg',
                'mimetype': 'image/jpeg',
                'datas': 'data:image/jpeg;base64,' + datas,
            }],
            'other_documents': [{
                'name': 'note.txt',
                'datas': base64.b64encode(b'note').decode('ascii'),
            }],
        })
        self.assertEqual(result['status'], 200, result)
        body = result['response']
        self.assertEqual(body['collection_payment_method'], 'cheque')
        self.assertFalse(body['cash_submission_type'])
        self.assertEqual(len(body['cheque_images']), 1)
        self.assertEqual(body['cheque_images'][0]['name'], 'cheque.jpg')
        self.assertIn('access_token=', body['cheque_images'][0]['url'])
        self.assertEqual(len(body['other_documents']), 1)
        self.assertEqual(body['deposit_slip_images'], [])
        self.assertEqual(body['transfer_receipt_images'], [])
        payment = self.env['account.payment'].browse(body['id'])
        self.assertEqual(len(payment.cheque_image_ids), 1)
        self.assertEqual(payment.cheque_image_ids.name, 'cheque.jpg')
        self.assertEqual(len(payment.other_document_ids), 1)

    def test_submit_then_second_submit_conflicts(self):
        created = self.api.do_create(self._env(), {
            'partner_id': self.partner.id,
            'journal_id': self.journal.id,
            'amount': 800,
        })
        self.assertEqual(created['status'], 200, created)
        payment_id = created['response']['id']
        submitted = self.api.do_submit(self._env(), {'payment_id': payment_id})
        self.assertEqual(submitted['status'], 200, submitted)
        self.assertEqual(submitted['response']['approval_state'], 'pending_review')
        self.assertFalse(submitted['response']['can_submit'])
        again = self.api.do_submit(self._env(), {'payment_id': payment_id})
        self.assertEqual(again['status'], 409)

    def test_list_is_paged(self):
        ids = []
        for amount in (10, 20, 30):
            created = self.api.do_create(self._env(), {
                'partner_id': self.partner.id,
                'journal_id': self.journal.id,
                'amount': amount,
            })
            self.assertEqual(created['status'], 200, created)
            ids.append(created['response']['id'])
        first = self.api.do_list(self._env(), {'limit': 2, 'offset': 0})
        self.assertEqual(first['status'], 200, first)
        page = first['response']
        self.assertEqual(page['total'], 3)
        self.assertEqual(page['limit'], 2)
        self.assertEqual(page['offset'], 0)
        self.assertEqual([row['id'] for row in page['payments']], list(reversed(ids))[:2])
        second = self.api.do_list(self._env(), {'limit': 2, 'offset': 2})
        self.assertEqual(
            [row['id'] for row in second['response']['payments']],
            [ids[0]],
        )
        bad = self.api.do_list(self._env(), {'limit': 0})
        self.assertEqual(bad['status'], 400)
        self.assertEqual(bad['response'], ['limit'])

    def test_other_officer_cannot_read(self):
        created = self.api.do_create(self._env(), {
            'partner_id': self.partner.id,
            'journal_id': self.journal.id,
            'amount': 200,
        })
        other = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Other SO %s' % self.suffix,
            'login': 'receipt_so2_%s' % self.suffix.lower(),
            'groups_id': [(6, 0, self.user.groups_id.ids)],
        })
        result = self.api.do_read(self.env(user=other.id), created['response']['id'])
        self.assertEqual(result['status'], 404)
