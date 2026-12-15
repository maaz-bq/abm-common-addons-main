# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import _, api, models
from odoo.exceptions import UserError


class StockMoveLine(models.Model):
    _inherit = 'stock.move.line'

    def _is_manual_serial_scan_line(self):
        self.ensure_one()
        picking = self.picking_id
        return bool(
            picking
            and picking._is_manual_serial_scan_picking()
            and self.product_id.tracking != 'none'
        )

    def _check_manual_barcode_product_on_transfer(self, vals_list):
        """Reject barcode lines for products that are not on the picking."""
        for vals in vals_list:
            product_id = vals.get('product_id')
            picking = self.env['stock.picking']
            if vals.get('picking_id'):
                picking = self.env['stock.picking'].browse(vals['picking_id'])
            elif vals.get('move_id'):
                move = self.env['stock.move'].browse(vals['move_id'])
                picking = move.picking_id
                if not product_id:
                    product_id = move.product_id.id
            if not picking or not product_id:
                continue
            if not picking._is_manual_serial_scan_picking():
                continue
            product = self.env['product.product'].browse(product_id)
            allowed_products = picking.move_lines.filtered(
                lambda m: m.state not in ('done', 'cancel')
            ).mapped('product_id')
            if product not in allowed_products:
                raise UserError(_(
                    'The scanned serial belongs to "%s", which is not on '
                    'this transfer. Only scan serials for products listed on '
                    'the transfer.'
                ) % product.display_name)

    def _is_manual_receipt_scan_line(self):
        self.ensure_one()
        picking = self.picking_id
        return bool(
            picking
            and picking._is_manual_serial_scan_picking()
            and picking.picking_type_id.code == 'incoming'
        )

    def _is_manual_pick_from_stock_scan_line(self):
        """Internal/delivery manual scan: serials must come from source stock."""
        self.ensure_one()
        picking = self.picking_id
        return bool(
            picking
            and picking._is_manual_serial_scan_picking()
            and picking.picking_type_id.code in ('internal', 'outgoing')
            and self.product_id.tracking != 'none'
        )

    def _manual_serial_available_at_location(self, lot, product, location):
        """True when the lot has on-hand qty under location (incl. children)."""
        if not lot or not product or not location:
            return True
        return bool(self.env['stock.quant'].search_count([
            ('lot_id', '=', lot.id),
            ('product_id', '=', product.id),
            ('location_id', 'child_of', location.id),
            ('quantity', '>', 0),
        ]))

    def _raise_manual_serial_not_at_source(self, lot_name):
        raise UserError(_(
            'Serial "%s" is not available in this location.'
        ) % (lot_name or ''))

    def _get_manual_scan_lot_from_vals(self, vals, product=None):
        if vals.get('lot_id'):
            return self.env['stock.production.lot'].browse(vals['lot_id'])
        lot_name = vals.get('lot_name')
        if not lot_name or not product:
            return self.env['stock.production.lot']
        return self.env['stock.production.lot'].search([
            ('name', '=', lot_name),
            ('product_id', '=', product.id),
            '|', ('company_id', '=', False),
            ('company_id', '=', self.env.company.id),
        ], limit=1)

    def _check_manual_serial_at_source_location(self, vals, lines=None):
        """Reject scanning a serial that is not on-hand at the line source location."""
        if not {'lot_id', 'lot_name'}.intersection(vals):
            return
        if not vals.get('lot_id') and not vals.get('lot_name'):
            return
        recordset = lines if lines is not None else self
        for line in recordset:
            if not line._is_manual_pick_from_stock_scan_line():
                continue
            lot = self._get_manual_scan_lot_from_vals(vals, line.product_id)
            if not lot:
                continue
            if line.lot_id and line.lot_id.id == lot.id:
                continue
            location = line.location_id or line.picking_id.location_id
            if self._manual_serial_available_at_location(
                    lot, line.product_id, location):
                continue
            self._raise_manual_serial_not_at_source(lot.name)

    def _check_manual_serial_at_source_location_vals_list(self, vals_list):
        for vals in vals_list:
            if not {'lot_id', 'lot_name'}.intersection(vals):
                continue
            if not vals.get('lot_id') and not vals.get('lot_name'):
                continue
            picking, move, product = self._get_vals_picking_and_product(vals)
            if not picking or not product or product.tracking == 'none':
                continue
            if not picking._is_manual_serial_scan_picking():
                continue
            if picking.picking_type_id.code not in ('internal', 'outgoing'):
                continue
            lot = self._get_manual_scan_lot_from_vals(vals, product)
            if not lot:
                continue
            location = self.env['stock.location']
            if vals.get('location_id'):
                location = location.browse(vals['location_id'])
            elif move:
                location = move.location_id
            else:
                location = picking.location_id
            if self._manual_serial_available_at_location(lot, product, location):
                continue
            self._raise_manual_serial_not_at_source(lot.name)

    def _unlink_orphan_manual_receipt_lot(self, lot):
        """Remove a lot created on scan if it was cleared before validation."""
        if not lot:
            return
        if self.env['stock.quant'].search_count([('lot_id', '=', lot.id)]):
            return
        if self.env['stock.move.line'].search_count([
            ('lot_id', '=', lot.id),
            ('id', 'not in', self.ids),
        ]):
            return
        lot.unlink()

    def _create_manual_receipt_lot(self, product, lot_name, company):
        return self.env['stock.production.lot'].create({
            'name': lot_name,
            'product_id': product.id,
            'company_id': company.id,
        })

    def _assign_manual_receipt_lot_id_from_name(self, vals):
        """Create lot on scan so the picking form shows lot_id like internal transfers."""
        lot_name = vals.get('lot_name')
        if not lot_name or vals.get('lot_id'):
            return vals
        line = self[:1]
        if not line._is_manual_receipt_scan_line():
            return vals
        lot = self._create_manual_receipt_lot(
            line.product_id, lot_name, line.picking_id.company_id,
        )
        return dict(vals, lot_id=lot.id)

    def _assign_manual_receipt_lot_id_from_name_vals(self, vals):
        lot_name = vals.get('lot_name')
        if not lot_name or vals.get('lot_id'):
            return vals
        picking = self.env['stock.picking']
        product = self.env['product.product']
        if vals.get('picking_id'):
            picking = picking.browse(vals['picking_id'])
        elif vals.get('move_id'):
            move = self.env['stock.move'].browse(vals['move_id'])
            picking = move.picking_id
            if not vals.get('product_id'):
                product = move.product_id
        if vals.get('product_id'):
            product = product.browse(vals['product_id'])
        if not picking or not product or not picking._is_manual_serial_scan_picking():
            return vals
        if picking.picking_type_id.code != 'incoming':
            return vals
        lot = self._create_manual_receipt_lot(
            product, lot_name, picking.company_id,
        )
        return dict(vals, lot_id=lot.id)

    def _manual_receipt_allows_lot_id(self, line, vals, lot):
        """Allow lot_id when Odoo validates a serial scanned as lot_name on this line."""
        if not lot:
            return True
        if line.lot_id and line.lot_id.id == lot.id:
            return True
        pending_name = vals.get('lot_name')
        if pending_name is False:
            pending_name = None
        if pending_name is None:
            pending_name = line.lot_name
        return bool(pending_name and lot.name == pending_name)

    def _check_manual_receipt_existing_package(self, lot_name):
        """Reject package barcodes used as serial labels on manual receipts."""
        if not lot_name:
            return
        package = self.env['stock.quant.package'].search([
            ('name', '=', lot_name),
        ], limit=1)
        if package:
            raise UserError(_(
                'Package "%s" already exists. Scan individual serial labels to receive goods.'
            ) % package.name)

    def _check_manual_receipt_duplicate_serial(self, vals, lines=None):
        """On manual receipt, reject serials that already exist in the system."""
        if not {'lot_id', 'lot_name'}.intersection(vals):
            return
        recordset = lines if lines is not None else self
        for line in recordset:
            picking = line.picking_id
            if not picking or picking.picking_type_id.code != 'incoming':
                continue
            if not picking._is_manual_serial_scan_picking():
                continue
            product = line.product_id
            if vals.get('lot_id'):
                lot = self.env['stock.production.lot'].browse(vals['lot_id'])
                if not self._manual_receipt_allows_lot_id(line, vals, lot):
                    raise UserError(_(
                        'Serial number "%s" already exists in the system. '
                        'Scan a new serial label.'
                    ) % lot.name)
            lot_name = vals.get('lot_name')
            if lot_name and product:
                self._check_manual_receipt_existing_package(lot_name)
                domain = [
                    ('name', '=', lot_name),
                    ('product_id', '=', product.id),
                    '|', ('company_id', '=', False),
                    ('company_id', '=', picking.company_id.id),
                ]
                if self.env['stock.production.lot'].search(domain, limit=1):
                    raise UserError(_(
                        'Serial number "%s" already exists in the system. '
                        'Scan a new serial label.'
                    ) % lot_name)

    def _check_manual_receipt_duplicate_serial_vals_list(self, vals_list):
        for vals in vals_list:
            picking = self.env['stock.picking']
            product_id = vals.get('product_id')
            if vals.get('picking_id'):
                picking = self.env['stock.picking'].browse(vals['picking_id'])
            elif vals.get('move_id'):
                move = self.env['stock.move'].browse(vals['move_id'])
                picking = move.picking_id
                if not product_id:
                    product_id = move.product_id.id
            if not picking or not product_id:
                continue
            if picking.picking_type_id.code != 'incoming':
                continue
            if not picking._is_manual_serial_scan_picking():
                continue
            if vals.get('lot_id'):
                lot = self.env['stock.production.lot'].browse(vals['lot_id'])
                lot_name = vals.get('lot_name')
                if not (lot_name and lot.name == lot_name):
                    raise UserError(_(
                        'Serial number "%s" already exists in the system. '
                        'Scan a new serial label.'
                    ) % lot.name)
            lot_name = vals.get('lot_name')
            if lot_name:
                self._check_manual_receipt_existing_package(lot_name)
                domain = [
                    ('name', '=', lot_name),
                    ('product_id', '=', product_id),
                    '|', ('company_id', '=', False),
                    ('company_id', '=', picking.company_id.id),
                ]
                if self.env['stock.production.lot'].search(domain, limit=1):
                    raise UserError(_(
                        'Serial number "%s" already exists in the system. '
                        'Scan a new serial label.'
                    ) % lot_name)

    def _get_vals_picking_and_product(self, vals):
        picking = self.env['stock.picking']
        move = self.env['stock.move']
        product = self.env['product.product']
        if vals.get('picking_id'):
            picking = picking.browse(vals['picking_id'])
        if vals.get('move_id'):
            move = move.browse(vals['move_id'])
            if not picking and move.picking_id:
                picking = move.picking_id
        product_id = vals.get('product_id') or (move.product_id.id if move else False)
        if product_id:
            product = product.browse(product_id)
        return picking, move, product

    def _is_incoming_serial_bulk_qty_done_create(self, vals):
        """Block custom_purchase_order auto qty_done rows on incoming receipts.

        custom_purchase_order.button_confirm creates one move line per move with
        qty_done = full PO quantity and no lot, which duplicates assign rows.
        """
        qty_done = vals.get('qty_done') or 0
        if not qty_done:
            return False
        if vals.get('lot_id') or vals.get('lot_name'):
            return False
        picking, move, product = self._get_vals_picking_and_product(vals)
        if not picking or not product:
            return False
        if picking.picking_type_id.code != 'incoming':
            return False
        return True

    @api.model_create_multi
    def create(self, vals_list):
        self._check_manual_barcode_product_on_transfer(vals_list)
        self._check_manual_receipt_duplicate_serial_vals_list(vals_list)
        self._check_manual_serial_at_source_location_vals_list(vals_list)
        vals_list = [
            vals for vals in vals_list
            if not self._is_incoming_serial_bulk_qty_done_create(vals)
        ]
        if not vals_list:
            return self.env['stock.move.line']
        enriched = [
            self._assign_manual_receipt_lot_id_from_name_vals(vals)
            for vals in vals_list
        ]
        return super(StockMoveLine, self).create(enriched)

    def write(self, vals):
        if not self.env.context.get('manual_serial_scan_no_reserve'):
            self._check_manual_receipt_duplicate_serial(vals, self)
            self._check_manual_serial_at_source_location(vals, self)

        lots_to_unlink = self.env['stock.production.lot']
        clearing_lot = (
            'lot_name' in vals and not vals.get('lot_name')
            and vals.get('lot_id') in (False, None)
        )
        if clearing_lot:
            for line in self.filtered(lambda ml: ml._is_manual_receipt_scan_line() and ml.lot_id):
                lots_to_unlink |= line.lot_id

        manual_lines = self.filtered(lambda ml: ml._is_manual_serial_scan_line())
        write_vals = dict(vals)
        if manual_lines and vals.get('lot_name') and not vals.get('lot_id'):
            write_vals = manual_lines._assign_manual_receipt_lot_id_from_name(vals)

        if self.env.context.get('manual_serial_scan_no_reserve'):
            res = super(StockMoveLine, self).write(write_vals)
        elif not manual_lines:
            res = super(StockMoveLine, self).write(vals)
        else:
            other_lines = self - manual_lines
            scan_fields = {'lot_id', 'lot_name', 'qty_done', 'product_uom_qty'}
            manual_vals = dict(write_vals)
            if scan_fields.intersection(manual_vals):
                manual_vals['product_uom_qty'] = 0

            res = super(StockMoveLine, manual_lines.with_context(
                bypass_reservation_update=True,
                manual_serial_scan_no_reserve=True,
            )).write(manual_vals)
            if other_lines:
                res = super(StockMoveLine, other_lines).write(vals) and res

        if lots_to_unlink:
            for line in self:
                for lot in lots_to_unlink:
                    line._unlink_orphan_manual_receipt_lot(lot)

        package_id = vals.get('result_package_id') or vals.get('package_id')
        if package_id:
            package = self.env['stock.quant.package'].browse(package_id)
            for picking in self.mapped('picking_id').filtered(
                    lambda p: p._uses_manual_package_scan()):
                picking._register_manual_package_scan(package)

        return res

    def _include_on_hand_reserved_lots_for_selection(self):
        """Allow selecting on-hand serials when picking from stock (not on receipt)."""
        self.ensure_one()
        picking_type = self.picking_id.picking_type_id
        return (
            picking_type._is_manual_serial_scan_operation_type()
            and picking_type.code in ('internal', 'outgoing')
        )
