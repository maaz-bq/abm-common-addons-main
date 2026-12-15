# -*- coding: utf-8 -*-
import uuid

from odoo.tests.common import SavepointCase


class ManualSerialBarcodeCommon(SavepointCase):

    @classmethod
    def setUpClass(cls):
        super(ManualSerialBarcodeCommon, cls).setUpClass()
        cls.Product = cls.env['product.product']
        cls.Lot = cls.env['stock.production.lot']
        cls.Quant = cls.env['stock.quant']
        cls.Picking = cls.env['stock.picking']
        cls.Move = cls.env['stock.move']
        cls.MoveLine = cls.env['stock.move.line']

        cls.wh = cls.env['stock.warehouse'].search([
            ('company_id', '=', cls.env.company.id),
        ], limit=1)
        cls.stock_loc = cls.wh.lot_stock_id
        cls.supplier_loc = cls.env.ref('stock.stock_location_suppliers')
        cls.customer_loc = cls.env.ref('stock.stock_location_customers')

        cls._enable_manual_serial_types()

    @classmethod
    def _enable_manual_serial_types(cls):
        if 'serial_assignment_mode' not in cls.env['stock.picking.type']._fields:
            return
        manual = {'serial_assignment_mode': 'manual', 'show_entire_packs': False}
        cls.wh.in_type_id.write(manual)
        cls.wh.int_type_id.write(manual)
        cls.wh.out_type_id.write(manual)

    @classmethod
    def _unique_name(cls, prefix):
        return '%s-%s' % (prefix, uuid.uuid4().hex[:10])

    @classmethod
    def _default_product_categ(cls):
        categ = cls.env['product.category'].search([], limit=1)
        if not categ:
            categ = cls.env.ref('product.product_category_all', raise_if_not_found=False)
        return categ

    @classmethod
    def _create_untracked_product(cls, code_prefix='TEST-UNT'):
        code = cls._unique_name(code_prefix)
        tmpl = cls.env['product.template'].create({
            'name': 'Test Untracked %s' % code,
            'type': 'product',
            'tracking': 'none',
            'default_code': code,
            'categ_id': cls._default_product_categ().id,
        })
        return tmpl.product_variant_id

    @classmethod
    def _create_serial_product(cls, code_prefix='TEST-SRL'):
        code = cls._unique_name(code_prefix)
        tmpl = cls.env['product.template'].create({
            'name': 'Test Serial %s' % code,
            'type': 'product',
            'tracking': 'serial',
            'default_code': code,
            'categ_id': cls._default_product_categ().id,
        })
        return tmpl.product_variant_id

    def _create_lot(self, product, name=None):
        name = name or self._unique_name('TEST-SN')
        return self.Lot.create({
            'name': name,
            'product_id': product.id,
            'company_id': self.env.company.id,
        })

    def _add_serial_stock(self, product, location, lot_name=None, package=None):
        lot = self._create_lot(product, lot_name)
        self.Quant._update_available_quantity(
            product, location, 1.0, lot_id=lot, package_id=package,
        )
        return lot

    def _create_incoming_picking(self, product, qty=1, origin=None):
        ptype = self.wh.in_type_id
        picking = self.Picking.create({
            'picking_type_id': ptype.id,
            'location_id': self.supplier_loc.id,
            'location_dest_id': self.stock_loc.id,
            'origin': origin or self._unique_name('TEST-IN'),
        })
        self.Move.create({
            'name': product.display_name,
            'product_id': product.id,
            'product_uom_qty': qty,
            'product_uom': product.uom_id.id,
            'picking_id': picking.id,
            'picking_type_id': ptype.id,
            'location_id': self.supplier_loc.id,
            'location_dest_id': self.stock_loc.id,
        })
        picking.action_confirm()
        picking.action_assign()
        picking._reconcile_manual_scan_placeholder_lines()
        return picking

    def _first_serial_line(self, picking):
        lines = picking._get_manual_barcode_move_lines()
        lines = lines.filtered(lambda ml: ml.product_id.tracking == 'serial')
        self.assertTrue(lines, 'Expected at least one serial scan line')
        return lines[0]

    @classmethod
    def _internal_dest_location(cls):
        return cls.env['stock.location'].create({
            'name': cls._unique_name('TEST-SHELF'),
            'location_id': cls.stock_loc.id,
            'usage': 'internal',
        })

    def _create_internal_picking(self, move_specs, dest_loc=None):
        """Create a manual-mode internal transfer. move_specs: [(product, qty), ...]."""
        dest_loc = dest_loc or self._internal_dest_location()
        ptype = self.wh.int_type_id
        picking = self.Picking.create({
            'picking_type_id': ptype.id,
            'location_id': self.stock_loc.id,
            'location_dest_id': dest_loc.id,
            'origin': self._unique_name('TEST-INT'),
        })
        for product, qty in move_specs:
            self.Move.create({
                'name': product.display_name,
                'product_id': product.id,
                'product_uom_qty': qty,
                'product_uom': product.uom_id.id,
                'picking_id': picking.id,
                'picking_type_id': ptype.id,
                'location_id': self.stock_loc.id,
                'location_dest_id': dest_loc.id,
            })
        picking.action_confirm()
        return picking

    def _assert_reservation_in_sync(self, product, location):
        """Move line reservations must match stock.quant reserved_quantity."""
        quants = self.Quant._gather(product, location)
        quant_reserved = sum(quants.mapped('reserved_quantity'))
        move_lines = self.MoveLine.search([
            ('product_id', '=', product.id),
            ('location_id', '=', location.id),
            ('product_qty', '!=', 0),
            ('state', 'not in', ('done', 'cancel')),
        ])
        ml_reserved = sum(move_lines.mapped('product_qty'))
        self.assertAlmostEqual(
            quant_reserved, ml_reserved, places=2,
            msg='Quant reserved (%s) != move line reserved (%s) for %s'
            % (quant_reserved, ml_reserved, product.display_name),
        )
