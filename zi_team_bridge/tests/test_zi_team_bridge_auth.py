# -*- coding: utf-8 -*-
import json

from odoo.tests import tagged
from odoo.tests.common import HttpCase, SavepointCase

from odoo.addons.zi_team_bridge.models.hrms_team_v4_auth import TeamV4AuthError


@tagged('post_install', '-at_install', 'zi_team_bridge')
class TestZiTeamBridgeAuth(SavepointCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.access_token = 'bridge-s2s-test-token-abc'
        cls.icp = cls.env['ir.config_parameter'].sudo()
        cls.icp.set_param('hrms_team_v4.backend_code', 'ael')
        cls.icp.set_param('hrms_team_v4.access_token', cls.access_token)
        cls.admin = cls.env.ref('base.user_admin')

    def test_verify_success(self):
        class FakeRequest(object):
            headers = {'Authorization': 'Bearer %s' % self.access_token}
        claims, user = self.env['hrms.team.v4.auth'].verify(
            FakeRequest(), {'user_id': self.admin.id},
        )
        self.assertEqual(user.id, self.admin.id)
        self.assertEqual(claims['aud'], 'ael')
        self.assertEqual(claims['user_id'], self.admin.id)

    def test_verify_accepts_act_as_alias(self):
        class FakeRequest(object):
            headers = {'Authorization': 'Bearer %s' % self.access_token}
        claims, user = self.env['hrms.team.v4.auth'].verify(
            FakeRequest(), {'act_as': self.admin.id},
        )
        self.assertEqual(user.id, self.admin.id)

    def test_missing_token(self):
        class FakeRequest(object):
            headers = {}
        with self.assertRaises(TeamV4AuthError):
            self.env['hrms.team.v4.auth'].verify(
                FakeRequest(), {'user_id': self.admin.id},
            )

    def test_missing_user_id(self):
        class FakeRequest(object):
            headers = {'Authorization': 'Bearer %s' % self.access_token}
        with self.assertRaises(TeamV4AuthError):
            self.env['hrms.team.v4.auth'].verify(FakeRequest(), {})

    def test_invalid_token(self):
        class FakeRequest(object):
            headers = {'Authorization': 'Bearer wrong-token'}
        with self.assertRaises(TeamV4AuthError):
            self.env['hrms.team.v4.auth'].verify(
                FakeRequest(), {'user_id': self.admin.id},
            )

    def test_regenerate_invalidates_old_token(self):
        auth = self.env['hrms.team.v4.auth']
        new_token = auth.regenerate_access_token()
        self.assertNotEqual(new_token, self.access_token)

        class FakeRequestOld(object):
            headers = {'Authorization': 'Bearer %s' % self.access_token}
        with self.assertRaises(TeamV4AuthError):
            auth.verify(FakeRequestOld(), {'user_id': self.admin.id})

        class FakeRequestNew(object):
            headers = {'Authorization': 'Bearer %s' % new_token}
        claims, user = auth.verify(
            FakeRequestNew(), {'user_id': self.admin.id},
        )
        self.assertEqual(user.id, self.admin.id)


@tagged('post_install', '-at_install', 'zi_team_bridge')
class TestZiTeamBridgeHttp(HttpCase):

    def setUp(self):
        super().setUp()
        self.access_token = 'bridge-http-s2s-token'
        icp = self.env['ir.config_parameter'].sudo()
        icp.set_param('hrms_team_v4.backend_code', 'ael')
        icp.set_param('hrms_team_v4.access_token', self.access_token)
        self.admin = self.env.ref('base.user_admin')

    def _jsonrpc(self, route, params=None, headers=None):
        headers = headers or {}
        headers.setdefault('Content-Type', 'application/json')
        data = json.dumps({
            'jsonrpc': '2.0',
            'method': 'call',
            'params': params or {},
            'id': 1,
        })
        response = self.url_open(route, data=data.encode('utf-8'), headers=headers)
        body = response.json()
        if 'error' in body:
            raise AssertionError(body['error'])
        return body.get('result')

    def test_ping(self):
        result = self._jsonrpc('/api/v4/ping')
        self.assertEqual(result['status'], 200)
        self.assertTrue(result['response'][0]['ok'])
        self.assertEqual(result['response'][0]['backend'], 'ael')
        self.assertTrue(result['response'][0]['token_configured'])

    def test_me_success(self):
        result = self._jsonrpc(
            '/api/v4/me',
            params={'user_id': self.admin.id},
            headers={'Authorization': 'Bearer %s' % self.access_token},
        )
        self.assertEqual(result['status'], 200)
        self.assertEqual(result['response'][0]['id'], self.admin.id)
        self.assertEqual(result['response'][0]['aud'], 'ael')

    def test_me_invalid_token(self):
        result = self._jsonrpc(
            '/api/v4/me',
            params={'user_id': self.admin.id},
            headers={'Authorization': 'Bearer not-a-valid-token'},
        )
        self.assertEqual(result['status'], 401)

    def test_me_missing_user_id(self):
        result = self._jsonrpc(
            '/api/v4/me',
            headers={'Authorization': 'Bearer %s' % self.access_token},
        )
        self.assertEqual(result['status'], 401)


@tagged('post_install', '-at_install', 'zi_team_bridge')
class TestZiTeamBridgeTokenConfig(SavepointCase):

    def test_regenerate_downloads_pdf_and_hides_token(self):
        manager = self.env.ref('base.user_admin')
        manager.groups_id = [(4, self.env.ref(
            'zi_team_bridge.group_zi_team_bridge_manager').id)]
        Config = self.env['hrms.team.v4.config'].with_user(manager)
        wizard = Config.create({'backend_code': 'ael'})
        self.assertFalse(wizard.token_configured)

        action = wizard.action_open_regenerate_wizard()
        self.assertEqual(action.get('type'), 'ir.actions.act_window')
        self.assertEqual(action.get('res_model'), 'hrms.team.v4.token.regenerate.wizard')
        confirm = self.env['hrms.team.v4.token.regenerate.wizard'].browse(
            action['res_id'])
        action = confirm.action_confirm_regenerate()
        self.assertEqual(action.get('type'), 'ir.actions.report')
        self.assertIn(
            'zi_team_bridge.report_team_v4_access_token',
            action.get('report_name', ''),
        )

        wizard.invalidate_cache()
        wizard = Config.browse(wizard.id)
        self.assertTrue(wizard.token_configured)
        stored = self.env['ir.config_parameter'].sudo().get_param(
            'hrms_team_v4.access_token')
        self.assertTrue(stored)
        self.assertNotIn(stored, wizard.token_status or '')

        class FakeRequest(object):
            headers = {'Authorization': 'Bearer %s' % stored}
        _claims, user = self.env['hrms.team.v4.auth'].verify(
            FakeRequest(), {'user_id': manager.id},
        )
        self.assertEqual(user.id, manager.id)

    def test_non_manager_cannot_regenerate(self):
        from odoo.exceptions import AccessError
        user = self.env['res.users'].create({
            'name': 'ZI Team Bridge Non Manager',
            'login': 'zi.team.bridge.nonmanager@test.example.com',
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id])],
        })
        Config = self.env['hrms.team.v4.config'].with_user(user)
        with self.assertRaises(AccessError):
            Config.create({'backend_code': 'ael'})
