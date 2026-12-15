# -*- coding: utf-8 -*-
import time

from odoo.tests import tagged
from odoo.tests.common import SavepointCase

from odoo.addons.zi_team_bridge.utils.jwt_hs256 import decode_hs256, encode_hs256


@tagged('post_install', '-at_install', 'zi_team_bridge')
class TestZiTeamBridgeJwtHs256(SavepointCase):

    def test_roundtrip(self):
        secret = 'bridge-unit-test-secret'
        payload = {
            'iss': 'hrms',
            'aud': 'ael',
            'sub': '10',
            'emp': 5,
            'act_as': 2,
            'iat': int(time.time()),
            'exp': int(time.time()) + 300,
            'jti': 'bridge-jti',
        }
        token = encode_hs256(payload, secret)
        claims = decode_hs256(token, secret, audience='ael', issuer='hrms')
        self.assertEqual(claims['act_as'], 2)
