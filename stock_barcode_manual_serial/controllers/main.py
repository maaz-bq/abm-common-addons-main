# -*- coding: utf-8 -*-
from odoo import http
from odoo.http import request


class StockBarcodeManualSerialController(http.Controller):

    @http.route('/stock_barcode_manual_serial/clear_scan_line', type='json', auth='user')
    def clear_scan_line(self, picking_id, line_id, **kw):
        """Clear or remove a scanned serial line and return fresh barcode state."""
        picking = request.env['stock.picking'].browse(picking_id)
        picking.ensure_one()
        return picking.barcode_clear_scan_line(line_id)
