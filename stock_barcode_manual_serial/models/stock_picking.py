# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

import logging

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools.float_utils import float_compare, float_is_zero

_logger = logging.getLogger(__name__)


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    serial_assignment_mode = fields.Selection(
        related='picking_type_id.serial_assignment_mode',
        readonly=True,
    )
    manual_barcode_package_id = fields.Many2one(
        'stock.quant.package',
        string='Barcode Package Scan',
        copy=False,
        help='Set when a full package is scanned in manual barcode mode. Used to '
             'block validate if the operator changes scans after a package scan.',
    )
    manual_barcode_package_serial_count = fields.Integer(
        string='Barcode Package Serial Count',
        copy=False,
    )

    def _is_manual_serial_scan_picking(self):
        self.ensure_one()
        return self.picking_type_id._is_manual_serial_scan_operation_type()

    def _barcode_use_nosuggest_lines(self):
        self.ensure_one()
        return self._is_manual_serial_scan_picking()

    def _barcode_move_line_field(self):
        self.ensure_one()
        if self._barcode_use_nosuggest_lines():
            return 'move_line_nosuggest_ids'
        return 'move_line_ids'

    def _format_barcode_move_lines(self, move_lines):
        """Return move line dicts in the shape expected by the barcode client action."""
        if not move_lines:
            return []
        move_line_fields = [
            'product_id',
            'location_id',
            'location_dest_id',
            'qty_done',
            'display_name',
            'product_uom_qty',
            'product_uom_id',
            'product_barcode',
            'owner_id',
            'lot_id',
            'lot_name',
            'package_id',
            'result_package_id',
            'dummy_id',
        ]
        lines_data = move_lines.read(move_line_fields)
        product_ids = tuple({
            line['product_id'][0] for line in lines_data if line.get('product_id')
        })
        tracking_and_barcode_per_product_id = {}
        if product_ids:
            for res in self.env['product.product'].with_context(active_test=False).search_read(
                    [('id', 'in', product_ids)], ['display_name', 'tracking', 'barcode']):
                tracking_and_barcode_per_product_id[res.pop('id')] = res
        moves_by_line_id = {move_line.id: move_line.move_id for move_line in move_lines}
        for line in lines_data:
            product_data = {}
            if line.get('product_id'):
                product_id = line['product_id'][0]
                product_data = tracking_and_barcode_per_product_id.get(product_id, {})
                line['product_id'] = {'id': product_id, **product_data}
                line['display_name'] = product_data.get('display_name') or line.get('display_name')
            move = moves_by_line_id.get(line['id'])
            picking = move.picking_id if move else self[:1]
            if move and not line.get('product_uom_qty'):
                if (
                    picking._is_manual_serial_scan_picking()
                    and move.product_id.tracking == 'serial'
                ):
                    line['product_uom_qty'] = 0
                elif move.product_id.tracking == 'serial':
                    line['product_uom_qty'] = 1
                else:
                    line['product_uom_qty'] = move.product_uom_qty
            if line.get('location_id'):
                loc_id, loc_name = line['location_id']
                line['location_id'] = {'id': loc_id, 'display_name': loc_name}
            if line.get('location_dest_id'):
                loc_id, loc_name = line['location_dest_id']
                line['location_dest_id'] = {'id': loc_id, 'display_name': loc_name}
        return lines_data

    def _manual_scan_line_is_filled(self, move_line):
        if move_line.product_id.tracking == 'serial':
            return bool(move_line.lot_id or move_line.lot_name)
        return bool(move_line.lot_id or move_line.lot_name or move_line.qty_done)

    def _normalize_serial_scan_line_qty(self, move):
        """Reset phantom qty on serial slots without a lot (e.g. PO receipt rows)."""
        picking = move.picking_id
        if not picking._is_manual_serial_scan_picking():
            return
        if move.product_id.tracking != 'serial':
            return
        clear_ctx = {
            'bypass_reservation_update': True,
            'manual_serial_scan_no_reserve': True,
        }
        rounding = move.product_uom.rounding
        for line in picking._manual_scan_lines_for_move(move):
            if line.lot_id or line.lot_name:
                continue
            vals = {}
            if line.qty_done and not float_is_zero(line.qty_done, precision_rounding=rounding):
                vals['qty_done'] = 0
            if line.product_uom_qty and not float_is_zero(
                    line.product_uom_qty, precision_rounding=rounding):
                vals['product_uom_qty'] = 0
            if vals:
                _logger.debug(
                    'manual serial scan: normalize line %s on move %s -> %s',
                    line.id, move.id, vals,
                )
                line.with_context(**clear_ctx).write(vals)

    def _is_manual_pick_from_stock_move(self, move):
        """Internal/delivery: scan existing serials from source stock."""
        picking_type = move.picking_type_id
        return bool(
            picking_type._is_manual_serial_scan_operation_type()
            and picking_type.code in ('internal', 'outgoing')
            and move.product_id.tracking == 'serial'
        )

    def _clear_manual_pick_serial_scans_for_assign(self, move):
        """On Check Availability: drop reservations and clear scanned serials."""
        picking = move.picking_id
        if not picking._is_manual_serial_scan_picking():
            return
        if not self._is_manual_pick_from_stock_move(move):
            return
        clear_ctx = {
            'bypass_reservation_update': True,
            'manual_serial_scan_no_reserve': True,
        }
        if move.move_line_ids:
            move._do_unreserve()
        lines = picking._manual_scan_lines_for_move(move)
        for line in lines:
            if not picking._manual_scan_line_is_filled(line) and not line.qty_done:
                continue
            _logger.debug(
                'manual serial scan: clear scanned line %s on move %s (re-assign)',
                line.id, move.id,
            )
            line.with_context(**clear_ctx).write({
                'lot_id': False,
                'lot_name': False,
                'qty_done': 0,
                'product_uom_qty': 0,
            })

    def _clear_manual_serial_draft_lines(self, move):
        """Drop un-scanned serial rows left by standard assign/reservation."""
        picking = move.picking_id
        if not picking._is_manual_serial_scan_picking():
            return
        if move.product_id.tracking != 'serial':
            return
        draft_lines = picking._manual_scan_lines_for_move(move).filtered(
            lambda ml: not ml.lot_id and not ml.lot_name
        )
        if draft_lines:
            _logger.debug(
                'manual serial scan: unlink %s draft lines on move %s',
                draft_lines.ids, move.id,
            )
            draft_lines.unlink()

    def _manual_scan_lines_for_move(self, move):
        """All barcode scan lines for a move (nosuggest placeholders + reserved rows)."""
        return (move.move_line_nosuggest_ids | move.move_line_ids.filtered(
            lambda ml: ml.product_id == move.product_id
        )).sorted('id')

    def _get_manual_barcode_move_lines(self):
        """Union of scan lines shown in the barcode client action."""
        self.ensure_one()
        lines = self.env['stock.move.line']
        tracked_moves = self.move_lines.filtered(
            lambda m: m.product_id.tracking != 'none' and m.state not in ('done', 'cancel')
        )
        for move in tracked_moves:
            lines |= self._manual_scan_lines_for_move(move)
        return lines.sorted('id')

    def _cleanup_manual_scan_placeholder_lines(self):
        """Remove empty placeholder rows for manual serial scan moves."""
        for picking in self:
            if not picking._is_manual_serial_scan_picking():
                continue
            tracked_moves = picking.move_lines.filtered(
                lambda m: m.product_id.tracking != 'none' and m.state not in ('done', 'cancel')
            )
            for move in tracked_moves:
                stale_lines = picking._manual_scan_lines_for_move(move).filtered(
                    lambda ml: not picking._manual_scan_line_is_filled(ml)
                )
                if stale_lines:
                    _logger.debug(
                        'manual serial scan: unlink %s stale lines on move %s',
                        stale_lines.ids, move.id,
                    )
                    stale_lines.unlink()

    def _remove_incoming_serial_bulk_qty_done_lines(self, move):
        """Drop custom PO bulk qty_done rows on incoming serial receipts."""
        picking = move.picking_id
        if picking.picking_type_id.code != 'incoming' or move.product_id.tracking != 'serial':
            return
        bulk_lines = move.move_line_ids.filtered(
            lambda ml: not picking._manual_scan_line_is_filled(ml) and ml.qty_done
        )
        if bulk_lines:
            _logger.debug(
                'manual serial scan: unlink %s bulk qty_done lines on move %s',
                bulk_lines.ids, move.id,
            )
            bulk_lines.unlink()

    def _reconcile_serial_scan_placeholder_lines(self, move):
        """Keep exactly demand-count slots: filled scans + empty placeholders."""
        picking = move.picking_id
        if not picking._is_manual_serial_scan_picking():
            return
        if move.product_id.tracking != 'serial':
            return

        picking._remove_incoming_serial_bulk_qty_done_lines(move)
        picking._normalize_serial_scan_line_qty(move)
        picking._clear_manual_serial_draft_lines(move)

        target = int(move.product_uom_qty)
        MoveLine = self.env['stock.move.line']
        location_dest = move.location_dest_id._get_putaway_strategy(move.product_id)
        base_vals = {
            'move_id': move.id,
            'picking_id': picking.id,
            'product_id': move.product_id.id,
            'product_uom_id': move.product_uom.id,
            'location_id': move.location_id.id,
            'location_dest_id': location_dest.id or move.location_dest_id.id,
        }

        lines = picking._manual_scan_lines_for_move(move)
        filled = lines.filtered(lambda ml: picking._manual_scan_line_is_filled(ml))
        empty = lines - filled

        if len(filled) > target:
            _logger.warning(
                'manual serial scan: move %s has %s scanned serials for demand %s',
                move.id, len(filled), target,
            )

        max_empty = max(0, target - len(filled))
        while len(empty) > max_empty:
            _logger.debug(
                'manual serial scan: unlink excess empty line %s on move %s',
                empty[-1].id, move.id,
            )
            empty[-1].unlink()
            empty = empty[:-1]

        to_create = target - len(filled) - len(empty)
        for _unused in range(to_create):
            MoveLine.create(dict(base_vals, product_uom_qty=0, qty_done=0))

    def _ensure_manual_scan_placeholder_lines(self):
        """Create scan slots for demand and drop excess placeholder rows."""
        self._reconcile_manual_scan_placeholder_lines()

    def _reconcile_manual_scan_placeholder_lines(self):
        """Keep exactly demand-count scan slots per tracked move."""
        for picking in self:
            if not picking._is_manual_serial_scan_picking():
                continue
            tracked_moves = picking.move_lines.filtered(
                lambda m: m.product_id.tracking != 'none' and m.state not in ('done', 'cancel')
            )
            for move in tracked_moves:
                if move.product_id.tracking == 'serial':
                    picking._reconcile_serial_scan_placeholder_lines(move)
                    continue
                picking._normalize_serial_scan_line_qty(move)
                location_dest = move.location_dest_id._get_putaway_strategy(move.product_id)
                base_vals = {
                    'move_id': move.id,
                    'picking_id': picking.id,
                    'product_id': move.product_id.id,
                    'product_uom_id': move.product_uom.id,
                    'location_id': move.location_id.id,
                    'location_dest_id': location_dest.id or move.location_dest_id.id,
                }
                pending_lines = move.move_line_nosuggest_ids.filtered(
                    lambda ml: not ml.lot_id and not ml.lot_name
                )
                if not pending_lines:
                    self.env['stock.move.line'].create(dict(
                        base_vals,
                        product_uom_qty=0,
                        qty_done=0,
                    ))

    def barcode_clear_scan_line(self, line_id):
        """Clear a wrong scan or drop an over-scanned line, then reconcile slots."""
        self.ensure_one()
        if self.state in ('done', 'cancel'):
            raise UserError(_(
                'This transfer is already %s. Scanned serials cannot be changed.',
            ) % self.state)
        if not self._is_manual_serial_scan_picking():
            return self.get_barcode_view_state()

        line = self.env['stock.move.line'].browse(line_id)
        if not line.exists() or line.picking_id != self:
            return self.get_barcode_view_state()

        move = line.move_id
        was_filled = self._manual_scan_line_is_filled(line)
        package_to_detach = line.result_package_id or line.package_id
        orphan_lot = line.lot_id if line._is_manual_receipt_scan_line() and was_filled else False
        clear_ctx = {
            'bypass_reservation_update': True,
            'manual_serial_scan_no_reserve': True,
        }
        _logger.debug(
            'manual serial scan: clear line %s (filled=%s) on picking %s move %s',
            line.id, was_filled, self.id, move.id,
        )

        if package_to_detach and was_filled:
            self._clear_package_scan_lines(package_to_detach)
        elif move.product_id.tracking == 'serial':
            target = int(move.product_uom_qty)
            total = len(self._manual_scan_lines_for_move(move))
            if total > target and not was_filled:
                line.unlink()
            elif total > target and was_filled:
                line.with_context(**clear_ctx).write({
                    'lot_id': False,
                    'lot_name': False,
                    'qty_done': 0,
                    'product_uom_qty': 0,
                })
            elif was_filled:
                line.with_context(**clear_ctx).write({
                    'lot_id': False,
                    'lot_name': False,
                    'qty_done': 0,
                    'product_uom_qty': 0,
                })
        elif was_filled:
            line.with_context(**clear_ctx).write({
                'lot_id': False,
                'lot_name': False,
                'qty_done': 0,
                'product_uom_qty': 0,
            })

        if orphan_lot:
            line._unlink_orphan_manual_receipt_lot(orphan_lot)

        self._sync_manual_package_scan_tracking()
        self._reconcile_manual_scan_placeholder_lines()
        return self.with_context(manual_barcode_skip_reconcile=True).get_barcode_view_state()

    def _uses_manual_package_scan(self):
        self.ensure_one()
        return (
            self._is_manual_serial_scan_picking()
            and self.picking_type_id.code in ('internal', 'outgoing')
        )

    def _clear_package_scan_lines(self, package):
        """Remove every serial scan linked to this package."""
        self.ensure_one()
        if not package:
            return
        lines = self._get_manual_barcode_move_lines().filtered(
            lambda ml: ml.result_package_id == package or ml.package_id == package
        )
        filled = lines.filtered(lambda ml: self._manual_scan_line_is_filled(ml))
        if not filled:
            return
        clear_ctx = {
            'bypass_reservation_update': True,
            'manual_serial_scan_no_reserve': True,
        }
        filled.with_context(**clear_ctx).write({
            'lot_id': False,
            'lot_name': False,
            'qty_done': 0,
            'product_uom_qty': 0,
            'package_id': False,
            'result_package_id': False,
        })
        self._clear_manual_package_scan_tracking()

    def _package_serial_count(self, package):
        return len(package.quant_ids.filtered(
            lambda q: q.quantity > 0 or q.reserved_quantity > 0
        ))

    def _register_manual_package_scan(self, package):
        """Remember a full package scan until validate or all scans are cleared."""
        self.ensure_one()
        if not self._uses_manual_package_scan() or not package:
            return
        serial_count = self._package_serial_count(package)
        if not serial_count:
            return
        self.write({
            'manual_barcode_package_id': package.id,
            'manual_barcode_package_serial_count': serial_count,
        })

    def register_manual_barcode_package_scan(self, package_id):
        """Persist package-scan tracking without reloading/reconciling scan lines."""
        self.ensure_one()
        package = self.env['stock.quant.package'].browse(package_id)
        if package.exists():
            self._register_manual_package_scan(package)
        return True

    def _clear_manual_package_scan_tracking(self):
        self.write({
            'manual_barcode_package_id': False,
            'manual_barcode_package_serial_count': 0,
        })

    def _sync_manual_package_scan_tracking(self):
        """Drop package-scan tracking once every serial scan slot is empty."""
        self.ensure_one()
        if not self.manual_barcode_package_id:
            return
        filled = self._get_manual_barcode_move_lines().filtered(
            lambda ml: self._manual_scan_line_is_filled(ml)
        )
        if not filled:
            self._clear_manual_package_scan_tracking()

    def _raise_partial_package_scan_error(self, package, expected, actual):
        raise UserError(_(
            'Package "%(package)s" was scanned with %(expected)s serial(s), '
            'but only %(actual)s are on this transfer. Partial package picks '
            'are not allowed. Clear all scans from this package and scan '
            'again (full package or individual serials).'
        ) % {
            'package': package.display_name,
            'expected': expected,
            'actual': actual,
        })

    def _check_partial_package_scans(self):
        """Reject validate/backorder when a package scan is only partly on the transfer."""
        for picking in self.filtered(lambda p: p._uses_manual_package_scan()):
            picking._check_partial_package_scans_raise()

    def _check_partial_package_scans_raise(self):
        self.ensure_one()
        if not self._uses_manual_package_scan():
            return
        lines = self._get_manual_barcode_move_lines()
        if self.manual_barcode_package_id:
            expected = self.manual_barcode_package_serial_count
            filled_count = len(lines.filtered(
                lambda ml: self._manual_scan_line_is_filled(ml)
            ))
            if filled_count != expected:
                self._raise_partial_package_scan_error(
                    self.manual_barcode_package_id,
                    expected,
                    filled_count,
                )
        packages = (lines.mapped('result_package_id') | lines.mapped('package_id'))
        for package in packages:
            package_serial_count = self._package_serial_count(package)
            if not package_serial_count:
                continue
            ref_lines = lines.filtered(
                lambda ml, pkg=package: (
                    ml.result_package_id == pkg or ml.package_id == pkg
                )
            )
            if not ref_lines:
                continue
            filled_count = len(ref_lines.filtered(
                lambda ml: self._manual_scan_line_is_filled(ml)
            ))
            if filled_count != package_serial_count:
                self._raise_partial_package_scan_error(
                    package, package_serial_count, filled_count,
                )

    def _reset_manual_serial_scan_lines(self):
        """Rebuild serial scan slots; keep lines that already have a serial."""
        self._reconcile_manual_scan_placeholder_lines()

    def _prepare_manual_barcode_scan(self):
        """Drop auto-reserved serial lines and create scan placeholders for manual mode."""
        for picking in self.filtered(lambda p: p._is_manual_serial_scan_picking()):
            tracked_moves = picking.move_lines.filtered(
                lambda m: m.product_id.tracking != 'none' and m.state not in ('done', 'cancel')
            )
            for move in tracked_moves:
                if picking._is_manual_pick_from_stock_move(move):
                    picking._clear_manual_pick_serial_scans_for_assign(move)
        self._reconcile_manual_scan_placeholder_lines()
        for picking in self.filtered(lambda p: p._is_manual_serial_scan_picking()):
            tracked_moves = picking.move_lines.filtered(
                lambda m: m.product_id.tracking != 'none' and m.state not in ('done', 'cancel')
            )
            tracked_moves._manual_serial_moves_set_availability_state()
            non_tracked_moves = picking.move_lines.filtered(
                lambda m: m.product_id.tracking == 'none' and m.state not in ('done', 'cancel')
            )
            non_tracked_moves._recompute_state()

    def _manual_untracked_moves_fully_undone(self):
        """Non-tracked moves with quantity_done == 0."""
        self.ensure_one()
        moves = self.env['stock.move']
        for move in self.move_lines.filtered(
            lambda m: m.state not in ('done', 'cancel')
            and m.product_id.tracking == 'none'
        ):
            if float_is_zero(
                    move.quantity_done,
                    precision_rounding=move.product_uom.rounding):
                moves |= move
        return moves

    def _apply_manual_untracked_zero_done_quantities(self):
        """Set qty_done on untracked moves up to reserved qty (never above demand).

        Only reserved stock may be marked done so move lines stay aligned with quants.
        """
        self.ensure_one()
        MoveLine = self.env['stock.move.line']
        for move in self._manual_untracked_moves_fully_undone():
            rounding = move.product_uom.rounding
            qty_to_fill = move._manual_untracked_qty_to_fill()
            if float_is_zero(qty_to_fill, precision_rounding=rounding):
                continue
            if not move.move_line_ids:
                if float_is_zero(move.reserved_availability, precision_rounding=rounding):
                    move._action_assign()
                    qty_to_fill = move._manual_untracked_qty_to_fill()
                    if float_is_zero(qty_to_fill, precision_rounding=rounding):
                        continue
                line_vals = move._prepare_move_line_vals(quantity=qty_to_fill)
                MoveLine.create(dict(
                    line_vals,
                    product_uom_qty=qty_to_fill,
                    qty_done=qty_to_fill,
                ))
                continue
            empty_lines = move.move_line_ids.filtered(
                lambda ml: float_is_zero(
                    ml.qty_done, precision_rounding=ml.product_uom_id.rounding)
            )
            if not empty_lines:
                continue
            if len(empty_lines) == 1 and len(move.move_line_ids) == 1:
                empty_lines.qty_done = min(
                    empty_lines.product_uom_qty or qty_to_fill,
                    qty_to_fill,
                )
                continue
            remaining = qty_to_fill
            for line in empty_lines:
                line_demand = line.product_uom_qty
                if float_is_zero(
                        line_demand, precision_rounding=line.product_uom_id.rounding):
                    line_demand = remaining
                line.qty_done = min(line_demand, remaining)
                remaining -= line.qty_done
                if float_is_zero(remaining, precision_rounding=rounding):
                    break

    def _validate_done_lines_have_lots(self, no_quantities_done):
        """Same lot check as standard button_validate for lines with qty_done."""
        picking_type = self.picking_type_id
        if not (picking_type.use_create_lots or picking_type.use_existing_lots):
            return
        if no_quantities_done:
            lines_to_check = self.move_line_ids
        else:
            lines_to_check = self.move_line_ids.filtered(
                lambda line: float_compare(
                    line.qty_done, 0,
                    precision_rounding=line.product_uom_id.rounding,
                ) > 0
            )
        for line in lines_to_check:
            product = line.product_id
            if product and product.tracking != 'none':
                if not line.lot_name and not line.lot_id:
                    raise UserError(_(
                        'You need to supply a Lot/Serial number for product %s.'
                    ) % product.display_name)

    def _try_open_manual_untracked_fill_wizard(self):
        """Offer to auto-fill untracked products on mixed tracked/untracked pickings."""
        self.ensure_one()
        if self.env.context.get('skip_manual_untracked_fill'):
            return False
        if not self.move_lines and not self.move_line_ids:
            return False

        precision_digits = self.env['decimal.precision'].precision_get(
            'Product Unit of Measure')
        active_lines = self.move_line_ids.filtered(
            lambda ml: ml.state not in ('done', 'cancel'))
        no_quantities_done = all(
            float_is_zero(ml.qty_done, precision_digits=precision_digits)
            for ml in active_lines
        )
        if no_quantities_done:
            return False
        if not self._manual_untracked_moves_fully_undone():
            return False

        self._validate_done_lines_have_lots(no_quantities_done)
        return self._action_open_manual_untracked_fill_wizard()

    def _action_open_manual_untracked_fill_wizard(self):
        self.ensure_one()
        wiz = self.env['stock.manual.untracked.transfer'].create({
            'pick_ids': [(4, self.id)],
        })
        view = self.env.ref(
            'stock_barcode_manual_serial.view_manual_untracked_transfer')
        return {
            'name': _('Apply Non-Tracked Products?'),
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'stock.manual.untracked.transfer',
            'views': [(view.id, 'form')],
            'view_id': view.id,
            'target': 'new',
            'res_id': wiz.id,
            'context': self.env.context,
        }

    def button_validate(self):
        self.ensure_one()
        wizard_action = self._try_open_manual_untracked_fill_wizard()
        if wizard_action:
            return wizard_action
        self._check_partial_package_scans_raise()
        return super(StockPicking, self).button_validate()

    def action_done(self):
        res = super(StockPicking, self).action_done()
        self.filtered('manual_barcode_package_id')._clear_manual_package_scan_tracking()
        return res

    def action_assign(self):
        manual_pickings = self.filtered(lambda p: p._is_manual_serial_scan_picking())
        res = super(StockPicking, self).action_assign()
        if manual_pickings:
            manual_pickings._prepare_manual_barcode_scan()
        for picking in self:
            for move in picking.move_lines.filtered(
                lambda m: m.picking_type_id.code == 'incoming'
                and m.product_id.tracking == 'serial'
                and m.state not in ('done', 'cancel')
            ):
                picking._remove_incoming_serial_bulk_qty_done_lines(move)
        return res

    def get_barcode_view_state(self):
        """Expose serial assignment mode and manual-mode scan lines to the barcode UI."""
        if not self.env.context.get('manual_barcode_skip_reconcile'):
            manual_pickings = self.filtered(lambda p: p._is_manual_serial_scan_picking())
            if manual_pickings:
                manual_pickings._reconcile_manual_scan_placeholder_lines()
            else:
                self._ensure_manual_scan_placeholder_lines()
        pickings = super(StockPicking, self).get_barcode_view_state()
        for picking_data, picking in zip(pickings, self):
            picking_type = picking.picking_type_id
            picking_data['serial_assignment_mode'] = picking_type.serial_assignment_mode
            picking_data['manual_serial_scan'] = picking._is_manual_serial_scan_picking()
            picking_data['show_reserved'] = picking_type.show_reserved
            picking_data['barcode_move_line_field'] = picking._barcode_move_line_field()
            if picking.manual_barcode_package_id:
                picking_data['manual_barcode_package_id'] = [
                    picking.manual_barcode_package_id.id,
                    picking.manual_barcode_package_id.display_name,
                ]
            else:
                picking_data['manual_barcode_package_id'] = False
            picking_data['manual_barcode_package_serial_count'] = (
                picking.manual_barcode_package_serial_count
            )
            if picking._barcode_use_nosuggest_lines():
                barcode_lines = picking._get_manual_barcode_move_lines()
                picking_data['move_line_ids'] = picking._format_barcode_move_lines(barcode_lines)
        return pickings
