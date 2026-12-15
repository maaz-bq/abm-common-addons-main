# -*- coding: utf-8 -*-
import json
from unittest.mock import patch

import odoo.release
from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from odoo.addons.bquick_s2s_peer.models.s2s_errors import S2SPeerAuthError
from odoo.addons.bquick_s2s_peer.models.s2s_http import REQUEST_CONTENT_TYPE

if odoo.release.version_info[0] >= 14:
    from odoo.tests.common import TransactionCase as BridgeCase
else:
    from odoo.tests.common import SavepointCase as BridgeCase


class FakeRequest(object):

    def __init__(self, token=None, body=None, remote_addr='127.0.0.1'):
        self.headers = {}
        if token is not None:
            self.headers['Authorization'] = 'Bearer %s' % token
        if body is None:
            body = '{}'
        if isinstance(body, bytes):
            self._body = body
        else:
            self._body = body.encode('utf-8')
        self.remote_addr = remote_addr

    def get_data(self, as_text=False):
        if as_text:
            return self._body.decode('utf-8')
        return self._body


class FakeResponse(object):

    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload
        self.text = json.dumps(payload)

    def json(self):
        return self._payload


@tagged('post_install', '-at_install', 'bquick_s2s_peer')
class TestS2SPeer(BridgeCase):

    def setUp(self):
        super(TestS2SPeer, self).setUp()
        self.tech = self.env.ref('bquick_s2s_peer.user_s2s_peer')
        self.hrms = self.env['s2s.instance'].create({
            'name': 'HRMS',
            'code': 'HRMS',
            'domain': 'https://hrm.example.com',
            'is_this_database': True,
        })
        self.wbl = self.env['s2s.instance'].create({
            'name': 'Water Birds',
            'code': 'WBL',
            'domain': 'https://erp.example.com',
        })
        self.outbound_token = 'outbound-token'
        self.inbound_token = 'inbound-token'
        self.outbound = self.env['s2s.outbound'].create({
            'instance_id': self.wbl.id,
            'token': self.outbound_token,
        })
        self.inbound = self.env['s2s.inbound'].create({
            'instance_id': self.wbl.id,
            'token': self.inbound_token,
            'user_id': self.tech.id,
        })
        self.manager_password = 'S2S-Test-1'
        self.manager = self.env['res.users'].with_context(
            no_reset_password=True,
            mail_create_nolog=True,
            mail_create_nosubscribe=True,
        ).create({
            'name': 'S2S Manager',
            'login': 's2s.manager.test',
            'password': self.manager_password,
            'groups_id': [(6, 0, [
                self.env.ref('bquick_s2s_peer.group_s2s_peer_manager').id,
            ])],
        })

    def _confirmed(self, records):
        return records.sudo().with_context(s2s_password_confirmed=True)

    def _edit_outbound(self, password=None, **vals):
        wizard = self.env['s2s.outbound.edit'].with_user(self.manager).create({
            'outbound_id': self.outbound.id,
            'instance_id': vals.get('instance_id', self.outbound.instance_id.id),
            'token_input': vals.get('token_input', False),
            'active': vals.get('active', self.outbound.active),
            'password': self.manager_password if password is None else password,
        })
        return wizard.action_confirm()

    def _edit_inbound(self, password=None, **vals):
        wizard = self.env['s2s.inbound.edit'].with_user(self.manager).create({
            'inbound_id': self.inbound.id,
            'instance_id': vals.get('instance_id', self.inbound.instance_id.id),
            'user_id': vals.get('user_id', self.inbound.user_id.id),
            'allowed_ips': vals.get('allowed_ips', self.inbound.allowed_ips),
            'active': vals.get('active', self.inbound.active),
            'password': self.manager_password if password is None else password,
        })
        return wizard.action_confirm()

    def _accept(self, token, body, remote_addr='127.0.0.1'):
        return self.env['s2s.bridge'].accept(FakeRequest(
            token=token,
            body=json.dumps(body),
            remote_addr=remote_addr,
        ))

    def test_call_uses_instance_domain(self):
        captured = {}

        def fake_post(url, data=None, headers=None, timeout=None, **kwargs):
            captured['url'] = url
            captured['headers'] = headers
            captured['data'] = data
            captured['verify'] = kwargs.get('verify')
            return FakeResponse(200, {'ok': True, 'result': {'uid': 7}})

        with patch(
            'odoo.addons.bquick_s2s_peer.models.s2s_bridge.requests.post',
            fake_post,
        ):
            result = self.env['s2s.bridge'].call('WBL', '/s2s_peer/ping', {'x': 1})
        self.assertEqual(result, {'uid': 7})
        self.assertEqual(captured['url'], 'https://erp.example.com/s2s_peer/ping')
        self.assertEqual(
            captured['headers']['Authorization'],
            'Bearer %s' % self.outbound_token,
        )
        self.assertEqual(captured['headers']['Content-Type'], REQUEST_CONTENT_TYPE)
        body = json.loads(captured['data'].decode('utf-8'))
        self.assertEqual(body['caller'], 'HRMS')
        self.assertEqual(body['payload'], {'x': 1})

    def test_accept_matches_caller_instance(self):
        trust, payload, env = self._accept(
            self.inbound_token,
            {'caller': 'WBL', 'payload': {'a': 1}},
        )
        self.assertEqual(trust, self.inbound)
        self.assertEqual(payload, {'a': 1})
        self.assertEqual(env.uid, self.tech.id)
        with self.assertRaises(S2SPeerAuthError):
            self._accept(self.inbound_token, {'caller': 'HRMS', 'payload': {}})

    def test_only_one_this_database(self):
        other = self.env['s2s.instance'].create({
            'name': 'GDL',
            'code': 'GDL',
            'domain': 'https://gdl.example.com',
            'is_this_database': True,
        })
        self.assertTrue(other.is_this_database)
        self.assertFalse(self.hrms.is_this_database)

    def test_instance_cannot_be_deleted_or_archived_when_used(self):
        with self.assertRaises(UserError):
            self.wbl.unlink()
        with self.assertRaises(UserError):
            self.wbl.write({'active': False})
        self._edit_outbound(active=False)
        self._edit_inbound(active=False)
        company = self.env['res.company'].create({
            'name': 'Uses WBL',
            's2s_instance_id': self.wbl.id,
        })
        with self.assertRaises(UserError):
            self.wbl.write({'active': False})
        company.write({'s2s_instance_id': False})
        self.wbl.write({'active': False})
        self.assertFalse(self.wbl.active)

    def test_outbound_edit_requires_password(self):
        with self.assertRaises(UserError):
            self.outbound.with_user(self.manager).write({'active': False})
        with self.assertRaises(UserError):
            self._edit_outbound(password='wrong', active=False)
        self._edit_outbound(active=False)
        self.assertFalse(self.outbound.active)

    def test_company_field(self):
        company = self.env['res.company'].create({
            'name': 'WBL Co',
            's2s_instance_id': self.wbl.id,
        })
        self.assertEqual(company.s2s_instance_id, self.wbl)

    def test_bad_domain_rejected(self):
        with self.assertRaises(ValidationError):
            self.env['s2s.instance'].create({
                'name': 'Bad',
                'code': 'BAD',
                'domain': 'ftp://bad.example.com',
            })
