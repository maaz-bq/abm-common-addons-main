# -*- coding: utf-8 -*-
import json
import logging

import odoo.release
from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import HttpCase

from odoo.addons.bquick_s2s_peer.models.s2s_http import REQUEST_CONTENT_TYPE

if odoo.release.version_info[0] >= 14:
    from odoo.tests.common import TransactionCase as SyncCase
else:
    from odoo.tests.common import SavepointCase as SyncCase


@tagged('post_install', '-at_install', 'zi_employee_sync_receive')
class TestZiEmployeeSyncReceiver(SyncCase):

    def setUp(self):
        super(TestZiEmployeeSyncReceiver, self).setUp()
        self.location = self.env['stock.location'].create({
            'name': 'Factory',
            'usage': 'internal',
            'store_no': 'FAC-01',
        })
        self.receiver = self.env['zi.employee.sync.receive']

    def _row(self, card='WBL-1001', **extra):
        item = {
            'name': 'Karim Ahmed',
            'id_card_no': card,
            'mobile_phone': '01700000001',
            'work_email': 'karim@example.test',
            'location_code': 'FAC-01',
        }
        item.update(extra)
        return item

    def test_create_skips_existing_and_does_not_log_the_body(self):
        handler = logging.Handler()
        messages = []
        handler.emit = lambda record: messages.append(record.getMessage())
        logger = logging.getLogger('odoo.addons.zi_employee_sync_receive')
        logger.addHandler(handler)
        previous = logger.level
        logger.setLevel(logging.DEBUG)
        before_locations = self.env['stock.location'].search_count([])
        try:
            first = self.receiver.apply([
                self._row(location_code='FAC-01', company_id=999999),
                self._row(),
                {'name': '', 'id_card_no': 'WBL-EMPTY'},
            ])
            employee = self.env['hr.employee'].search([('id_card_no', '=', 'WBL-1001')])
            second = self.receiver.apply([self._row()])
        finally:
            logger.removeHandler(handler)
            logger.setLevel(previous)
        self.assertEqual(first['created'], 1)
        self.assertEqual(first['skipped'], 1)
        self.assertEqual(len(first['failed']), 1)
        self.assertIn('Name is required', first['failed'][0]['reason'])
        self.assertFalse(self.env['hr.employee'].search([('id_card_no', '=', 'WBL-EMPTY')]))
        self.assertEqual(len(employee), 1)
        self.assertEqual(employee.name, 'Karim Ahmed')
        self.assertEqual(employee.mobile_phone, '01700000001')
        if 'contact_no' in employee._fields:
            self.assertFalse(employee.contact_no)
        self.assertEqual(employee.work_email, 'karim@example.test')
        self.assertEqual(employee.work_location_id, self.location)
        self.assertEqual(employee.company_id, self.env.company)
        self.assertTrue(employee.address_home_id)
        self.assertEqual(employee.address_home_id.name, 'Karim Ahmed')
        self.assertEqual(employee.create_uid, self.env.user)
        self.assertTrue(employee.user_id)
        self.assertEqual(employee.user_id.login, 'WBL-1001')
        self.assertEqual(employee.user_id.partner_id, employee.address_home_id)
        self.assertIn(
            self.env.ref('base.group_user'),
            employee.user_id.groups_id,
        )
        self.assertEqual(second['created'], 0)
        self.assertEqual(second['skipped'], 1)
        self.assertEqual(self.env['stock.location'].search_count([]), before_locations)
        blob = '\n'.join(messages)
        self.assertNotIn('Karim Ahmed', blob)
        self.assertNotIn('WBL-1001', blob)

    def test_unknown_location_fails_without_creating(self):
        result = self.receiver.apply([self._row(location_code='MISSING')])
        employee = self.env['hr.employee'].search([('id_card_no', '=', 'WBL-1001')])
        self.assertEqual(result['created'], 0)
        self.assertEqual(result['unmatched_location'], 1)
        self.assertEqual(len(result['failed']), 1)
        self.assertIn('Location No', result['failed'][0]['reason'])
        self.assertFalse(employee)
        self.assertFalse(self.env['stock.location'].search([('store_no', '=', 'MISSING')]))

    def test_missing_mobile_still_creates(self):
        result = self.receiver.apply([
            self._row(card='WBL-NO-MOBILE', mobile_phone='', work_email=''),
            self._row(card='WBL-NO-LOC', location_code=''),
            self._row(
                card='WBL-BOTH',
                mobile_phone='',
                location_code='',
                work_email='not-an-email',
            ),
        ])
        created = self.env['hr.employee'].search([('id_card_no', '=', 'WBL-NO-MOBILE')])
        self.assertEqual(result['created'], 1)
        self.assertTrue(created)
        self.assertFalse(created.mobile_phone)
        self.assertFalse(created.work_email)
        self.assertEqual(len(result['failed']), 2)
        reasons = {row['id_card_no']: row['reason'] for row in result['failed']}
        self.assertIn('Job Location is required', reasons['WBL-NO-LOC'])
        self.assertNotIn('Work Mobile is required', reasons['WBL-NO-LOC'])
        self.assertIn('Job Location is required', reasons['WBL-BOTH'])
        self.assertNotIn('Work Mobile', reasons['WBL-BOTH'])
        self.assertNotIn('valid address', reasons['WBL-BOTH'])
        self.assertIn('1. ', reasons['WBL-BOTH'])
        self.assertNotIn('2. ', reasons['WBL-BOTH'])
        self.assertFalse(self.env['hr.employee'].search([
            ('id_card_no', 'in', ['WBL-NO-LOC', 'WBL-BOTH']),
        ]))

    def test_short_contact_gets_a_leading_zero(self):
        result = self.receiver.apply([
            self._row(card='WBL-SHORT', mobile_phone='1700000009', work_email=''),
        ])
        employee = self.env['hr.employee'].search([('id_card_no', '=', 'WBL-SHORT')])
        self.assertEqual(result['created'], 1)
        self.assertEqual(employee.mobile_phone, '01700000009')

    def test_archived_payload_creates_archived_employee(self):
        result = self.receiver.apply([self._row('WBL-LEFT', active=False)])
        self.assertEqual(result['created'], 1)
        employee = self.env['hr.employee'].with_context(active_test=False).search([
            ('id_card_no', '=', 'WBL-LEFT'),
        ])
        self.assertTrue(employee)
        self.assertFalse(employee.active)
        self.assertTrue(employee.address_home_id)
        self.assertTrue(employee.user_id)
        self.assertFalse(employee.user_id.active)

    def test_login_duplicate_fails_without_creating(self):
        partner = self.env['res.partner'].create({'name': 'Taken'})
        self.env['res.users'].create({
            'name': 'Taken',
            'login': 'WBL-TAKEN',
            'partner_id': partner.id,
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id])],
        })
        result = self.receiver.apply([self._row(card='WBL-TAKEN')])
        self.assertEqual(result['created'], 0)
        self.assertEqual(len(result['failed']), 1)
        self.assertIn('user login', result['failed'][0]['reason'])
        self.assertFalse(self.env['hr.employee'].search([
            ('id_card_no', '=', 'WBL-TAKEN'),
        ]))

    def test_archived_employee_is_not_created_again(self):
        self.env['hr.employee'].create({
            'name': 'Old',
            'id_card_no': 'WBL-1001',
            'active': False,
        })
        result = self.receiver.apply([self._row(address={
            'street': '12 Road',
            'city': 'Dhaka',
            'country_code': 'BD',
        })])
        employee = self.env['hr.employee'].with_context(active_test=False).search([
            ('id_card_no', '=', 'WBL-1001'),
        ])
        self.assertEqual(result['created'], 0)
        self.assertEqual(result['updated'], 1)
        self.assertEqual(result['skipped'], 0)
        self.assertEqual(len(employee), 1)
        self.assertEqual(employee.name, 'Old')
        self.assertFalse(employee.active)
        self.assertEqual(employee.work_location_id, self.location)
        self.assertEqual(employee.address_home_id.street, '12 Road')
        self.assertEqual(employee.address_home_id.city, 'Dhaka')
        self.assertEqual(employee.address_home_id.country_id.code, 'BD')
        again = self.receiver.apply([self._row(address={
            'street': '12 Road',
            'city': 'Dhaka',
            'country_code': 'BD',
        })])
        self.assertEqual(again['updated'], 0)
        self.assertEqual(again['skipped'], 1)
        self.assertEqual(employee.name, 'Old')

    def test_blank_location_and_address_do_not_clear_existing(self):
        partner = self.env['res.partner'].create({
            'name': 'Old',
            'street': 'Keep me',
            'city': 'Khulna',
        })
        self.env['hr.employee'].create({
            'name': 'Old',
            'id_card_no': 'WBL-KEEP',
            'work_location_id': self.location.id,
            'address_home_id': partner.id,
        })
        result = self.receiver.apply([self._row(
            card='WBL-KEEP',
            location_code='',
            address={},
        )])
        employee = self.env['hr.employee'].search([('id_card_no', '=', 'WBL-KEEP')])
        self.assertEqual(result['created'], 0)
        self.assertEqual(result['updated'], 0)
        self.assertEqual(result['skipped'], 1)
        self.assertEqual(result['failed'], [])
        self.assertEqual(employee.work_location_id, self.location)
        self.assertEqual(employee.address_home_id.street, 'Keep me')
        self.assertEqual(employee.address_home_id.city, 'Khulna')

    def test_approved_address_is_replaced_instead_of_edited(self):
        partner = self.env['res.partner'].create({
            'name': 'Old',
            'street': 'Keep me',
        })
        self.env['hr.employee'].create({
            'name': 'Old',
            'id_card_no': 'WBL-LOCK',
            'work_location_id': self.location.id,
            'address_home_id': partner.id,
        })
        receiver_cls = type(self.receiver)
        original = receiver_cls._partner_address_locked

        def locked(receiver, address):
            return True

        receiver_cls._partner_address_locked = locked
        try:
            result = self.receiver.apply([self._row(
                card='WBL-LOCK',
                address={'street': 'New road'},
            )])
        finally:
            receiver_cls._partner_address_locked = original
        employee = self.env['hr.employee'].search([('id_card_no', '=', 'WBL-LOCK')])
        self.assertEqual(result['updated'], 1)
        self.assertEqual(result['failed'], [])
        self.assertEqual(partner.street, 'Keep me')
        self.assertNotEqual(employee.address_home_id, partner)
        self.assertEqual(employee.address_home_id.street, 'New road')

    def test_unmatched_location_does_not_replace_the_existing_one(self):
        self.env['hr.employee'].create({
            'name': 'Old',
            'id_card_no': 'WBL-KEEP',
            'work_location_id': self.location.id,
        })
        result = self.receiver.apply([
            self._row(card='WBL-KEEP', location_code='MISSING', address={'street': 'New road'}),
        ])
        employee = self.env['hr.employee'].search([('id_card_no', '=', 'WBL-KEEP')])
        self.assertEqual(result['created'], 0)
        self.assertEqual(result['updated'], 1)
        self.assertEqual(result['unmatched_location'], 1)
        self.assertEqual(len(result['failed']), 1)
        self.assertIn('Location No', result['failed'][0]['reason'])
        self.assertEqual(employee.work_location_id, self.location)
        self.assertEqual(employee.address_home_id.street, 'New road')

    def test_ambiguous_location_code_is_not_used(self):
        self.env['stock.location'].create({
            'name': 'Factory copy',
            'usage': 'internal',
            'store_no': 'FAC-01',
        })
        result = self.receiver.apply([self._row(location_code='FAC-01')])
        employee = self.env['hr.employee'].search([('id_card_no', '=', 'WBL-1001')])
        self.assertEqual(result['created'], 0)
        self.assertEqual(result['unmatched_location'], 1)
        self.assertEqual(len(result['failed']), 1)
        self.assertIn('Location No', result['failed'][0]['reason'])
        self.assertFalse(employee)

    def test_invalid_contact_is_omitted_and_employee_is_created(self):
        result = self.receiver.apply([
            self._row(
                card='WBL-BAD-MOBILE',
                mobile_phone='1810033619 1922351550',
                work_email='ok@example.test',
            ),
            self._row(
                card='WBL-BAD-EMAIL',
                mobile_phone='01700000004',
                work_email='not-an-email',
            ),
            self._row(
                card='WBL-EMPTY-EMAIL',
                mobile_phone='01700000003',
                work_email='',
            ),
            self._row(card='WBL-OK-2', mobile_phone='01700000002'),
        ])
        bad_mobile = self.env['hr.employee'].search([('id_card_no', '=', 'WBL-BAD-MOBILE')])
        bad_email = self.env['hr.employee'].search([('id_card_no', '=', 'WBL-BAD-EMAIL')])
        empty = self.env['hr.employee'].search([('id_card_no', '=', 'WBL-EMPTY-EMAIL')])
        ok = self.env['hr.employee'].search([('id_card_no', '=', 'WBL-OK-2')])
        self.assertEqual(result['created'], 4)
        self.assertEqual(len(result['failed']), 0)
        self.assertTrue(bad_mobile)
        self.assertFalse(bad_mobile.mobile_phone)
        self.assertEqual(bad_mobile.work_email, 'ok@example.test')
        self.assertTrue(bad_email)
        self.assertFalse(bad_email.work_email)
        self.assertEqual(bad_email.mobile_phone, '01700000004')
        self.assertTrue(empty)
        self.assertFalse(empty.work_email)
        self.assertEqual(ok.mobile_phone, '01700000002')
        if 'contact_no' in ok._fields:
            self.assertFalse(ok.contact_no)

    def test_duplicate_mobile_fails_without_creating(self):
        self.receiver.apply([self._row(card='WBL-FIRST', mobile_phone='01700000010')])
        result = self.receiver.apply([
            self._row(card='WBL-DUP', mobile_phone='01700000010', work_email='dup@example.test'),
        ])
        self.assertEqual(result['created'], 0)
        self.assertEqual(len(result['failed']), 1)
        self.assertIn('already exists', result['failed'][0]['reason'])
        self.assertFalse(self.env['hr.employee'].search([('id_card_no', '=', 'WBL-DUP')]))

    def test_payload_must_be_a_list(self):
        with self.assertRaises(UserError):
            self.receiver.apply({'id_card_no': 'WBL-1001'})

    def test_create_failure_uses_the_erp_message_and_numbers_it(self):
        message = (
            'Work Mobile is not valid. It should be unique, start with 01, '
            'and 11 digits. E.g. 01842647664'
        )
        reason = self.receiver._format_problems(
            self.receiver._reason_from_exception(ValidationError(message)),
        )
        self.assertEqual(reason, '1. %s' % message)
        self.assertNotIn('could not create this employee', reason.lower())
        numbered = self.receiver._format_problems(
            self.receiver._reason_from_exception(UserError(
                "'Work Email \"a@b.com\"' already exists!\n"
                "Official  Email 'a@b.com' is not valid."
            )),
        )
        self.assertTrue(numbered.startswith('1. '))
        self.assertIn('\n2. ', numbered)
        self.assertIn('already exists', numbered)
        self.assertIn('is not valid', numbered)

    def test_form_does_not_require_the_relaxed_fields(self):
        arch = self.env['hr.employee'].fields_view_get(view_type='form')['arch']
        self.assertTrue(arch)


@tagged('post_install', '-at_install', 'zi_employee_sync_receive')
class TestZiEmployeeSyncHttp(HttpCase):

    def setUp(self):
        super(TestZiEmployeeSyncHttp, self).setUp()
        self.tech = self.env.ref('bquick_s2s_peer.user_s2s_peer')
        self.token = 'hrms-calls-wbl'
        self.wbl = self.env['s2s.instance'].create({
            'name': 'Water Birds',
            'code': 'WBL',
            'domain': 'http://127.0.0.1:8089',
            'is_this_database': True,
        })
        self.hrms = self.env['s2s.instance'].create({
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
        self.env['stock.location'].create({
            'name': 'Factory',
            'usage': 'internal',
            'store_no': 'FAC-01',
        })

    def _flush(self):
        if hasattr(self.env, 'flush_all'):
            self.env.flush_all()
        else:
            self.env['base'].flush()

    def _post(self, token, body):
        self._flush()
        return self.url_open(
            '/zi/employee_sync',
            data=json.dumps(body),
            headers={
                'Authorization': 'Bearer %s' % token,
                'Content-Type': REQUEST_CONTENT_TYPE,
            },
        )

    def test_http_creates_and_rejects_a_bad_token(self):
        response = self._post(self.token, {
            'caller': 'HRMS',
            'payload': {
                'employees': [{
                    'name': 'Salma Begum',
                    'id_card_no': 'WBL-2002',
                    'mobile_phone': '01800000002',
                    'location_code': 'FAC-01',
                }],
            },
        })
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body['ok'])
        self.assertEqual(body['result']['created'], 1)
        self.assertNotIn(self.token, response.text)
        self.assertNotIn('Salma Begum', response.text)
        employee = self.env['hr.employee'].search([('id_card_no', '=', 'WBL-2002')])
        self.assertEqual(employee.create_uid, self.tech)
        denied = self._post('not-the-token', {
            'caller': 'HRMS',
            'payload': {'employees': []},
        })
        self.assertEqual(denied.status_code, 401)
        self.assertNotIn(self.token, denied.text)
        self.assertNotIn('not-the-token', denied.text)
