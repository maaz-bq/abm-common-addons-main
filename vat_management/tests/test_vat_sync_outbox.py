# -*- coding: utf-8 -*-
import hashlib
import json
import uuid
from unittest.mock import patch

from odoo.addons.queue_job.exception import RetryableJobError
from odoo.addons.vat_management.models import vat_sync_outbox as outbox_module
from odoo.addons.vat_management.models.vat_api_http import (
    HASH_ALGORITHM,
    jcs_dumps,
    normalize_sync_row,
    payload_hash,
)
from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

GATEWAY = 'odoo.addons.vat_management.models.vat_api_gateway'
OUTBOX = 'odoo.addons.vat_management.models.vat_sync_outbox'


class _FakeResponse(object):
    def __init__(self, status_code, payload=None):
        self.status_code = status_code
        self._payload = payload or {}
        self.text = json.dumps(self._payload)

    def json(self):
        return self._payload


@tagged('post_install', '-at_install', 'vat_management')
class TestVatPayloadHash(TransactionCase):

    def test_jcs_rfc8785_example(self):
        value = json.loads(
            '{"numbers": [333333333.33333329, 1E30, 4.50, 2e-3, 0.000000000000000000000000001],'
            ' "string": "\\u20ac$\\u000F\\u000aA\'\\u0042\\u0022\\u005c\\\\\\"\\/",'
            ' "literals": [null, true, false]}'
        )
        self.assertEqual(
            jcs_dumps(value),
            '{"literals":[null,true,false],'
            '"numbers":[333333333.3333333,1e+30,4.5,0.002,1e-27],'
            '"string":"\u20ac$\\u000f\\nA\'B\\"\\\\\\\\\\"/"}',
        )

    def test_jcs_sorts_keys_by_utf16_and_integral_floats(self):
        self.assertEqual(jcs_dumps({'b': 1.0, 'a': 0, '\u00e9': 2}), '{"a":0,"b":1,"\u00e9":2}')
        self.assertEqual(jcs_dumps({'x': 10.5, 'y': -0.0001}), '{"x":10.5,"y":-0.0001}')

    def test_normalize_drops_empty_strings_and_transport_keys_keeps_zero(self):
        row = normalize_sync_row({
            'A': '', 'B': '  ', 'C': None, 'D': 0, 'E': 0.0, 'F': 'x',
            'sync_operation_id': 'abc', 'SYNC_OPERATION_ID': 'abc',
        })
        self.assertEqual(row, {'D': 0, 'E': 0.0, 'F': 'x'})

    def test_hash_is_sha256_of_jcs_and_ignores_transport_and_order(self):
        row = {'UNITCODE': 'U1', 'UNITNAME': 'Box', 'STTS_FLAG': 0, 'OPT': ''}
        expected = hashlib.sha256(
            b'{"STTS_FLAG":0,"UNITCODE":"U1","UNITNAME":"Box"}'
        ).hexdigest()
        self.assertEqual(payload_hash(row), expected)
        shuffled = {'STTS_FLAG': 0, 'sync_operation_id': 'zzz', 'UNITNAME': 'Box', 'UNITCODE': 'U1'}
        self.assertEqual(payload_hash(shuffled), expected)
        self.assertNotEqual(payload_hash(dict(row, UNITNAME='Crate')), expected)
        self.assertEqual(HASH_ALGORITHM, 'vat-jcs-sha256-v1')


@tagged('post_install', '-at_install', 'vat_management')
class TestVatSyncOutbox(TransactionCase):

    _uom_numeric_seq = 910_000_000

    def setUp(self):
        super().setUp()
        # No-delay: Job A and Job B run inline, so a whole pipeline can be asserted in one test.
        self.env = self.env(context=dict(self.env.context, test_queue_job_no_delay=True))
        self.env['vat.api.config'].search([('active', '=', True)]).write({'active': False})
        self.config = self.env['vat.api.config'].create({
            'name': 'Test VAT API',
            'base_url': 'https://abm-vat-tax.vercel.app',
            'active': True,
            'batch_limit': 500,
            'sync_phase2_enabled': False,
            'auto_sync_batch_http': False,
        })
        self.Outbox = self.env['vat.sync.outbox']
        self.uom = self._make_uom()
        self.calls = []
        self.responses = []

    def _next_numeric_uom_identifier(self):
        TestVatSyncOutbox._uom_numeric_seq += 1
        return str(TestVatSyncOutbox._uom_numeric_seq)

    def _unused_span_identifier(self, low=95000, high=99998):
        used = set(
            self.env['uom.uom'].with_context(active_test=False).search([]).mapped('unique_identifier')
        )
        for n in range(low, high + 1):
            s = str(n)
            if s not in used:
                return s
        self.fail('No free span unique_identifier in %s–%s' % (low, high))

    def _make_uom(self, identifier=None):
        if identifier is None:
            identifier = self._next_numeric_uom_identifier()
        return self.env['uom.uom'].create({
            'name': 'VAT Outbox UoM %s' % uuid.uuid4().hex[:6],
            'category_id': self.env.ref('uom.product_uom_categ_unit').id,
            'uom_type': 'bigger',
            'factor_inv': 1.0,
            'factor': 2.0,
            'rounding': 0.01,
            'unique_identifier': identifier,
        })

    def _enable(self, **flags):
        self.config.write(dict({'auto_sync_enabled': True}, **flags))

    def _ensure_outbox(self, entity, res_id, **vals):
        """One outbox row per (entity, res_id); pilot DBs may already have rows from live sync."""
        self.Outbox.search([('entity', '=', entity), ('res_id', '=', res_id)]).unlink()
        return self.Outbox.create(dict({'entity': entity, 'res_id': res_id}, **vals))

    def _fake_post(self, url, data, headers, timeout, verify):
        self.calls.append((url, json.loads(data), headers))
        if self.responses:
            return self.responses.pop(0)
        return _FakeResponse(201, {'ok': True})

    def _patches(self):
        return (
            patch('%s.totp_secret_from_env' % OUTBOX, return_value='C5GX6M3QGQWRWLK7'),
            patch('%s.totp_secret_from_env' % GATEWAY, return_value='C5GX6M3QGQWRWLK7'),
            patch('%s.generate_totp' % GATEWAY, return_value='123456'),
            patch('%s.requests.post' % GATEWAY, side_effect=self._fake_post),
        )

    def _run(self, func):
        patches = self._patches()
        for item in patches:
            item.start()
        try:
            return func()
        finally:
            for item in reversed(patches):
                item.stop()

    def _unit_outbox(self, uom=None):
        uom = uom or self.uom
        return self.Outbox.search([('entity', '=', 'unit'), ('res_id', '=', uom.id)])

    def test_disabled_flag_keeps_legacy_path(self):
        self.assertFalse(self.Outbox.entity_enabled('unit'))
        self._enable(auto_sync_unit=False)
        self.assertFalse(self.Outbox.entity_enabled('unit'))
        self.assertTrue(self.Outbox.entity_enabled('customer'))
        self.assertFalse(self.Outbox.entity_enabled('sale'))

    def test_gateway_schedule_uses_outbox_when_enabled(self):
        self._enable()
        gateway = self.env['vat.api.gateway']
        with patch.object(type(gateway), 'push_scheduled') as legacy:
            self._run(lambda: gateway.schedule('unit', [self.uom.id]))
        legacy.assert_not_called()
        self.assertEqual(self._unit_outbox().state, 'synced')

    def test_unit_syncs_with_idempotency_key_and_updates_hash_on_success(self):
        self._enable()
        self._run(lambda: self.Outbox.enqueue_records('unit', [self.uom.id]))
        outbox = self._unit_outbox()
        self.assertEqual(outbox.state, 'synced')
        self.assertEqual(len(self.calls), 1)
        url, body, headers = self.calls[0]
        self.assertTrue(url.endswith('/api/units'))
        self.assertEqual(headers['Idempotency-Key'], outbox.sync_operation_id)
        self.assertEqual(body, [{
            'UNITCODE': self.uom.unique_identifier,
            'UNITNAME': self.uom.name,
            'STTS_FLAG': 0,
        }])
        self.assertTrue(outbox.last_synced_hash)
        self.assertEqual(outbox.last_synced_hash, outbox.payload_hash)
        self.assertEqual(outbox.last_synced_hash, payload_hash(body[0]))
        log = self.env['vat.api.log'].search([('sync_operation_id', '=', outbox.sync_operation_id)])
        self.assertTrue(log and log[0].success)

    def test_unchanged_payload_does_not_post_again_and_change_does(self):
        self._enable()
        self._run(lambda: self.Outbox.enqueue_records('unit', [self.uom.id]))
        first_operation = self._unit_outbox().sync_operation_id
        self._run(lambda: self.Outbox.enqueue_records('unit', [self.uom.id]))
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self._unit_outbox().state, 'synced')
        self._run(lambda: self.uom.write({'name': 'Renamed %s' % uuid.uuid4().hex[:6]}))
        self._run(lambda: self.Outbox.enqueue_records('unit', [self.uom.id]))
        self.assertEqual(len(self.calls), 2)
        self.assertNotEqual(self._unit_outbox().sync_operation_id, first_operation)
        self.assertEqual(self.calls[1][2]['Idempotency-Key'], self._unit_outbox().sync_operation_id)

    def test_validation_failure_marks_failed_without_post(self):
        self._enable()
        self.uom.write({'unique_identifier': False})
        self._run(lambda: self.Outbox.enqueue_records('unit', [self.uom.id]))
        outbox = self._unit_outbox()
        self.assertEqual(outbox.state, 'failed')
        self.assertIn('UNITCODE', outbox.last_error)
        self.assertFalse(self.calls)
        self.assertFalse(outbox.last_synced_hash)
        self.assertFalse(self.config.sync_hold_active)

    def test_http_failure_keeps_last_hash_and_sets_global_hold(self):
        self._enable()
        self._run(lambda: self.Outbox.enqueue_records('unit', [self.uom.id]))
        synced_hash = self._unit_outbox().last_synced_hash
        self.responses = [_FakeResponse(400, {'ok': False, 'error': 'Bad row'})]
        self._run(lambda: self.uom.write({'name': 'Changed %s' % uuid.uuid4().hex[:6]}))
        outbox = self._unit_outbox()
        self.assertEqual(outbox.state, 'failed')
        self.assertEqual(outbox.last_error, 'Bad row')
        self.assertEqual(outbox.last_synced_hash, synced_hash)
        self.assertNotEqual(outbox.payload_hash, synced_hash)
        self.assertTrue(self.config.sync_hold_active)
        self.assertEqual(self.config.sync_hold_outbox_id, outbox)

        # Another row cannot POST while the hold is on, and Job A does not enqueue Job B.
        other_uom = self._run(lambda: self._make_uom())
        calls_before = len(self.calls)
        self._run(lambda: self.Outbox.enqueue_records('unit', [other_uom.id]))
        other = self._unit_outbox(other_uom)
        self.assertEqual(other.state, 'pending')
        self.assertEqual(len(self.calls), calls_before)
        other.write({'sync_operation_id': 'forced'})
        with self.assertRaises(RetryableJobError):
            self._run(lambda: other._job_post_row('forced'))

        # Releasing the hold re-checks the blocker; the sweep then picks the other row up.
        self.responses = [_FakeResponse(201, {'ok': True})]
        with patch.object(type(self.Outbox), 'cron_sweep'):
            self._run(lambda: self.config.action_release_sync_hold())
        self.assertFalse(self.config.sync_hold_active)
        self.assertEqual(self._unit_outbox().state, 'synced')
        self._run(lambda: self.Outbox.enqueue_records('unit', [other_uom.id]))
        self.assertEqual(self._unit_outbox(other_uom).state, 'synced')

    def test_blocking_row_success_clears_hold(self):
        self._enable()
        self.responses = [_FakeResponse(500, {'ok': False, 'error': 'boom'})]
        self._run(lambda: self.Outbox.enqueue_records('unit', [self.uom.id]))
        outbox = self._unit_outbox()
        self.assertEqual(outbox.state, 'failed')
        self.assertTrue(self.config.sync_hold_active)
        self._run(outbox.action_retry)
        self.assertEqual(outbox.state, 'synced')
        self.assertFalse(self.config.sync_hold_active)

    def test_transient_503_reuses_operation_id_then_fails_after_max_attempts(self):
        self._enable()
        self.responses = [_FakeResponse(503, {'retryAfter': 1})] * outbox_module.MAX_POST_ATTEMPTS
        self._run(lambda: self.Outbox.enqueue_records('unit', [self.uom.id]))
        outbox = self._unit_outbox()
        keys = {call[2]['Idempotency-Key'] for call in self.calls}
        self.assertEqual(len(self.calls), outbox_module.MAX_POST_ATTEMPTS)
        self.assertEqual(keys, {outbox.sync_operation_id})
        self.assertEqual(outbox.state, 'failed')
        self.assertTrue(self.config.sync_hold_active)

    def test_transient_503_then_success(self):
        self._enable()
        self.responses = [_FakeResponse(503), _FakeResponse(201, {'ok': True})]
        self._run(lambda: self.Outbox.enqueue_records('unit', [self.uom.id]))
        outbox = self._unit_outbox()
        self.assertEqual(outbox.state, 'synced')
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(
            self.calls[0][2]['Idempotency-Key'], self.calls[1][2]['Idempotency-Key'])

    def _sql_set_product_code(self, product, code):
        """GDL approved templates block ORM writes to product_code (stored on template)."""
        self.env.cr.execute(
            'UPDATE product_template SET product_code = %s WHERE id = %s',
            (code if code is not False else None, product.product_tmpl_id.id),
        )
        tmpl = product.product_tmpl_id
        tmpl.invalidate_cache(['product_code'], tmpl.ids)
        product.invalidate_cache(['product_code'], product.ids)

    def _existing_product(self):
        """Reuse a product from the DB (product creation needs project-specific category setup)."""
        Product = self.env['product.product']
        product = Product.search([
            ('uom_id', '!=', False),
            ('product_tmpl_id.state', '!=', 'approve'),
        ], limit=1)
        if not product:
            product = Product.search([('uom_id', '!=', False)], limit=1)
        if not product:
            self.skipTest('No product in the database.')
        product.uom_id.write({'unique_identifier': self._next_numeric_uom_identifier()})
        if not (product.product_code and str(product.product_code).strip() and product.product_code != '/'):
            self._sql_set_product_code(product, 'VATTEST%d' % product.id)
        return product

    def _enqueue_product(self, product):
        with patch.object(type(self.Outbox), '_is_eligible', return_value=True), \
                patch.object(type(self.Outbox), '_validate_row', return_value=''):
            self._run(lambda: self.Outbox.enqueue_records('product', [product.id]))
        return self.Outbox.search([('entity', '=', 'product'), ('res_id', '=', product.id)])

    def test_product_waits_for_unit_then_posts_with_unique_identifier(self):
        product = self._existing_product()
        uom = product.uom_id
        self._enable()
        outbox = self._enqueue_product(product)
        # Unit was enqueued as upstream and synced; the blocked product was released and posted.
        self.assertEqual(self._unit_outbox(uom).state, 'synced')
        self.assertEqual(outbox.state, 'synced')
        urls = [call[0] for call in self.calls]
        self.assertTrue(urls[0].endswith('/api/units'))
        self.assertTrue(urls[-1].endswith('/api/products'))
        self.assertEqual(self.calls[-1][1][0]['UNITID'], int(uom.unique_identifier))

    def test_product_blocked_when_unit_fails(self):
        product = self._existing_product()
        uom = product.uom_id
        self._enable()
        self.responses = [_FakeResponse(400, {'ok': False, 'error': 'unit rejected'})]
        outbox = self._enqueue_product(product)
        self.assertEqual(self._unit_outbox(uom).state, 'failed')
        self.assertIn(outbox.state, ('blocked_dependency', 'pending'))
        self.assertFalse(any(call[0].endswith('/api/products') for call in self.calls))

    # ------------------------------------------------------------------
    # Mapper / gate unit tests (no HTTP)
    # ------------------------------------------------------------------
    def test_unit_identifier_value_uses_unique_identifier(self):
        uom = self._make_uom('1234')
        self.assertEqual(self.Outbox._unit_identifier_value(uom), 1234)
        with self.assertRaises(ValidationError):
            uom.write({'unique_identifier': 'VAT-ALPHA-1'})
        uom.write({'unique_identifier': False})
        self.assertIsNone(self.Outbox._unit_identifier_value(uom))

    def test_product_row_unitid_comes_from_unique_identifier_not_name(self):
        product = self._existing_product()
        uom = product.uom_id
        outbox = self.Outbox.create({
            'entity': 'product', 'res_id': product.id, 'record_name': product.display_name,
        })
        row = outbox._build_row(product)
        self.assertEqual(row['UNITID'], int(uom.unique_identifier))
        self.assertNotEqual(row['UNITID'], uom.name)
        uom.unique_identifier = '987'
        self.assertEqual(outbox._build_row(product)['UNITID'], 987)

    def test_dependencies_require_unit_with_unique_identifier(self):
        product = self._existing_product()
        uom = product.uom_id
        outbox = self._ensure_outbox(
            'product', product.id, record_name=product.display_name,
        )
        self.assertEqual(outbox._dependencies(product), [('unit', uom.id)])
        unit_outbox = self._ensure_outbox('unit', uom.id, record_name=uom.name)
        self.assertEqual(unit_outbox._dependencies(uom), [])

    def test_gate_blocks_until_unit_synced_then_passes(self):
        product = self._existing_product()
        uom = product.uom_id
        self._enable()
        outbox = self._ensure_outbox(
            'product', product.id, record_name=product.display_name,
        )
        unit_outbox = self._ensure_outbox(
            'unit', uom.id, record_name=uom.name, state='pending',
        )
        # No-delay context would run jobs inline; use plain context so the gate stays pure.
        outbox = outbox.with_context(test_queue_job_no_delay=False)
        with patch.object(type(self.Outbox), '_enqueue_evaluate'):
            self.assertTrue(outbox._gate_dependencies(product))
        self.assertEqual(outbox.state, 'blocked_dependency')
        self.assertEqual(outbox.blocked_by, 'unit:%s' % uom.id)

        unit_outbox.write({
            'state': 'synced', 'payload_hash': 'abc', 'last_synced_hash': 'abc',
        })
        self.assertFalse(outbox._gate_dependencies(product))

        # Unit changed after sync (hash differs): still not satisfied.
        unit_outbox.write({'payload_hash': 'def'})
        with patch.object(type(self.Outbox), '_enqueue_evaluate'):
            self.assertTrue(outbox._gate_dependencies(product))

    def test_uom_unique_identifier_rejects_non_digits(self):
        uom = self._make_uom('42')
        with self.assertRaises(ValidationError):
            uom.write({'unique_identifier': 'Pcs1'})

    def test_assign_integer_unique_identifiers_repairs_bad_values(self):
        span_code = self._unused_span_identifier()
        preserved = self._make_uom(span_code)
        outside_span = self._make_uom('998001001')
        legacy = self._make_uom('42')
        bad = self.env['uom.uom'].with_context(active_test=False).create({
            'name': 'VAT bad UoM %s' % uuid.uuid4().hex[:6],
            'category_id': self.env.ref('uom.product_uom_categ_unit').id,
            'uom_type': 'bigger',
            'factor_inv': 1.0,
            'factor': 2.0,
            'rounding': 0.01,
        })
        bad_code = 'Pcs%s' % uuid.uuid4().hex[:6]
        self.env.cr.execute(
            "UPDATE uom_uom SET unique_identifier = %s WHERE id = %s",
            (bad_code, bad.id),
        )
        bad.invalidate_cache(['unique_identifier'], [bad.id])
        self.env.cr.execute('SAVEPOINT vat_assign_uom_identifiers')
        try:
            self.env['uom.uom'].assign_integer_unique_identifiers()
            preserved_val = preserved.unique_identifier
            outside_val = outside_span.unique_identifier
            legacy_val = legacy.unique_identifier
            bad_val = bad.unique_identifier
        finally:
            self.env.cr.execute('ROLLBACK TO SAVEPOINT vat_assign_uom_identifiers')
            for rec in (preserved, outside_span, legacy, bad):
                rec.invalidate_cache(['unique_identifier'], [rec.id])
        self.assertEqual(preserved_val, span_code)
        self.assertNotEqual(outside_val, '998001001')
        self.assertNotEqual(legacy_val, '42')
        for val in (outside_val, legacy_val, bad_val):
            self._assert_span_unique_identifier(val)
        self.assertNotEqual(bad_val, bad_code)
        self.assertNotEqual(bad_val, preserved_val)

    def _assert_span_unique_identifier(self, value):
        self.assertTrue(value.isdigit())
        n = int(value)
        self.assertGreaterEqual(n, 10000)
        self.assertLessEqual(n, 99999)

    def test_product_outbox_fails_without_product_code(self):
        product = self._existing_product()
        snapshot = product.product_code
        self._sql_set_product_code(product, False)
        outbox = self.Outbox.create({
            'entity': 'product',
            'res_id': product.id,
            'record_name': product.display_name,
        })
        row = outbox._build_row(product)
        error = outbox._validate_row(row, record=product)
        self.assertIn('product_code', error)
        self._sql_set_product_code(product, snapshot)

    def test_product_outbox_fails_when_product_code_missing(self):
        product = self._existing_product()
        snapshot = product.product_code
        self.addCleanup(lambda: self._sql_set_product_code(product, snapshot))
        self._sql_set_product_code(product, False)
        self._enable()
        with patch.object(type(self.Outbox), '_is_eligible', return_value=True):
            self._run(lambda: self.Outbox.enqueue_records('product', [product.id]))
        outbox = self.Outbox.search([('entity', '=', 'product'), ('res_id', '=', product.id)])
        self.assertEqual(outbox.state, 'failed')
        self.assertIn('product_code', outbox.last_error)
        self.assertFalse(self.calls)

    def test_product_outbox_fails_when_unit_identifier_not_numeric(self):
        product = self._existing_product()
        uom = product.uom_id
        self.env.cr.execute(
            "UPDATE uom_uom SET unique_identifier = %s WHERE id = %s",
            ('Pcs9', uom.id),
        )
        uom.invalidate_cache(['unique_identifier'], [uom.id])
        self._enable()
        with patch.object(type(self.Outbox), '_is_eligible', return_value=True):
            self._run(lambda: self.Outbox.enqueue_records('product', [product.id]))
        outbox = self.Outbox.search([('entity', '=', 'product'), ('res_id', '=', product.id)])
        self.assertEqual(outbox.state, 'failed')
        self.assertIn('UNITID', outbox.last_error)
        self.assertFalse(self.calls)
