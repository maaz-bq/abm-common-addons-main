# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from unittest.mock import patch

from odoo.tests.common import TransactionCase


class TestVatSyncOkInvalidate(TransactionCase):

    def setUp(self):
        super(TestVatSyncOkInvalidate, self).setUp()
        self.env['vat.sync.gate'].init_gates()

    def test_uom_mapped_write_clears_unit_sync_ok(self):
        uom = self.env['uom.uom'].create({
            'name': 'VAT Sync Box',
            'category_id': self.env.ref('uom.product_uom_categ_unit').id,
            'uom_type': 'bigger',
            'factor': 10.0,
            'unique_identifier': '10991',
        })
        uom.write({'unit_sync_ok': True})
        self.assertTrue(uom.unit_sync_ok)
        uom.write({'name': 'VAT Sync Box Updated'})
        self.assertFalse(uom.unit_sync_ok)

    def test_partner_mapped_write_clears_customer_sync_ok(self):
        partner = self.env['res.partner'].create({
            'name': 'VAT Sync Customer',
            'partner_code': 'VSYNC-C1',
            'mobile_customer_type': 'retail',
        })
        partner.write({'customer_sync_ok': True})
        self.assertTrue(partner.customer_sync_ok)
        partner.write({'city': 'Dhaka'})
        self.assertFalse(partner.customer_sync_ok)

    def test_product_list_price_clears_product_sync_ok(self):
        tag = self.env['product.tags'].search([('vat_finished_goods', '=', True)], limit=1)
        if not tag:
            tag = self.env['product.tags'].create({
                'name': 'VAT FG Test',
                'vat_finished_goods': True,
            })
        tmpl = self.env['product.template'].create({
            'name': 'VAT Sync Product',
            'type': 'product',
            'list_price': 0.0,
            'product_tags_ids': [(6, 0, tag.ids)],
        })
        product = tmpl.product_variant_id
        product.write({'product_sync_ok': True})
        self.assertTrue(product.product_sync_ok)
        # Approved products require state in vals to unlock write.
        write_vals = {'list_price': 125.0}
        if tmpl.state == 'approve':
            write_vals['state'] = 'approve'
        tmpl.write(write_vals)
        self.assertFalse(product.product_sync_ok)

    def test_nightly_cron_enqueues_master_drains(self):
        config = self.env['vat.api.config'].search([('active', '=', True)], limit=1)
        if not config:
            config = self.env['vat.api.config'].create({
                'name': 'VAT API Test',
                'base_url': 'http://127.0.0.1:3010',
                'sync_phase2_enabled': True,
                'nightly_master_resync_enabled': True,
            })
        else:
            config.write({
                'sync_phase2_enabled': True,
                'nightly_master_resync_enabled': True,
            })
        with patch.object(
            type(self.env['vat.sync.drain.run']),
            'enqueue_drain',
            return_value=self.env['vat.sync.drain.run'],
        ) as enqueue:
            self.env['vat.api.config'].cron_enqueue_unsynced_masters()
        targets = [call.args[0] for call in enqueue.call_args_list]
        self.assertEqual(
            targets,
            ['unit', 'branch', 'product', 'raw_material', 'customer', 'supplier', 'sale'],
        )
