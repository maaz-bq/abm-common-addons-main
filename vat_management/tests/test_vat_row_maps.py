# -*- coding: utf-8 -*-
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'vat_management')
class TestVatRowMaps(TransactionCase):

    _uom_numeric_seq = 940_000_000

    def _next_numeric_uom_identifier(self):
        TestVatRowMaps._uom_numeric_seq += 1
        return str(TestVatRowMaps._uom_numeric_seq)

    def test_product_row_unitid_uses_uom_unique_identifier(self):
        uom = self.env['uom.uom'].with_context(vat_api_skip_sync=True).create({
            'name': 'VAT Map UoM %s' % self.env.cr.dbname,
            'category_id': self.env.ref('uom.product_uom_categ_unit').id,
            'uom_type': 'bigger',
            'factor_inv': 1.0,
            'factor': 2.0,
            'rounding': 0.01,
            'unique_identifier': self._next_numeric_uom_identifier(),
        })
        product = self.env['product.product'].search([
            ('product_code', '!=', False),
            ('active', '=', True),
        ], limit=1)
        if not product:
            self.skipTest('No product with product_code.')
        self.env.cr.execute(
            'UPDATE product_template SET uom_id = %s WHERE id = %s',
            (uom.id, product.product_tmpl_id.id),
        )
        product.invalidate_cache(['uom_id'], product.ids)
        wizard = self.env['vat.data.send.wizard'].new({'target_model': 'product'})
        row = wizard._prepare_product_row(product)
        self.assertEqual(row['PRODUCT_CODE'], product.product_code)
        expected_company = product.company_id or self.env.company
        # MSSQL bigint/int → JSON whole number (02-mssql-schema.md §4.3 PRODUCTINFO)
        self.assertEqual(row['COMPANYINFOID'], int(expected_company.id))
        self.assertIsInstance(row['COMPANYINFOID'], int)
        self.assertNotIsInstance(row['COMPANYINFOID'], bool)
        self.assertEqual(row['UNITID'], int(uom.unique_identifier))
        self.assertNotEqual(row['UNITID'], uom.id)

    def test_branch_row_maps_stock_location(self):
        location = self.env['stock.location'].search([
            ('vat_sale_branch', '=', True),
            ('usage', '=', 'internal'),
            ('state', '=', 'done'),
            ('store_no', '!=', False),
        ], limit=1)
        if not location:
            self.skipTest('No done internal location with store_no.')
        wizard = self.env['vat.data.send.wizard'].new({'target_model': 'branch'})
        row = wizard._prepare_branch_row(location)
        self.assertEqual(row['BRANCH_CODE'], location.store_no)
        self.assertEqual(row['BRANCH_NAME'], location.name or '')
        self.assertEqual(row['COMPANYINFOID'], int(location.company_id.id))
        self.assertEqual(row['STTS_FLAG'], 0)

    def test_branch_info_id_from_store_no(self):
        wizard = self.env['vat.data.send.wizard'].new({'target_model': 'sale'})
        self.assertEqual(wizard._vat_branch_info_id_from_store_no('10042'), '10042')
        self.assertEqual(wizard._vat_branch_info_id_from_store_no('GDL001'), 'GDL001')
        self.assertEqual(wizard._vat_branch_info_id_from_store_no('GDL042'), 'GDL042')
        self.assertEqual(wizard._vat_branch_info_id_from_store_no('  GDL004  '), 'GDL004')

    def test_branch_location_uses_sale_shop_id_when_vat_sale_branch(self):
        location = self.env['stock.location'].search([
            ('store_no', '!=', False),
        ], limit=1)
        if not location:
            self.skipTest('No location with store_no.')
        location.sudo().write({'vat_sale_branch': True})
        wizard = self.env['vat.data.send.wizard'].new({'target_model': 'sale'})
        picking = self.env['stock.picking'].new({'name': 'VAT branch map test'})
        picking.sale_id = self.env['sale.order'].new({'shop_id': location.id})
        self.assertEqual(wizard._vat_branch_location_for_picking(picking), location)
        self.assertEqual(
            wizard._vat_branch_info_id(picking=picking),
            wizard._vat_branch_info_id_from_store_no(location.store_no),
        )

    def test_customer_code_uses_commercial_partner(self):
        company = self.env['res.partner'].create({
            'name': 'VAT Map Parent',
            'company_type': 'company',
            'mobile_customer_type': 'corporate',
        })
        company.write({'partner_code': 'VAT-PARENT'})
        child = self.env['res.partner'].create({
            'name': 'VAT Map Contact',
            'parent_id': company.id,
            'type': 'contact',
        })
        wizard = self.env['vat.data.send.wizard'].new({'target_model': 'sale'})
        self.assertEqual(wizard._vat_customer_code(child), 'VAT-PARENT')

    def test_supplier_code_falls_back_to_vendor_code(self):
        vendor = self.env['res.partner'].create({
            'name': 'VAT Map Vendor',
            'company_type': 'company',
            'mobile_customer_type': 'vendor',
        })
        vendor.write({'partner_code': False, 'vendor_code': 'VAT-VEND'})
        wizard = self.env['vat.data.send.wizard'].new({'target_model': 'purchase'})
        self.assertEqual(wizard._vat_supplier_code(vendor), 'VAT-VEND')

    def test_sale_row_maps_delivery_move_line(self):
        picking = self.env['stock.picking'].search([
            ('picking_type_code', '=', 'outgoing'),
            ('state', '=', 'done'),
            ('move_line_ids.qty_done', '>', 0),
        ], limit=1)
        if not picking:
            self.skipTest('No done outgoing delivery with move lines.')
        move_line = picking.move_line_ids.filtered(lambda line: line.qty_done > 0 and line.product_id)[:1]
        if not move_line:
            self.skipTest('No qty_done move line on delivery.')
        partner = picking.partner_id.commercial_partner_id
        if not partner.partner_code:
            self.skipTest('Delivery partner has no partner_code.')
        product = move_line.product_id
        if not product.product_code:
            self.skipTest('Product has no product_code.')
        wizard = self.env['vat.data.send.wizard'].new({'target_model': 'sale'})
        row = wizard._prepare_sale_row(move_line)
        self.assertEqual(row['ORDERNO'], picking.name)
        expected_type = 4
        if picking.sale_id and picking.sale_id.vat_sales_type_id:
            expected_type = int(picking.sale_id.vat_sales_type_id)
        self.assertEqual(row['SALES_TYPEID'], expected_type)
        self.assertEqual(row['SALESINFOID'], 0)
        self.assertEqual(row['CUSTOMER_CODE'], partner.partner_code)
        self.assertIn('DELIVERYDATE', row)
        self.assertEqual(row['INVOICE_DATE'], row['DELIVERYDATE'])
        self.assertEqual(
            row['DELIVERY_PLACE'],
            '%s%s' % (partner.street or '', partner.street2 or ''),
        )
        self.assertEqual(row['PRODUCT_CODE'], product.product_code)
        self.assertEqual(row['PRODUCT_QTY'], move_line.qty_done)
        self.assertEqual(row['UNIT_PRICE'], product.list_price)
        self.assertEqual(row['STTS_FLAG'], 0)
        self.assertNotIn('INVOICE_NO', row)

    def test_sale_rows_aggregate_serial_qty_on_delivery(self):
        picking = self.env['stock.picking'].search([
            ('name', '=', 'WH/OUT/177763'),
        ], limit=1)
        if not picking:
            self.skipTest('Delivery WH/OUT/177763 not in database.')
        lines = picking.move_line_ids.filtered(
            lambda line: line.qty_done > 0
            and line.product_id.product_code == '100825'
        )
        if len(lines) < 2:
            self.skipTest('Need multiple serial move lines for product 100825.')
        wizard = self.env['vat.data.send.wizard'].new({'target_model': 'sale'})
        rows = wizard._prepare_sale_rows_from_move_lines(lines)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['PRODUCT_QTY'], sum(lines.mapped('qty_done')))
        self.assertEqual(rows[0]['SALESINFOID'], 0)
        self.assertEqual(rows[0]['ORDERNO'], picking.name)
        self.assertEqual(rows[0]['PRODUCT_CODE'], '100825')

    def test_purchase_row_from_receipt_move_line(self):
        picking = self.env['stock.picking'].search([
            ('picking_type_code', '=', 'incoming'),
            ('state', '=', 'done'),
            ('purchase_id', '!=', False),
            ('move_line_ids.qty_done', '>', 0),
        ], limit=1)
        if not picking:
            self.skipTest('No done incoming purchase receipt with move lines.')
        move_line = picking.move_line_ids.filtered(
            lambda line: line.qty_done > 0 and line.product_id and line.move_id.purchase_line_id,
        )[:1]
        if not move_line:
            self.skipTest('No receipt move line linked to a PO line.')
        product = move_line.product_id
        if not any(product.product_tmpl_id.product_tags_ids.mapped('vat_finished_goods')):
            self.skipTest('Receipt line product is not FG-tagged.')
        dest = picking.location_dest_id
        if not (dest and (dest.store_no or '').strip()):
            self.skipTest('Receipt destination has no store_no.')
        order = picking.purchase_id
        order.write({
            'is_rebatable': '1',
            'amtexamvat': 101.5,
            'atv_value': 2.5,
            'vat_amt': 3.5,
            'sd_value': 4.5,
            'ait_value': 5.5,
            'cd_value': 6.5,
            'rd_value': 7.5,
            'cfduties': 8.5,
        })
        wizard = self.env['vat.data.send.wizard'].new({'target_model': 'purchase'})
        row = wizard._prepare_purchase_row(move_line)
        self.assertEqual(row['ISREBATABLE'], 1)
        self.assertNotIn('PURCHASENO', row)
        self.assertEqual(row['CHALLAN_BENO'], picking.name)
        self.assertEqual(row['PONO'], order.name)
        self.assertEqual(row['ITEM_CODE'], product.product_code)
        self.assertEqual(row['PAYMENT_TYPE'], 2)
        self.assertEqual(row['ITEM_TYPE'], 1)
        self.assertEqual(row['UNIT_PRICE'], move_line.move_id.purchase_line_id.price_unit)
        self.assertEqual(row['AMTEXAMVAT'], 101.5)
        self.assertEqual(row['ATV_VALUE'], 2.5)
        self.assertEqual(row['VAT_AMT'], 3.5)
        self.assertEqual(row['SD_VALUE'], 4.5)
        self.assertEqual(row['AIT_VALUE'], 5.5)
        self.assertEqual(row['CD_VALUE'], 6.5)
        self.assertEqual(row['RD_VALUE'], 7.5)
        self.assertEqual(row['CFDUTIES'], 8.5)
        self.assertEqual(row['STTS_FLAG'], 0)
        po_lc = getattr(order, 'po_lc_id', False)
        if po_lc:
            self.assertEqual(row.get('LCNO'), wizard._vat_purchase_lc_no(order))
            if getattr(order, 'lc_opening_date', False):
                self.assertEqual(row.get('LCDATE'), wizard._vat_purchase_lc_date(order))
