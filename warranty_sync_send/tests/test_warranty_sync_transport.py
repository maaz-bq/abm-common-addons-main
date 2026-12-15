# -*- coding: utf-8 -*-
from unittest.mock import patch

from odoo.tests import tagged
from odoo.tests.common import SavepointCase


@tagged('post_install', '-at_install', 'warranty_sync_send')
class TestWarrantySyncTransport(SavepointCase):

    def setUp(self):
        super(TestWarrantySyncTransport, self).setUp()
        Instance = self.env['s2s.instance']
        hrms = Instance.search([('code', '=', 'HRMS')], limit=1)
        if not hrms:
            hrms = Instance.create({
                'name': 'HRMS',
                'code': 'HRMS',
                'domain': 'https://hrm.example.test',
                'is_this_database': False,
            })
        own = Instance.search([('is_this_database', '=', True)], limit=1)
        if not own:
            own = Instance.create({
                'name': 'Test ERP',
                'code': 'TST',
                'domain': 'https://erp.example.test',
                'is_this_database': True,
            })
        outbound = self.env['s2s.outbound'].search([
            ('instance_id', '=', hrms.id),
            ('active', '=', True),
        ], limit=1)
        if not outbound:
            self.env['s2s.outbound'].create({
                'instance_id': hrms.id,
                'token': 'erp-to-hrms-test',
            })

    def test_push_events_calls_bridge_with_chunk(self):
        captured = {}

        def fake_call(self, peer, path, payload=None, timeout=None, **kwargs):
            captured['peer'] = peer
            captured['path'] = path
            captured['payload'] = payload
            captured['timeout'] = timeout
            events = payload.get('events') or []
            return {
                'results': [
                    {'ok': True, 'product_serial': e.get('product_serial'), 'warranty_record_id': 1}
                    for e in events
                ],
            }

        events = [{'event': 'delivery', 'product_serial': 'SN-1'}]
        with patch.object(type(self.env['s2s.bridge']), 'call', fake_call):
            result = self.env['warranty.sync.transport'].push_events(events)
        self.assertEqual(captured['peer'], 'HRMS')
        self.assertEqual(captured['path'], '/warranty/sync')
        self.assertEqual(len(captured['payload']['events']), 1)
        self.assertEqual(len(result['results']), 1)
        self.assertTrue(result['results'][0]['ok'])
