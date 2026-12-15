# -*- coding: utf-8 -*-
from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import FlagshipTestCommon

PICKING_FORM_FIELDS = [
    'name',
    'state',
    'partner_id',
    'location_id',
    'location_dest_id',
    'picking_type_id',
    'move_ids_without_package',
    'move_line_ids_without_package',
    'has_scrap_move',
]


@tagged('post_install', '-at_install', 'bq_flagship')
class TestFlagshipPickingUiAccess(FlagshipTestCommon):

    def test_flagship_picking_views_combine(self):
        for xml_id in (
            'bq_flagship.view_picking_form_flagship_incoming',
            'bq_flagship.view_picking_form_flagship_scrap_stock_only',
        ):
            arch = self.env.ref(xml_id).read_combined(['arch'])
            self.assertIn('</form>', arch['arch'])

    def test_shop_user_reads_transfer_with_move_on_hand_column(self):
        picking = self._create_transfer_picking_draft(
            self.shop_cumilla, self.product_storable, 3,
        )
        picking.action_confirm()
        data = picking.with_user(self.user_cumilla).read(PICKING_FORM_FIELDS)
        self.assertEqual(data[0]['state'], 'confirmed')
        moves = picking.move_ids_without_package.with_user(self.user_cumilla).read([
            'product_id', 'product_uom_qty', 'quantity_done', 'available_stock',
        ])
        self.assertTrue(moves)
        self.assertGreaterEqual(moves[0]['available_stock'], 0.0)

    def test_shop_user_qty_available_without_mrp_error(self):
        self._set_shop_stock(self.shop_cumilla, self.product_storable, 8)
        loc = self.shop_cumilla.location_id
        Product = self.env['product.product'].with_user(self.user_cumilla)
        qty = Product.browse(self.product_storable.id).with_context(
            location=loc.id,
        ).read(['qty_available'])
        self.assertGreaterEqual(qty[0]['qty_available'], 0.0)

    def test_shop_user_bom_search_is_empty(self):
        self.assertFalse(
            self.env['mrp.bom'].with_user(self.user_cumilla).search([]),
        )

    def test_shop_user_validates_via_immediate_transfer_wizard(self):
        """Mirrors UI: Validate → Apply on stock.immediate.transfer (no qty_done yet)."""
        if 'is_transfer_journal' in self.env['stock.location']._fields:
            locs = (
                self.shop_cumilla.location_id
                | self.shop_cumilla.source_location_id
            )
            locs.sudo().write({'is_transfer_journal': False})
        self._add_hq_stock(self.hq_source, self.product_storable, 20)
        picking = self._create_transfer_picking_draft(
            self.shop_cumilla, self.product_storable, 6,
        )
        picking.sudo().action_confirm()
        picking.sudo().write({'is_transfer_release': True})
        picking.with_user(self.user_cumilla).action_assign()
        rec = picking.with_user(self.user_cumilla)
        res = rec.button_validate()
        if isinstance(res, dict) and res.get('res_model') == 'stock.immediate.transfer':
            wiz = self.env[res['res_model']].browse(res['res_id'])
            wiz.with_user(self.user_cumilla).process()
        elif res is True:
            pass
        picking.invalidate_cache()
        self.assertEqual(picking.state, 'done')