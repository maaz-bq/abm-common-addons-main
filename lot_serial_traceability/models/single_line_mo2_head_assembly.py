# -*- coding: utf-8 -*-
# Extends Material Conversion (single.line.mo2.head) with assembly selection and FG serial assignment.

import logging

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError
from odoo.tools.float_utils import float_compare

_logger = logging.getLogger(__name__)


class SingleLineMo2HeadAssembly(models.Model):
    # Required when _inherit is a list: Odoo otherwise uses the Python class name as _name.
    _name = 'single.line.mo2.head'
    _inherit = ['single.line.mo2.head', 'barcodes.barcode_events_mixin']

    fg_serial_line_ids = fields.One2many(
        'single.line.mo.fg.serial.line',
        'head_id',
        string='Assigned FG Serials',
        copy=False,
    )
    manual_scan_fg_barcode = fields.Char(
        string='FG Serial Barcode',
        help='Scan or type a pre-generated finished-good label, then press Enter.',
    )
    require_fg_serial_scan = fields.Boolean(
        compute='_compute_require_fg_serial_scan',
        string='Requires FG Serial Assignment',
    )
    fg_serial_assigned_count = fields.Integer(
        compute='_compute_fg_serial_counts',
        string='FG Serials Assigned',
    )
    fg_serial_required_count = fields.Integer(
        compute='_compute_fg_serial_counts',
        string='FG Serials Required',
    )

    fg_serial_move_line_ids = fields.Many2many(
        'stock.move.line',
        compute='_compute_slmo_serial_move_lines',
        string='Finished Goods Serials',
        help='Stock move lines (with Lot/Serial) created for finished goods by this conversion.',
    )
    rm_serial_move_line_ids = fields.Many2many(
        'stock.move.line',
        compute='_compute_slmo_serial_move_lines',
        string='Raw Material Serials',
        help='Stock move lines (with Lot/Serial) created for raw materials by this conversion.',
    )

    allowed_assembly_std_head_ids = fields.Many2many(
        'single.line.mo2.std.head',
        compute='_compute_allowed_assembly_std_head_ids',
        store=True,
        string='Allowed Conversion Standards',
    )
    assembly_ids = fields.Many2many(
        'single.line.mo2.assembly', 'single_line_mo2_head_assembly_rel',
        'head_id', 'assembly_id', string='Assemblies to Produce',
        domain="[('std_head_id', 'in', allowed_assembly_std_head_ids), ('state', '=', 'qc_checked')]",
        help='Select QC-checked assemblies to produce; count must match finished product qty.')

    @api.depends('fg_line_ids', 'fg_line_ids.std_head_id')
    def _compute_allowed_assembly_std_head_ids(self):
        for rec in self:
            rec.allowed_assembly_std_head_ids = rec.fg_line_ids.mapped('std_head_id')

    @api.depends('fg_line_ids', 'fg_line_ids.std_head_id', 'fg_line_ids.product_id', 'fg_line_ids.qty')
    def _compute_require_fg_serial_scan(self):
        for rec in self:
            rec.require_fg_serial_scan = bool(rec._get_non_assembled_tracked_fg_lines())

    @api.depends(
        'fg_serial_line_ids',
        'fg_serial_line_ids.qty',
        'fg_line_ids',
        'fg_line_ids.qty',
        'fg_line_ids.std_head_id',
        'fg_line_ids.product_id',
    )
    def _compute_fg_serial_counts(self):
        for rec in self:
            required = 0
            assigned = 0
            for fg_line in rec._get_non_assembled_tracked_fg_lines():
                if fg_line.product_id.tracking == 'serial':
                    required += int(fg_line.qty or 0)
                    assigned += len(rec.fg_serial_line_ids.filtered(lambda sl: sl.fg_line_id == fg_line))
                else:
                    required += int(fg_line.qty or 0)
                    assigned += int(sum(
                        rec.fg_serial_line_ids.filtered(lambda sl: sl.fg_line_id == fg_line).mapped('qty')
                    ))
            rec.fg_serial_required_count = required
            rec.fg_serial_assigned_count = assigned

    def _get_non_assembled_tracked_fg_lines(self):
        self.ensure_one()
        return self.fg_line_ids.filtered(
            lambda line: line.std_head_id
            and not line.std_head_id.is_assembled_conversion
            and line.product_id.tracking in ('lot', 'serial')
        )

    def _normalize_mc_barcode(self, barcode):
        return (barcode or '').strip()

    def _find_pregenerated_lot_by_barcode(self, barcode):
        self.ensure_one()
        barcode = self._normalize_mc_barcode(barcode)
        if not barcode:
            return self.env['stock.production.lot']
        return self.env['stock.production.lot'].sudo().search([('name', '=', barcode)], limit=1)

    def _validate_pregenerated_lot_for_mc(self, lot):
        """Only pre-generated labels (not yet in stock) may be assigned."""
        self.ensure_one()
        self._check_pregenerated_lot_eligible(lot)
        fg_line = self.fg_line_ids.filtered(
            lambda line: line.product_id == lot.product_id
            and line.std_head_id
            and not line.std_head_id.is_assembled_conversion
        )
        if not fg_line:
            raise UserError(_(
                'Serial "%s" (product "%s") does not match any non-assembled finished '
                'product on this Material Conversion.'
            ) % (lot.name, lot.product_id.display_name))
        if len(fg_line) > 1:
            raise UserError(_(
                'Serial "%s" matches multiple finished product lines on this conversion. '
                'Remove duplicate FG lines for the same product.'
            ) % lot.name)
        fg_line = fg_line[0]
        if self.fg_serial_line_ids.filtered(lambda sl: sl.lot_id == lot):
            raise UserError(_(
                'Serial "%s" is already assigned on this Material Conversion.'
            ) % lot.name)
        existing = self.fg_serial_line_ids.filtered(lambda sl: sl.fg_line_id == fg_line)
        tracking = fg_line.product_id.tracking
        if tracking == 'serial':
            if len(existing) >= int(fg_line.qty or 0):
                raise UserError(_(
                    'All serials for "%s" are already assigned (%s required).'
                ) % (fg_line.product_id.display_name, int(fg_line.qty or 0)))
            assign_qty = 1.0
        else:
            assigned_qty = sum(existing.mapped('qty'))
            remaining = (fg_line.qty or 0) - assigned_qty
            if remaining <= 0:
                raise UserError(_(
                    'All lot quantity for "%s" is already assigned (%s required).'
                ) % (fg_line.product_id.display_name, fg_line.qty))
            assign_qty = remaining
        return fg_line, assign_qty

    def _check_pregenerated_lot_eligible(self, lot):
        self.ensure_one()
        if not lot:
            raise UserError(_('No serial/lot found for this barcode.'))
        if lot.linked_with_stock:
            raise UserError(_(
                'Serial "%s" is already linked with stock. Scan only pre-generated labels.'
            ) % lot.name)
        if lot.used_in_assembly:
            raise UserError(_(
                'Serial "%s" is already used in an assembly and cannot be assigned.'
            ) % lot.name)
        if lot.pending_mc_head_id and lot.pending_mc_head_id != self:
            raise UserError(_(
                'Serial "%s" is already assigned to Material Conversion %s.'
            ) % (lot.name, lot.pending_mc_head_id.code))
        internal_quants = lot.quant_ids.filtered(
            lambda q: q.location_id.usage in ('internal', 'transit') and q.quantity > 0
        )
        if internal_quants:
            raise UserError(_(
                'Serial "%s" is already in stock. Scan only pre-generated labels.'
            ) % lot.name)

    def _add_fg_serial_lot(self, lot):
        self.ensure_one()
        if self.state != 'confirm':
            raise UserError(_(
                'Finished-good serials can only be assigned after Confirm and before Done.'
            ))
        fg_line, assign_qty = self._validate_pregenerated_lot_for_mc(lot)
        self.env['single.line.mo.fg.serial.line'].create({
            'head_id': self.id,
            'fg_line_id': fg_line.id,
            'lot_id': lot.id,
            'qty': assign_qty,
        })
        return lot.name

    def _mc_fg_serial_notification(self, title, message, notif_type='warning'):
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': title,
                'message': message,
                'type': notif_type,
                'sticky': False,
            },
        }

    def _mc_fg_serial_user_error_notification(self, error):
        message = error.args[0] if error.args else str(error)
        return self._mc_fg_serial_notification(_('Cannot add serial'), message, 'warning')

    def action_add_fg_serial_barcode(self, barcode):
        """RPC entry point for barcode scans on the Material Conversion form."""
        self.ensure_one()
        barcode = self._normalize_mc_barcode(barcode)
        if not barcode:
            return self._mc_fg_serial_notification(
                _('Scan required'),
                _('Enter or scan a pre-generated serial barcode first.'),
                'warning',
            )
        try:
            lot = self._find_pregenerated_lot_by_barcode(barcode)
            if not lot:
                raise UserError(_('No pre-generated serial found for barcode "%s".') % barcode)
            serial_name = self._add_fg_serial_lot(lot)
        except UserError as err:
            return self._mc_fg_serial_user_error_notification(err)
        self.manual_scan_fg_barcode = False
        return {
            'warning': {
                'title': _('Serial added'),
                'message': _('%s was assigned to this Material Conversion.') % serial_name,
            }
        }

    def action_scan_manual_fg_barcode(self):
        """Add serial typed in manual_scan_fg_barcode (confirm-state form)."""
        self.ensure_one()
        barcode = self._normalize_mc_barcode(self.manual_scan_fg_barcode)
        if not barcode:
            return self._mc_fg_serial_notification(
                _('Scan required'),
                _('Enter or scan a pre-generated serial barcode, then press Enter.'),
                'warning',
            )
        try:
            lot = self._find_pregenerated_lot_by_barcode(barcode)
            if not lot:
                raise UserError(_('No pre-generated serial found for barcode "%s".') % barcode)
            self._add_fg_serial_lot(lot)
        except UserError as err:
            return self._mc_fg_serial_user_error_notification(err)
        self.manual_scan_fg_barcode = False
        return False

    def on_barcode_scanned(self, barcode):
        """Fallback when barcode_handler triggers an onchange instead of RPC."""
        self.ensure_one()
        lot = self._find_pregenerated_lot_by_barcode(barcode)
        if not lot:
            raise UserError(_('No pre-generated serial found for barcode "%s".') % barcode)
        serial_name = self._add_fg_serial_lot(lot)
        return {
            'warning': {
                'title': _('Serial added'),
                'message': _(
                    '%s was assigned. Refresh the form if the list is not updated yet.'
                ) % serial_name,
            }
        }

    def _validate_fg_serial_assignment(self):
        """Ensure every non-assembled tracked FG line has full serial/lot coverage."""
        self.ensure_one()
        fg_lines = self._get_non_assembled_tracked_fg_lines()
        if not fg_lines:
            return
        missing_messages = []
        for fg_line in fg_lines:
            lines = self.fg_serial_line_ids.filtered(lambda sl: sl.fg_line_id == fg_line)
            product = fg_line.product_id
            required = fg_line.qty or 0
            if product.tracking == 'serial':
                assigned = len(lines)
                if float_compare(required, round(required), precision_digits=6) != 0:
                    raise UserError(_(
                        'Finished product "%s" quantity must be a whole number for serial tracking.'
                    ) % product.display_name)
                required_int = int(required)
                if assigned > required_int:
                    raise UserError(_(
                        'Too many serials assigned for "%s" (%s assigned, %s required). '
                        'Remove extra serial lines before Done.'
                    ) % (product.display_name, assigned, required_int))
                if assigned != required_int:
                    missing_messages.append(
                        '%s: %s of %s serials assigned' % (
                            product.display_name, assigned, required_int,
                        )
                    )
            else:
                assigned = sum(lines.mapped('qty'))
                if float_compare(assigned, required, precision_digits=6) != 0:
                    missing_messages.append(
                        '%s: %s of %s quantity assigned' % (
                            product.display_name, assigned, required,
                        )
                    )
        if missing_messages:
            raise UserError(_(
                'Assign all pre-generated finished-good serials before Done:\n%s'
            ) % '\n'.join(missing_messages))

    def _validate_assigned_lots_for_production(self):
        """Block Done when assigned labels already have stock at the destination."""
        self.ensure_one()
        Quant = self.env['stock.quant'].sudo()
        for sl in self.fg_serial_line_ids:
            lot = sl.lot_id
            if lot.pending_mc_head_id and lot.pending_mc_head_id != self:
                raise UserError(_(
                    'Serial "%s" is assigned to another Material Conversion (%s).'
                ) % (lot.name, lot.pending_mc_head_id.code))
            existing = Quant.search([
                ('lot_id', '=', lot.id),
                ('location_id', '=', self.location_id.id),
                ('quantity', '>', 0),
            ], limit=1)
            if existing:
                raise UserError(_(
                    'Serial "%s" already has stock at "%s" before this conversion is completed. '
                    'A previous failed attempt may have created duplicate inventory. '
                    'Adjust stock or reset this conversion to draft, then re-assign serials.'
                ) % (lot.name, self.location_id.display_name))

    def _finalize_fg_serial_lots_after_production(self, serial_lines):
        lots = serial_lines.mapped('lot_id')
        lots.write({
            'linked_with_stock': True,
            'pending_mc_head_id': False,
        })

    def _create_fg_move_lines_from_serial_assignment(self, fg_rec, move, stock_move_line_obj, production_location):
        """Create stock move lines from pre-assigned fg_serial_line_ids."""
        self.ensure_one()
        serial_lines = self.fg_serial_line_ids.filtered(lambda sl: sl.fg_line_id == fg_rec)
        if not serial_lines:
            raise UserError(_(
                'No finished-good serials assigned for product "%s".'
            ) % fg_rec.product_id.display_name)
        Quant = self.env['stock.quant'].sudo()
        for sl in serial_lines:
            lot = sl.lot_id
            if fg_rec.product_id.tracking == 'serial':
                if float_compare(sl.qty, 1.0, precision_digits=6) != 0:
                    raise UserError(_(
                        'Serial-tracked product "%s" requires quantity 1 per move line (serial "%s").'
                    ) % (fg_rec.product_id.display_name, lot.name))
                qty_done = 1.0
            else:
                qty_done = sl.qty
            existing = Quant.search([
                ('lot_id', '=', lot.id),
                ('location_id', '=', self.location_id.id),
                ('quantity', '>', 0),
            ], limit=1)
            if existing:
                raise UserError(_(
                    'Serial "%s" already has stock at "%s". '
                    'Cannot receive the same serial twice for this conversion.'
                ) % (lot.name, self.location_id.display_name))
            stock_move_line_obj.create({
                'move_id': move.id,
                'product_id': fg_rec.product_id.id,
                'product_uom_id': fg_rec.product_id.uom_id.id,
                'lot_id': lot.id,
                'qty_done': qty_done,
                'location_id': production_location.id,
                'location_dest_id': self.location_id.id,
            })

    def action_back_to_draft(self):
        for rec in self:
            lots = rec.fg_serial_line_ids.mapped('lot_id')
            rec.fg_serial_line_ids.unlink()
            lots.filtered(lambda lot: lot.pending_mc_head_id == rec).write({
                'pending_mc_head_id': False,
            })
        return super(SingleLineMo2HeadAssembly, self).action_back_to_draft()

    @api.depends('code', 'state', 'location_id')
    def _compute_slmo_serial_move_lines(self):
        """
        Split tracked stock move lines into RM vs FG based on source/destination locations.
        RM: internal production location -> production location
        FG: production location -> internal production location
        """
        Move = self.env['stock.move'].sudo()
        for rec in self:
            rec.fg_serial_move_line_ids = [(5, 0, 0)]
            rec.rm_serial_move_line_ids = [(5, 0, 0)]
            if not rec.code or rec.state != 'done' or not rec.location_id:
                continue

            moves = Move.search([('name', '=', rec.code), ('state', '=', 'done')])
            if not moves:
                continue

            tracked_lines = moves.mapped('move_line_ids').filtered(lambda l: l.lot_id)
            if not tracked_lines:
                continue

            rm_lines = tracked_lines.filtered(
                lambda l: l.location_id == rec.location_id and getattr(l.location_dest_id, 'usage', False) == 'production'
            )
            fg_lines = tracked_lines.filtered(
                lambda l: l.location_dest_id == rec.location_id and getattr(l.location_id, 'usage', False) == 'production'
            )

            rec.rm_serial_move_line_ids = [(6, 0, rm_lines.ids)]
            rec.fg_serial_move_line_ids = [(6, 0, fg_lines.ids)]

    def action_check_assembly(self):
        """Refresh costs, check stock, and validate assembly count matches finished product qty."""
        self.ensure_one()
        if not self.is_rm_calculate:
            self.action_rm_calculate()
        self.action_rm_refresh_costs()
        self.action_chk_availability()
        assembly_fg_lines = self.fg_line_ids.filtered(
            lambda l: getattr(l, 'std_head_id', False)
            and getattr(l.std_head_id, 'is_assembled_conversion', False)
        )
        if not assembly_fg_lines:
            return

        required_by_product = {}
        for line in assembly_fg_lines:
            required_by_product[line.product_id.id] = required_by_product.get(line.product_id.id, 0.0) + (line.qty or 0.0)

        for product_id, required_qty in required_by_product.items():
            # Assemblies are 1-per-unit; enforce integer quantities for assembly products.
            if float_compare(required_qty, round(required_qty), precision_digits=6) != 0:
                product = self.env['product.product'].browse(product_id)
                raise UserError(_(
                    "Finished product quantity for assembly product '%s' must be a whole number; got %s."
                ) % (product.display_name, required_qty))

        selected_by_product = {}
        for asm in self.assembly_ids:
            selected_by_product[asm.product_id.id] = selected_by_product.get(asm.product_id.id, 0) + 1

        extra_product_ids = set(selected_by_product) - set(required_by_product)
        if extra_product_ids:
            extras = self.env['product.product'].browse(list(extra_product_ids)).mapped('display_name')
            raise UserError(_(
                "Assemblies are selected for products that are not being produced as assembly items in this conversion: %s."
            ) % (', '.join(extras),))

        for product_id, required_qty in required_by_product.items():
            selected = selected_by_product.get(product_id, 0)
            required_int = int(round(required_qty))
            if selected != required_int:
                product = self.env['product.product'].browse(product_id)
                raise UserError(_(
                    "Number of selected assemblies for '%s' (%s) must equal the quantity to produce (%s)."
                ) % (product.display_name, selected, required_int))

    def action_done(self):
        """Override to create FG move lines with lots for selected assemblies or pre-assigned serials."""
        self.ensure_one()
        # COST_GAP_INSTRUMENT begin
        for line in self.rm_line_ids:
            product = line.product_id
            if not product:
                continue
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={product_id=%s, line_qty=%s} | out={std=%s, other=%s}',
                'before', 'slmo_assembly_done_rm', self.code,
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                product.id, getattr(line, 'qty', None), product.standard_price, product.other_cost,
                )
        for line in self.fg_line_ids:
            product = line.product_id
            if not product:
                continue
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={product_id=%s, line_qty=%s} | out={std=%s, other=%s}',
                'before', 'slmo_assembly_done_fg', self.code,
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                product.id, getattr(line, 'qty', None), product.standard_price, product.other_cost,
                )
        # COST_GAP_INSTRUMENT end
        self.action_check_assembly()
        self._validate_fg_serial_assignment()
        self._validate_assigned_lots_for_production()
        acc_move_obj = self.env['account.move']
        stock_move_obj = self.env['stock.move'].sudo()
        stock_move_line_obj = self.env['stock.move.line']
        lot_obj = self.env['stock.production.lot'].sudo()

        # ------------------------------------------------------------------
        # DISABLED: auto-generation of FG serials from product lot_sequence_id.
        # Non-assembled tracked conversions now require pre-generated labels to be
        # scanned or manually selected on the form (confirm state) before Done.
        # ------------------------------------------------------------------
        # def _create_lot_from_product_sequence(product, company):
        #     ...
        # def _ensure_fg_tracked_move_lines(rec, fg_rec, move):
        #     ...

        for rec in self:
            rec.action_distribute_fg_damage_amt()

            for rmrow in rec.rm_line_ids:
                if rmrow.qty > rmrow.available_stock:
                    raise ValidationError("RM Consume Quantity can not be greater than On Hand Stock of '%s'!") % (rmrow.product_id.name)

            reference = rec.code
            output_account_id = rec.output_account_id.id if rec.output_account_id else None
            if not output_account_id:
                raise ValidationError(_("Required Output account!!!"))

            damage_qty = sum(rec.rm_line_ids.mapped('damage_qty'))
            if damage_qty > 0:
                scrap_location = self.env['stock.location'].search([('scrap_location', '=', True), ('state', '=', 'done')], limit=1)
                if not scrap_location:
                    raise ValidationError(_("Required Scrap/Loss location!!!"))

            production_qty = sum(rec.rm_line_ids.mapped('production_qty'))
            if production_qty > 0:
                production_location = self.env['stock.location'].search([('usage', '=', 'production'), ('state', '=', 'done')], limit=1)
                if not production_location:
                    raise ValidationError(_("Required Virtual Production location!!!"))

                for rm_rec in rec.rm_line_ids:
                    use_assembly_lots = (
                        rec.assembly_ids
                        and rm_rec.product_id.tracking in ('lot', 'serial')
                    )
                    move_vals = {
                        'name': reference,
                        'product_id': rm_rec.product_id.id,
                        'product_uom': rm_rec.product_id.uom_id.id,
                        'product_uom_qty': rm_rec.production_qty,
                        'location_id': rec.location_id.id,
                        'location_dest_id': production_location.id,
                        'quantity_done': 0 if use_assembly_lots else rm_rec.production_qty,
                        'date': rec.date,
                        'date_expected': rec.date
                    }
                    mo_move_obj = stock_move_obj.create(move_vals)
                    if use_assembly_lots:
                        for asm in rec.assembly_ids:
                            for raw in asm.raw_serial_line_ids:
                                if raw.product_id != rm_rec.product_id:
                                    continue
                                if not raw.lot_id:
                                    continue
                                stock_move_line_obj.create({
                                    'move_id': mo_move_obj.id,
                                    'product_id': rm_rec.product_id.id,
                                    'product_uom_id': rm_rec.product_id.uom_id.id,
                                    'lot_id': raw.lot_id.id,
                                    'qty_done': 1.0,
                                    'location_id': rec.location_id.id,
                                    'location_dest_id': production_location.id,
                                })
                    mo_move_obj.sudo()._action_done()
                    if mo_move_obj:
                        mo_move_obj.write({'date': rec.date})
                        st_mv_line_rows = stock_move_line_obj.search([('move_id', '=', mo_move_obj.id)])
                        if st_mv_line_rows:
                            for st_mv_ln in st_mv_line_rows:
                                st_mv_ln.write({'date': rec.date})
                        journal_obj = acc_move_obj.search([('stock_move_id', '=', mo_move_obj.id)], limit=1)
                        if journal_obj:
                            journal_obj.button_draft()
                            journal_obj.write({'location_id': rec.location_id.id, 'sl_mo_id': rec.id, 'date': rec.date})
                            line_val_list = []
                            for row in journal_obj.line_ids:
                                row.location_id = rec.location_id.id
                                if row.debit > 0:
                                    row.account_id = output_account_id
                                if rm_rec.other_cost > 0:
                                    if row.debit > 0:
                                        line_val_list.append((0, 0, {'id': row.id, 'debit': rm_rec.other_cost * rm_rec.production_qty, 'name': row.name, 'account_id': row.account_id.id, 'credit': 0, 'partner_id': row.partner_id.id, 'location_id': rec.location_id.id}))
                                    if row.credit > 0:
                                        line_val_list.append((0, 0, {'id': row.id, 'credit': rm_rec.other_cost * rm_rec.production_qty, 'name': row.name, 'account_id': row.account_id.id, 'debit': 0, 'partner_id': row.partner_id.id, 'location_id': rec.location_id.id}))
                            if len(line_val_list) >= 2:
                                journal_obj.write({'line_ids': line_val_list})
                            journal_obj.action_post()

                for fg_rec in rec.fg_line_ids:
                    fg_assemblies = rec.assembly_ids.filtered(lambda a: a.product_id == fg_rec.product_id)
                    std_head = getattr(fg_rec, 'std_head_id', False)
                    use_serial_assignment = (
                        std_head
                        and not getattr(std_head, 'is_assembled_conversion', False)
                        and fg_rec.product_id.tracking in ('lot', 'serial')
                    )
                    move_vals = {
                        'name': reference,
                        'product_id': fg_rec.product_id.id,
                        'product_uom': fg_rec.product_id.uom_id.id,
                        'product_uom_qty': fg_rec.qty,
                        'location_id': production_location.id,
                        'location_dest_id': rec.location_id.id,
                        'price_unit': fg_rec.cost_price,
                        'date': rec.date,
                        'date_expected': rec.date
                    }
                    if fg_assemblies and fg_rec.product_id.tracking in ('lot', 'serial'):
                        move_vals['quantity_done'] = 0
                        mo_move_obj2 = stock_move_obj.create(move_vals)
                        for asm in fg_assemblies:
                            # Use serial from assembly (QC-checked) when set, else create by convention
                            lot = asm.finished_lot_id
                            if not lot:
                                lot_name = '%s-FG-%s' % (reference, asm.id)
                                lot = lot_obj.search([('name', '=', lot_name), ('product_id', '=', fg_rec.product_id.id)], limit=1)
                                if not lot:
                                    lot = lot_obj.create({'name': lot_name, 'product_id': fg_rec.product_id.id})
                            stock_move_line_obj.create({
                                'move_id': mo_move_obj2.id,
                                'product_id': fg_rec.product_id.id,
                                'product_uom_id': fg_rec.product_id.uom_id.id,
                                'lot_id': lot.id,
                                'qty_done': 1,
                                'location_id': production_location.id,
                                'location_dest_id': rec.location_id.id,
                            })
                            asm.write({'finished_lot_id': lot.id, 'state': 'produced'})
                        remaining = int(fg_rec.qty) - len(fg_assemblies)
                        if remaining > 0:
                            if fg_rec.product_id.tracking == 'serial':
                                for i in range(remaining):
                                    lot_name = '%s-FG-X%d' % (reference, i)
                                    lot = lot_obj.create({'name': lot_name, 'product_id': fg_rec.product_id.id})
                                    stock_move_line_obj.create({
                                        'move_id': mo_move_obj2.id,
                                        'product_id': fg_rec.product_id.id,
                                        'product_uom_id': fg_rec.product_id.uom_id.id,
                                        'lot_id': lot.id,
                                        'qty_done': 1,
                                        'location_id': production_location.id,
                                        'location_dest_id': rec.location_id.id,
                                    })
                            else:
                                stock_move_line_obj.create({
                                    'move_id': mo_move_obj2.id,
                                    'product_id': fg_rec.product_id.id,
                                    'product_uom_id': fg_rec.product_id.uom_id.id,
                                    'qty_done': remaining,
                                    'location_id': production_location.id,
                                    'location_dest_id': rec.location_id.id,
                                })
                    else:
                        if use_serial_assignment:
                            move_vals['quantity_done'] = 0
                            mo_move_obj2 = stock_move_obj.create(move_vals)
                            rec._create_fg_move_lines_from_serial_assignment(
                                fg_rec, mo_move_obj2, stock_move_line_obj, production_location,
                            )
                        else:
                            move_vals['quantity_done'] = fg_rec.qty
                            mo_move_obj2 = stock_move_obj.create(move_vals)

                    mo_move_obj2.sudo()._action_done()
                    if use_serial_assignment and mo_move_obj2.state == 'done':
                        rec._finalize_fg_serial_lots_after_production(
                            rec.fg_serial_line_ids.filtered(lambda sl: sl.fg_line_id == fg_rec)
                        )
                    all_internal_total_qty = sum(self.env['stock.quant'].search([('product_id', '=', fg_rec.product_id.id), ('quantity', '>', 0), ('location_id.usage', '=', 'internal')]).mapped('quantity'))
                    if mo_move_obj2.state == 'done':
                        all_internal_total_qty -= fg_rec.qty
                    fg_rec.product_id.other_cost = self.env['stock.picking']._average_other_cost(fg_rec.product_id.other_cost, all_internal_total_qty, mo_move_obj2.other_cost, fg_rec.qty)
                    stock_rows = self.env['stock.quant'].search([('product_id', '=', fg_rec.product_id.id), ('quantity', '>', 0), ('location_id.usage', '=', 'internal')])
                    for row in stock_rows:
                        row._set_other_cost_on_stock_quant(fg_rec.product_id.other_cost)
                    if mo_move_obj2:
                        mo_move_obj2.write({'date': rec.date})
                        st_mv_line_rows = stock_move_line_obj.search([('move_id', '=', mo_move_obj2.id)])
                        if st_mv_line_rows:
                            for st_mv_ln in st_mv_line_rows:
                                st_mv_ln.write({'date': rec.date})
                        journal_obj2 = acc_move_obj.search([('stock_move_id', '=', mo_move_obj2.id)], limit=1)
                        if journal_obj2:
                            journal_obj2.button_draft()
                            journal_obj2.write({'location_id': rec.location_id.id, 'sl_mo_id': rec.id, 'date': rec.date})
                            for row2 in journal_obj2.line_ids:
                                row2.location_id = rec.location_id.id
                                if row2.credit > 0:
                                    row2.account_id = output_account_id
                            journal_obj2.action_post()

            if damage_qty > 0:
                for dm_rec in rec.rm_line_ids:
                    if dm_rec.damage_qty > 0:
                        scrap_obj = self.env['stock.scrap'].create({
                            'state': 'draft',
                            'name': self.env['ir.sequence'].next_by_code('stock.scrap') or _('New'),
                            'product_id': dm_rec.product_id.id,
                            'product_uom_id': dm_rec.product_id.uom_id.id,
                            'location_id': rec.location_id.id,
                            'scrap_location_id': scrap_location.id,
                            'origin': reference,
                            'scrap_qty': dm_rec.damage_qty,
                            'date_done': rec.date,
                            'order_by_id': self.env.uid or None,
                            'approve_by_id': self.env.uid or None
                        })
                        if scrap_obj:
                            scrap_obj.action_validate()
                            scrap_obj.write({'date_done': rec.date})
                            move_id = scrap_obj.move_id.id if scrap_obj.move_id else None
                            if scrap_obj.move_id:
                                scrap_obj.move_id.write({'date': rec.date})
                            if move_id:
                                st_mv_line_rows = stock_move_line_obj.search([('move_id', '=', move_id)])
                                if st_mv_line_rows:
                                    for st_mv_ln in st_mv_line_rows:
                                        st_mv_ln.write({'date': rec.date})
                            journal_obj = self.env['account.move'].search([('stock_move_id', '=', move_id)], limit=1)
                            if journal_obj:
                                journal_obj.button_draft()
                                journal_obj.write({'location_id': rec.location_id.id, 'ref': reference + ' - ' + str(journal_obj.ref), 'sl_mo_id': rec.id, 'date': rec.date})
                                for line in journal_obj.line_ids:
                                    if line.debit > 0:
                                        conversion_standard = self.env['single.line.mo2.std.head'].sudo().search([('id', 'in', rec.fg_line_ids.std_head_id.ids), ('rm_line_ids.product_id', '=', line.product_id.id), ('state', '=', 'done')], limit=1)
                                        line.account_id = conversion_standard.damage_account_id.id
                                line_val_list = []
                                for row in journal_obj.line_ids:
                                    row.location_id = rec.location_id.id
                                    if dm_rec.other_cost > 0:
                                        if row.debit > 0:
                                            conversion_standard = self.env['single.line.mo2.std.head'].sudo().search([('id', 'in', rec.fg_line_ids.std_head_id.ids), ('rm_line_ids.product_id', '=', row.product_id.id), ('state', '=', 'done')], limit=1)
                                            line_val_list.append((0, 0, {'id': row.id, 'debit': dm_rec.other_cost * dm_rec.damage_qty, 'name': row.name, 'account_id': conversion_standard.damage_account_id.id, 'credit': 0, 'partner_id': row.partner_id.id, 'location_id': rec.location_id.id}))
                                        if row.credit > 0:
                                            line_val_list.append((0, 0, {'id': row.id, 'credit': dm_rec.other_cost * dm_rec.damage_qty, 'name': row.name, 'account_id': row.account_id.id, 'debit': 0, 'partner_id': row.partner_id.id, 'location_id': rec.location_id.id}))
                                    if len(line_val_list) >= 2:
                                        journal_obj.write({'line_ids': line_val_list})
                                journal_obj.action_post()

            self.is_rm_calculate = True
            rec.state = 'done'
            # COST_GAP_INSTRUMENT begin
            for line in rec.rm_line_ids:
                product = line.product_id
                if not product:
                    continue
                _logger.info(
                    'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                    'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                    'in={product_id=%s, line_qty=%s} | out={std=%s, other=%s}',
                    'after', 'slmo_assembly_done_rm', rec.code,
                    product.display_name, product.default_code,
                    product.standard_price, product.other_cost, product.quantity_svl,
                    product.write_date,
                    product.id, getattr(line, 'qty', None), product.standard_price, product.other_cost,
                    )
            for line in rec.fg_line_ids:
                product = line.product_id
                if not product:
                    continue
                _logger.info(
                    'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                    'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                    'in={product_id=%s, line_qty=%s} | out={std=%s, other=%s}',
                    'after', 'slmo_assembly_done_fg', rec.code,
                    product.display_name, product.default_code,
                    product.standard_price, product.other_cost, product.quantity_svl,
                    product.write_date,
                    product.id, getattr(line, 'qty', None), product.standard_price, product.other_cost,
                    )
            # COST_GAP_INSTRUMENT end
