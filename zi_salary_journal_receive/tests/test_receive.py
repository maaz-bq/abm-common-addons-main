# -*- coding: utf-8 -*-
import json
import logging

import odoo.release
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import HttpCase

from odoo.addons.bquick_s2s_peer.models.s2s_http import REQUEST_CONTENT_TYPE

if odoo.release.version_info[0] >= 14:
    from odoo.tests.common import TransactionCase as ReceiveCase
else:
    from odoo.tests.common import SavepointCase as ReceiveCase


@tagged('post_install', '-at_install', 'zi_salary_journal_receive')
class TestZiSalaryJournalReceive(ReceiveCase):

    def setUp(self):
        super(TestZiSalaryJournalReceive, self).setUp()
        self.Receive = self.env['zi.salary.journal.receive']
        self.location = self.env['stock.location'].create({
            'name': 'Admin HQ',
            'usage': 'internal',
            'store_no': 'SJ-ADMIN-01',
        })
        self.project_loc = self.env['stock.location'].create({
            'name': 'Site Alpha',
            'usage': 'internal',
            'store_no': 'SJ-SITE-A',
        })
        self.partner_a = self._partner('Worker A', mobile='01710000001')
        self.partner_b = self._partner('Worker B', mobile='01710000002')
        self.emp_a = self.env['hr.employee'].create({
            'name': 'Worker A',
            'id_card_no': 'SJ-A-1001',
            'address_home_id': self.partner_a.id,
            'work_location_id': self.location.id,
            'company_id': self.env.company.id,
        })
        self.emp_b = self.env['hr.employee'].create({
            'name': 'Worker B',
            'id_card_no': 'SJ-B-1002',
            'address_home_id': self.partner_b.id,
            'work_location_id': self.location.id,
            'company_id': self.env.company.id,
        })
        self.debit = self._account('52170000-001', 'Salary and Allowance')
        self.credit = self._account('22410000-007', 'Accrued Salary')
        self.journal = self.env['account.journal'].search(
            [('code', '=', 'JRV')], limit=1,
        )
        if not self.journal:
            self.journal = self.env['account.journal'].create({
                'name': 'Journal Voucher',
                'code': 'JRV',
                'type': 'general',
            })

    def _partner(self, name, mobile):
        # WBL partner create requires more than name alone.
        return self.env['res.partner'].create({
            'name': name,
            'company_id': self.env.company.id,
            'type': 'contact',
            'mobile': mobile,
            'mobile_customer_type': 'employee',
        })

    def _account(self, code, name):
        Account = self.env['account.account']
        account = Account.search([('code', '=', code)], limit=1)
        if account:
            return account
        user_type = self.env.ref('account.data_account_type_expenses', raise_if_not_found=False)
        if not user_type:
            user_type = self.env['account.account.type'].search([], limit=1)
        return Account.create({
            'name': name,
            'code': code,
            'user_type_id': user_type.id,
        })

    def _payload(self, **extra):
        data = {
            'layout': 'accrual',
            'idempotency_key': 'HRMS|run1|2026-06-26|2026-07-25|PAY|ADMIN|',
            'journal_code': 'JRV',
            'date': '2026-07-31',
            'narration': 'Salary Jul-26 / PAY / Administrative / run1',
            'debit_account_code': '52170000.001',
            'credit_account_code': '22410000-007',
            'set_expense_location': False,
            'employees': [
                {
                    'id_card_no': 'SJ-A-1001',
                    'amount': 50000,
                    'label': 'Salary accrued July-26',
                },
                {
                    'id_card_no': 'SJ-B-1002',
                    'amount': 40000,
                    'label': 'Salary accrued July-26',
                },
            ],
        }
        data.update(extra)
        return data

    def test_pf_employee_reverse_swaps_sides(self):
        debit = self._account('21420000-001', 'Accrued Salary')
        credit = self._account('21430000-021', 'PF Payable')
        result = self.Receive.apply({
            'layout': 'pf_employee',
            'line_mode': 'employee_both',
            'reverse': True,
            'idempotency_key': 'GDL|run:1|pf_employee|reverse',
            'journal_code': 'JRV',
            'date': '2026-10-31',
            'narration': (
                'Transfer to Green Dot Limited PF Loan Account '
                'OCT GDL 2026 - Employee Portion'
            ),
            'debit_account_code': debit.code,
            'credit_account_code': credit.code,
            'employees': [{
                'id_card_no': 'SJ-A-1001',
                'amount': 500,
                'label': 'PF employee Oct-26',
            }],
        })
        self.assertEqual(result['outcome'], 'created')
        move = self.env['account.move'].browse(result['move_id'])
        self.assertEqual(len(move.line_ids), 2)
        left = move.line_ids.filtered(lambda l: l.account_id == debit)
        right = move.line_ids.filtered(lambda l: l.account_id == credit)
        self.assertAlmostEqual(left.credit, 500.0)
        self.assertAlmostEqual(right.debit, 500.0)
        self.assertEqual(left.partner_id, self.partner_a)
        self.assertEqual(right.partner_id, self.partner_a)

    def test_pf_company_reverse_swaps_sides(self):
        expense = self._account('52310000-036', 'PF Expense')
        payable = self._account('21430000-021', 'PF Payable')
        result = self.Receive.apply({
            'layout': 'pf_company',
            'line_mode': 'pf_company',
            'reverse': True,
            'idempotency_key': 'GDL|run:1|pf_company|reverse',
            'journal_code': 'JRV',
            'date': '2026-10-31',
            'narration': (
                'Transfer to Green Dot Limited PF Loan Account '
                'OCT GDL 2026 - Company Portion'
            ),
            'debit_account_code': expense.code,
            'credit_account_code': payable.code,
            'employees': [{
                'id_card_no': 'SJ-A-1001',
                'amount': 500,
                'label': 'PF company Oct-26',
            }],
        })
        self.assertEqual(result['outcome'], 'created')
        move = self.env['account.move'].browse(result['move_id'])
        company_line = move.line_ids.filtered(
            lambda l: l.partner_id == self.env.company.partner_id,
        )
        emp_line = move.line_ids.filtered(
            lambda l: l.partner_id == self.partner_a,
        )
        self.assertAlmostEqual(company_line.credit, 500.0)
        self.assertEqual(company_line.account_id, expense)
        self.assertAlmostEqual(emp_line.debit, 500.0)
        self.assertEqual(emp_line.account_id, payable)

    def test_create_accrual_draft_and_idempotent(self):
        first = self.Receive.apply(self._payload())
        self.assertEqual(first['outcome'], 'created')
        move = self.env['account.move'].browse(first['move_id'])
        self.assertEqual(move.state, 'draft')
        self.assertEqual(move.partner_id, self.env.company.partner_id)
        self.assertEqual(move.journal_id.code, 'JRV')
        if move.journal_id.sequence_id:
            self.assertTrue(move.name and move.name != '/')
            self.assertEqual(first['move_name'], move.name)
        second = self.Receive.apply(self._payload())
        self.assertEqual(second['outcome'], 'already_exists')
        self.assertEqual(second['move_id'], move.id)
        self.assertEqual(second.get('move_name'), move.name)
        self.assertEqual(
            move.ref,
            'HRMS|run1|2026-06-26|2026-07-25|PAY|ADMIN|',
        )
        self.assertEqual(len(move.line_ids), 3)
        debit = move.line_ids.filtered(lambda l: l.debit)
        credits = move.line_ids.filtered(lambda l: l.credit)
        self.assertEqual(len(debit), 1)
        self.assertEqual(len(credits), 2)
        self.assertAlmostEqual(debit.debit, 90000.0)
        self.assertEqual(debit.partner_id, self.env.company.partner_id)
        self.assertEqual(debit.account_id.code, '52170000-001')
        credit_partners = set(credits.mapped('partner_id').ids)
        self.assertEqual(credit_partners, {self.partner_a.id, self.partner_b.id})
        self.assertTrue(all(
            line.account_id.code == '22410000-007' for line in credits
        ))
        if 'location_id' in self.env['account.move.line']._fields:
            self.assertFalse(debit.location_id)
            self.assertEqual(
                set(credits.mapped('location_id').ids),
                {self.location.id},
            )

        second = self.Receive.apply(self._payload())
        self.assertEqual(second['outcome'], 'already_exists')
        self.assertEqual(second['move_id'], move.id)
        self.assertEqual(
            self.env['account.move'].search_count([('ref', '=', move.ref)]),
            1,
        )

    def test_consolidated_accrual_multiple_debits(self):
        project_debit = self._account('51120000-022', 'Project expense')
        payload = {
            'layout': 'accrual',
            'line_mode': 'accrual_consolidated',
            'idempotency_key': 'GDL|run:1|2026-09-26|2026-10-25|PAY|accrual|consolidated',
            'journal_code': 'JRV',
            'date': '2026-10-31',
            'narration': 'Consolidated accrual',
            'credit_account_code': '22410000-007',
            'debits': [
                {
                    'debit_account_code': '52170000-001',
                    'amount': 50000,
                    'set_expense_location': False,
                    'narration': 'Admin slice',
                    'employees': [
                        {
                            'id_card_no': 'SJ-A-1001',
                            'amount': 50000,
                            'label': 'Salary accrued',
                        },
                    ],
                },
                {
                    'debit_account_code': '51120000-022',
                    'amount': 40000,
                    'set_expense_location': True,
                    'expense_location_code': 'SJ-SITE-A',
                    'narration': 'Project slice',
                    'employees': [
                        {
                            'id_card_no': 'SJ-B-1002',
                            'amount': 40000,
                            'label': 'Salary accrued',
                        },
                    ],
                },
            ],
            'employees': [
                {
                    'id_card_no': 'SJ-A-1001',
                    'amount': 50000,
                    'label': 'Salary accrued',
                },
                {
                    'id_card_no': 'SJ-B-1002',
                    'amount': 40000,
                    'label': 'Salary accrued',
                },
            ],
        }
        result = self.Receive.apply(payload)
        self.assertEqual(result['outcome'], 'created')
        move = self.env['account.move'].browse(result['move_id'])
        self.assertEqual(len(move.line_ids), 4)
        debits = move.line_ids.filtered(lambda l: l.debit)
        credits = move.line_ids.filtered(lambda l: l.credit)
        self.assertEqual(len(debits), 2)
        self.assertEqual(len(credits), 2)
        ordered = move.line_ids.sorted('id')
        self.assertTrue(ordered[0].debit)
        self.assertTrue(ordered[1].credit)
        self.assertTrue(ordered[2].debit)
        self.assertTrue(ordered[3].credit)
        site_debit = debits.filtered(
            lambda l: l.account_id == project_debit,
        )
        self.assertEqual(len(site_debit), 1)
        if 'location_id' in self.env['account.move.line']._fields:
            self.assertEqual(site_debit.location_id, self.project_loc)

    def test_cash_net_several_cash_accounts(self):
        box_a = self._account('12221000-901', 'Cash Box A')
        box_b = self._account('12221000-902', 'Cash Box B')
        payload = self._payload(
            layout='cnet',
            line_mode='cnet',
            idempotency_key='GDL|run:1|cnet|CNET|-',
            journal_code='JRV',
            debit_account_code='22410000-007',
            credit_account_code='',
            cash_account_code='',
            stamp_total=0.0,
            employees=[
                {'id_card_no': 'SJ-A-1001', 'amount': 500, 'label': 'Cash net',
                 'cash_account_code': '12221000-901'},
                {'id_card_no': 'SJ-B-1002', 'amount': 300, 'label': 'Cash net',
                 'cash_account_code': '12221000.902'},
            ],
        )
        result = self.Receive.apply(payload)
        move = self.env['account.move'].browse(result['move_id'])
        credits = move.line_ids.filtered(lambda l: l.credit)
        self.assertEqual(credits.filtered(lambda l: l.account_id == box_a).credit, 500)
        self.assertEqual(credits.filtered(lambda l: l.account_id == box_b).credit, 300)
        self.assertEqual(len(credits), 2)
        self.assertEqual(sum(move.line_ids.mapped('debit')), 800)

    def test_cash_net_several_cash_accounts_rejects_stamp(self):
        self._account('12221000-901', 'Cash Box A')
        payload = self._payload(
            layout='cnet',
            line_mode='cnet',
            idempotency_key='GDL|run:1|cnet|CNET|stamp',
            credit_account_code='',
            stamp_total=10.0,
            employees=[
                {'id_card_no': 'SJ-A-1001', 'amount': 500, 'label': 'Cash net',
                 'cash_account_code': '12221000-901'},
            ],
        )
        with self.assertRaises(UserError):
            self.Receive.apply(payload)

    def test_already_exists_includes_posted(self):
        result = self.Receive.apply(self._payload(
            idempotency_key='HRMS|posted-key',
        ))
        move = self.env['account.move'].browse(result['move_id'])
        move.action_post()
        self.assertEqual(move.state, 'posted')
        again = self.Receive.apply(self._payload(
            idempotency_key='HRMS|posted-key',
            employees=[{
                'id_card_no': 'SJ-A-1001',
                'amount': 1,
                'label': 'x',
            }],
        ))
        self.assertEqual(again['outcome'], 'already_exists')
        self.assertEqual(again['move_id'], move.id)

    def test_project_expense_location(self):
        self._account('51120000-002', 'Cost of Labour for Projects')
        result = self.Receive.apply(self._payload(
            idempotency_key='HRMS|project-site-a',
            debit_account_code='51120000-002',
            set_expense_location=True,
            expense_location_code='SJ-SITE-A',
            employees=[{
                'id_card_no': 'SJ-A-1001',
                'amount': 12000,
                'label': 'Salary accrued July-26',
            }],
        ))
        move = self.env['account.move'].browse(result['move_id'])
        debit = move.line_ids.filtered(lambda l: l.debit)
        self.assertEqual(len(debit), 1)
        if 'location_id' in self.env['account.move.line']._fields:
            self.assertEqual(debit.location_id, self.project_loc)

    def test_missing_employee_creates_nothing(self):
        key = 'HRMS|missing-emp'
        with self.assertRaises(UserError) as err:
            self.Receive.apply(self._payload(
                idempotency_key=key,
                employees=[{
                    'id_card_no': 'NO-SUCH-CARD',
                    'amount': 1000,
                    'label': 'x',
                }],
            ))
        self.assertIn('NO-SUCH-CARD', err.exception.args[0])
        self.assertIn('Not found on WBL', err.exception.args[0])
        self.assertFalse(self.env['account.move'].search([('ref', '=', key)]))

    def test_incomplete_employee_creates_nothing(self):
        self.env['hr.employee'].create({
            'name': 'No partner',
            'id_card_no': 'SJ-INCOMPLETE',
            'work_location_id': self.location.id,
            'company_id': self.env.company.id,
        })
        key = 'HRMS|incomplete'
        with self.assertRaises(UserError) as err:
            self.Receive.apply(self._payload(
                idempotency_key=key,
                employees=[{
                    'id_card_no': 'SJ-INCOMPLETE',
                    'amount': 1000,
                    'label': 'x',
                }],
            ))
        self.assertIn('Private Address', str(err.exception.args[0]))
        self.assertFalse(self.env['account.move'].search([('ref', '=', key)]))

    def test_placeholder_private_address_fails_whole_slice(self):
        placeholder = self._partner('N/a', mobile='01710000003')
        self.env['hr.employee'].create({
            'name': 'Shofiqul Islam-732',
            'id_card_no': 'SJ-NA-732',
            'address_home_id': placeholder.id,
            'work_location_id': self.location.id,
            'company_id': self.env.company.id,
        })
        key = 'HRMS|na-partner'
        with self.assertRaises(UserError) as err:
            self.Receive.apply(self._payload(
                idempotency_key=key,
                line_mode='bnet',
                employees=[
                    {
                        'id_card_no': 'SJ-A-1001',
                        'amount': 16000,
                        'label': 'Bank net Sep-26',
                    },
                    {
                        'id_card_no': 'SJ-NA-732',
                        'amount': 25220,
                        'label': 'Bank net Sep-26',
                    },
                ],
            ))
        message = str(err.exception.args[0])
        self.assertIn('SJ-NA-732', message)
        self.assertIn('Private Address', message)
        self.assertNotIn('SJ-A-1001', message)
        self.assertFalse(self.env['account.move'].search([('ref', '=', key)]))

    def test_unknown_account_creates_nothing(self):
        key = 'HRMS|bad-account'
        with self.assertRaises(UserError) as err:
            self.Receive.apply(self._payload(
                idempotency_key=key,
                debit_account_code='99999999-999',
            ))
        self.assertIn('Unknown account', str(err.exception))
        self.assertFalse(self.env['account.move'].search([('ref', '=', key)]))

    def test_zero_amounts_skipped_then_empty_errors(self):
        with self.assertRaises(UserError) as err:
            self.Receive.apply(self._payload(
                idempotency_key='HRMS|zeros',
                employees=[
                    {'id_card_no': 'SJ-A-1001', 'amount': 0, 'label': 'x'},
                    {'id_card_no': 'SJ-B-1002', 'amount': 0.0, 'label': 'y'},
                ],
            ))
        self.assertIn('non-zero', str(err.exception))

    def test_does_not_log_payload_body(self):
        handler = logging.Handler()
        messages = []
        handler.emit = lambda record: messages.append(record.getMessage())
        logger = logging.getLogger('odoo.addons.zi_salary_journal_receive')
        logger.addHandler(handler)
        previous = logger.level
        logger.setLevel(logging.DEBUG)
        try:
            self.Receive.apply(self._payload(
                idempotency_key='HRMS|no-log',
            ))
        finally:
            logger.removeHandler(handler)
            logger.setLevel(previous)
        blob = '\n'.join(messages)
        self.assertNotIn('SJ-A-1001', blob)
        self.assertNotIn('Worker A', blob)


@tagged('post_install', '-at_install', 'zi_salary_journal_receive')
class TestZiSalaryJournalHttp(HttpCase):

    def setUp(self):
        super(TestZiSalaryJournalHttp, self).setUp()
        self.tech = self.env.ref('bquick_s2s_peer.user_s2s_peer')
        self.token = 'hrms-calls-wbl-sj'
        Instance = self.env['s2s.instance']
        self.wbl = Instance.search([('code', '=', 'WBL')], limit=1)
        if not self.wbl:
            self.wbl = Instance.create({
                'name': 'Water Birds',
                'code': 'WBL',
                'domain': 'http://127.0.0.1:8089',
                'is_this_database': True,
            })
        else:
            self.wbl.write({'is_this_database': True})
        self.hrms = Instance.search([('code', '=', 'HRMS')], limit=1)
        if not self.hrms:
            self.hrms = Instance.create({
                'name': 'HRMS',
                'code': 'HRMS',
                'domain': 'https://hrm.example.test',
            })
        inbound = self.env['s2s.inbound'].search([
            ('instance_id', '=', self.hrms.id),
        ], limit=1)
        vals = {
            'instance_id': self.hrms.id,
            'token': self.token,
            'user_id': self.tech.id,
            'active': True,
        }
        if inbound:
            inbound.sudo().with_context(s2s_password_confirmed=True).write(vals)
        else:
            self.env['s2s.inbound'].create(vals)

        location = self.env['stock.location'].create({
            'name': 'HTTP Loc',
            'usage': 'internal',
            'store_no': 'SJ-HTTP-01',
        })
        partner = self.env['res.partner'].create({
            'name': 'HTTP Worker',
            'company_id': self.env.company.id,
            'type': 'contact',
            'mobile': '01710000999',
            'mobile_customer_type': 'employee',
        })
        self.env['hr.employee'].create({
            'name': 'HTTP Worker',
            'id_card_no': 'SJ-HTTP-1',
            'address_home_id': partner.id,
            'work_location_id': location.id,
            'company_id': self.env.company.id,
        })
        for code, name in (
            ('52170000-001', 'Salary and Allowance'),
            ('22410000-007', 'Accrued Salary'),
        ):
            if not self.env['account.account'].search([('code', '=', code)], limit=1):
                user_type = self.env.ref(
                    'account.data_account_type_expenses', raise_if_not_found=False,
                ) or self.env['account.account.type'].search([], limit=1)
                self.env['account.account'].create({
                    'name': name,
                    'code': code,
                    'user_type_id': user_type.id,
                })
        if not self.env['account.journal'].search([('code', '=', 'JRV')], limit=1):
            self.env['account.journal'].create({
                'name': 'Journal Voucher',
                'code': 'JRV',
                'type': 'general',
            })
        self.env['zi.salary.journal.receive'].grant_technical_user()

    def _flush(self):
        if hasattr(self.env, 'flush_all'):
            self.env.flush_all()
        else:
            self.env['base'].flush()

    def _post(self, token, body):
        self._flush()
        return self.url_open(
            '/zi/salary_journal',
            data=json.dumps({'caller': 'HRMS', 'payload': body}),
            headers={
                'Content-Type': REQUEST_CONTENT_TYPE,
                'Authorization': 'Bearer %s' % token,
            },
        )

    def test_http_create_and_auth_failure(self):
        body = {
            'layout': 'accrual',
            'idempotency_key': 'HRMS|http|1',
            'journal_code': 'JRV',
            'date': '2026-07-31',
            'narration': 'HTTP test',
            'debit_account_code': '52170000-001',
            'credit_account_code': '22410000-007',
            'employees': [{
                'id_card_no': 'SJ-HTTP-1',
                'amount': 2500,
                'label': 'Salary accrued',
            }],
        }
        response = self._post(self.token, body)
        self.assertEqual(response.status_code, 200)
        payload = json.loads(response.content.decode('utf-8'))
        self.assertTrue(payload.get('ok'))
        self.assertEqual(payload['result']['outcome'], 'created')
        move = self.env['account.move'].search([
            ('ref', '=', 'HRMS|http|1'),
        ], limit=1)
        self.assertTrue(move)
        self.assertEqual(move.state, 'draft')

        bad = self._post('wrong-token', body)
        self.assertEqual(bad.status_code, 401)
        bad_payload = json.loads(bad.content.decode('utf-8'))
        self.assertFalse(bad_payload.get('ok'))
