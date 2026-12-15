 # -*- coding: utf-8 -*-
from odoo import http, _
from odoo.http import request


class BarcodeInputController(http.Controller):

    @http.route('/barcode_input/scan', type='json', auth='user')
    def scan(self, barcode, **kw):
        """Receive a barcode scanned from the barcode input page.
        Search single.line.mo2.std.head by code; if matches, return their name and id
        in a user-facing warning message.
        """
        if not barcode or not barcode.strip():
            return {'warning': _('Empty barcode.')}
        code = barcode.strip()
        StdHead = request.env['single.line.mo2.std.head']
        records = StdHead.search([('code', '=', code)])
        if not records:
            return {'message': _('No Conversion Standard found for code: %s') % code}
        records_data = [
            {'display_name': r.display_name or r.name or '', 'code': r.code or ''}
            for r in records
        ]
        params = {'records': records_data}
        if records:
            params['std_head_id'] = records[0].id
        return {
            'action': {
                'type': 'ir.actions.client',
                'tag': 'barcode_input.result_page',
                'params': params,
            }
        }

    @http.route('/barcode_input/scan_raw_material', type='json', auth='user')
    def scan_raw_material(self, barcode, std_head_id, **kw):
        """Resolve barcode to product; validate product is in std head's raw materials with track_in_assembly."""
        if not barcode or not barcode.strip():
            return {'warning': _('Empty barcode.')}
        barcode = barcode.strip()
        Product = request.env['product.product']
        product = Product.search([
            '|', ('barcode', '=', barcode), ('default_code', '=', barcode)
        ], limit=1)
        lot = False
        if not product and 'stock.production.lot' in request.env:
            lot = request.env['stock.production.lot'].search([('name', '=', barcode)], limit=1)
            if lot:
                product = lot.product_id
        if not product:
            return {'warning': _('No product or lot found for barcode: %s') % barcode}
        # If we resolved a lot, ensure it has not already been used in an assembly.
        if lot and getattr(lot, 'used_in_assembly', False):
            return {'warning': _('This barcode is already used in a assembly')}
        # if lot and not getattr(lot, 'linked_with_stock', False):
        #     return {'warning': _('This serial is not linked with stock')}
        head = request.env['single.line.mo2.std.head'].browse(std_head_id)
        if not head.exists():
            return {'warning': _('Conversion Standard not found.')}

        # If this product is marked as an assembly, we handle it specially on the
        # result page (do not treat it as a raw material line).
        is_assembly = bool(getattr(product, 'is_assembly', False))
        if is_assembly:
            return {
                'barcode': barcode,
                'product_name': product.display_name or product.name or '',
                'product_id': product.id,
                'is_assembly': True,
            }
        if lot and not getattr(lot, 'linked_with_stock', False):
            return {'warning': _('This serial is not linked with stock')}
        allowed_rm_lines = head.rm_line_ids.filtered(lambda l: getattr(l, 'track_in_assembly', False))
        allowed_product_ids = allowed_rm_lines.mapped('product_id').ids
        if product.id not in allowed_product_ids:
            return {
                'warning': _('Product "%s" is not a tracked raw material for this Conversion Standard.')
                % (product.display_name or product.name or '')
            }
        return {
            'barcode': barcode,
            'product_name': product.display_name or product.name or '',
            'product_id': product.id,
            'lot_id': lot.id if lot else False,
            'is_assembly': False,
        }

    def _check_completion_internal(self, head, lines):
        """Return True if scanned lines satisfy head's track_in_assembly quantities."""
        lines = lines or []
        if not head or not head.exists():
            return False

        expected = {}
        for rm in head.rm_line_ids:
            if getattr(rm, 'track_in_assembly', False):
                expected[rm.product_id.id] = int(rm.qty)
        if not expected:
            return False

        entered = {}
        for line in lines:
            product_id = line.get('product_id')
            if not product_id:
                continue
            entered[product_id] = entered.get(product_id, 0) + 1

        for product_id, qty in expected.items():
            if entered.get(product_id, 0) != qty:
                return False
        return True

    def _create_assembly_from_lines(self, head, lines, state='assembled', code=None):
        """Create a single.line.mo2.assembly from scanned lines (one raw line per scan)."""
        raw_vals = []
        for line in (lines or []):
            product_id = line.get('product_id')
            if not product_id:
                continue
            vals = {
                'product_id': product_id,
            }
            lot_id = line.get('lot_id')
            if lot_id:
                vals['lot_id'] = lot_id
            raw_vals.append((0, 0, vals))
        vals = {
            'std_head_id': head.id,
            'state': state,
            'raw_serial_line_ids': raw_vals,
        }
        if code:
            vals['code'] = code
        assembly = request.env['single.line.mo2.assembly'].create(vals)
        if code and assembly:
            Lot = request.env['stock.production.lot']
            lot_domain = [('name', '=', code)]
            if getattr(assembly, 'company_id', False):
                lot_domain.append(('company_id', '=', assembly.company_id.id))
            lots = Lot.search(lot_domain)
            if lots:
                assembly._set_used_in_assembly(set(lots.ids), True)

    @http.route('/barcode_input/check_completion', type='json', auth='user')
    def check_completion(self, std_head_id, lines=None, **kw):
        """Check if scanned raw materials fulfill track_in_assembly requirements for the std head."""
        head = request.env['single.line.mo2.std.head'].browse(std_head_id)
        completed = self._check_completion_internal(head, lines or [])
        return {'completed': completed}

    @http.route('/barcode_input/create_next', type='json', auth='user')
    def create_next(self, std_head_id, lines=None, **kw):
        """Validate and create an assembled single.line.mo2.assembly, then stay on result page."""
        head = request.env['single.line.mo2.std.head'].browse(std_head_id)
        if not head.exists():
            return {'warning': _('Conversion Standard not found.')}
        lines = lines or []
        if not self._check_completion_internal(head, lines):
            return {'warning': _('Conversion standard is not satisfied.')}
        assembly_code = kw.get('assembly_code')
        if assembly_code:
            existing = request.env['single.line.mo2.assembly'].search(
                [('code', '=', assembly_code)], limit=1
            )
            if existing:
                return {'warning': _('An assembly with this code already exists.')}
        self._create_assembly_from_lines(head, lines, state='assembled', code=assembly_code)
        return {'ok': True}

    @http.route('/barcode_input/end_session', type='json', auth='user')
    def end_session(self, std_head_id, lines=None, **kw):
        """Validate and create an assembled record, then go back to scan page."""
        head = request.env['single.line.mo2.std.head'].browse(std_head_id)
        if not head.exists():
            return {'warning': _('Conversion Standard not found.')}
        lines = lines or []
        if not self._check_completion_internal(head, lines):
            return {'warning': _('Conversion standard is not satisfied.')}
        self._create_assembly_from_lines(head, lines, state='assembled')
        action = request.env.ref('barcode_input.action_barcode_input_scan_page').read()[0]
        return {'action': action}

    @http.route('/barcode_input/qc_check_scan_assembly', type='json', auth='user')
    def qc_check_scan_assembly(self, barcode, **kw):
        """Find assembly by code; return step 'scan_fg' with assembly info if in assembled state."""
        if not barcode or not barcode.strip():
            return {'warning': _('Empty barcode.')}
        code = barcode.strip()
        Assembly = request.env['single.line.mo2.assembly']
        assembly = Assembly.search([('code', '=', code)], limit=1)
        if not assembly:
            return {'warning': _('No assemblies found with scanned %s serial number') % code}
        if assembly.state != 'assembled':
            name = assembly.display_name or assembly.code or ''
            return {'warning': _('The %s assembly is not in assembled state') % name}
        return {
            'step': 'scan_fg',
            'assembly_id': assembly.id,
            'product_name': assembly.product_id.display_name or assembly.product_id.name or '',
            'assembly_display_name': assembly.display_name or '',
        }

    @http.route('/barcode_input/qc_check_scan_fg', type='json', auth='user')
    def qc_check_scan_fg(self, assembly_id, barcode, **kw):
        """Resolve barcode to lot for assembly's product; set finished_lot_id and state qc_checked."""
        if not barcode or not barcode.strip():
            return {'warning': _('Empty barcode.')}
        barcode = barcode.strip()
        assembly = request.env['single.line.mo2.assembly'].browse(assembly_id)
        if not assembly.exists():
            return {'warning': _('Assembly not found.')}
        if assembly.state != 'assembled':
            return {'warning': _('The assembly is not in assembled state.')}
        Lot = request.env['stock.production.lot']
        domain = [('name', '=', barcode), ('product_id', '=', assembly.product_id.id)]
        if assembly.company_id:
            domain.append(('company_id', '=', assembly.company_id.id))
        lot = Lot.search(domain, limit=1)
        if not lot:
            return {'warning': _('No lot/serial found for this product with scanned serial number.')}
        # Prevent reusing a serial that is already linked to an assembly anywhere.
        if getattr(lot, 'used_in_assembly', False):
            return {'warning': _('This barcode is already used in a assembly')}
        assembly.write({
            'finished_lot_id': lot.id,
            'state': 'qc_checked',
        })
        return {'ok': True, 'message': _('QC Check completed successfully.')}
