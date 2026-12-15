# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models

# Operation types that can use manual serial/lot scanning in the Barcode app.
MANUAL_SERIAL_SCAN_OPERATION_CODES = ('internal', 'outgoing', 'incoming')


class StockPickingType(models.Model):
    _inherit = 'stock.picking.type'

    serial_assignment_mode = fields.Selection(
        selection=[
            ('auto', 'Automatic (reserve existing serials)'),
            ('manual', 'Manual (scan with barcode)'),
        ],
        string='Serial/Lot Assignment',
        default='auto',
        help="When set to Manual on a supported operation type, operators scan each "
             "serial in the Barcode app instead of auto-reserving lots on Check "
             "Availability.\n\n"
             "- Internal / Delivery: scan existing serial barcodes from the source "
             "location (grid, save on each scan, clear wrong scans).\n"
             "- Receipt: scan new serial labels; lots are created on scan.\n"
             "- Automatic: standard Odoo reservation and barcode behaviour.")

    def _supports_manual_serial_scan(self):
        self.ensure_one()
        return self.code in MANUAL_SERIAL_SCAN_OPERATION_CODES

    def _is_manual_serial_scan_operation_type(self):
        self.ensure_one()
        return (
            self.serial_assignment_mode == 'manual'
            and self._supports_manual_serial_scan()
        )

    @api.model
    def _manual_serial_scan_operation_settings(self, code):
        """Barcode operation-type settings when manual scan mode is enabled."""
        if code == 'incoming':
            # Receipt: operators scan new serial labels printed for received goods.
            return {
                'show_reserved': False,
                'use_existing_lots': True,
                'use_create_lots': True,
            }
        if code in ('internal', 'outgoing'):
            # Internal transfer & delivery: pick existing serials from source stock.
            return {
                'show_reserved': False,
                'use_existing_lots': True,
                'use_create_lots': False,
            }
        return {}

    @api.model
    def _auto_serial_scan_operation_settings(self, code):
        """Restore standard settings when switching back to automatic."""
        settings = {
            'show_reserved': True,
            'use_existing_lots': True,
            'use_create_lots': False,
        }
        if code == 'incoming':
            # Odoo shows "Assign Serial Numbers" only when create is on and
            # existing is off (see stock.move._compute_display_assign_serial).
            settings['use_create_lots'] = True
            settings['use_existing_lots'] = False
        return settings

    def _get_serial_assignment_lot_settings(self):
        """Return lot/reservation field values for the current assignment mode."""
        self.ensure_one()
        if not self._supports_manual_serial_scan():
            return {}
        if self.serial_assignment_mode == 'manual':
            return self._manual_serial_scan_operation_settings(self.code)
        if self.serial_assignment_mode == 'auto':
            return self._auto_serial_scan_operation_settings(self.code)
        return {}

    def _apply_serial_assignment_lot_settings(self):
        """Write lot/reservation options matching manual vs automatic mode."""
        for picking_type in self:
            settings = picking_type._get_serial_assignment_lot_settings()
            if settings:
                super(StockPickingType, picking_type).write(settings)

    def write(self, vals):
        res = super(StockPickingType, self).write(vals)
        if 'serial_assignment_mode' in vals:
            self._apply_serial_assignment_lot_settings()
        return res

    @api.onchange('serial_assignment_mode')
    def _onchange_serial_assignment_mode(self):
        """Align lot/reservation options with manual vs automatic business rules."""
        for picking_type in self:
            settings = picking_type._get_serial_assignment_lot_settings()
            for field, value in settings.items():
                setattr(picking_type, field, value)
