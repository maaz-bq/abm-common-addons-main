# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from re import findall as regex_findall, split as regex_split

from odoo import _, models
from odoo.exceptions import UserError
from odoo.tools.float_utils import float_compare


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _lot_serial_traceability_relevant_move_lines(self):
        self.ensure_one()
        if self.picking_type_id.show_reserved:
            return self.move_line_ids
        return self.move_line_nosuggest_ids

    def _lot_serial_traceability_is_existing_serial_source(self):
        """True when stock already carries lots/serials (transfers, deliveries)."""
        self.ensure_one()
        source_usage = self.location_id.usage if self.location_id else False
        return source_usage not in ('supplier', 'production', 'inventory')

    def _lot_serial_traceability_counter_from_name(self, name, prefix, suffix):
        """Return numeric segment between prefix and suffix if it is all digits."""
        if not name or not name.startswith(prefix):
            return None
        rest = name[len(prefix):]
        if suffix:
            if not rest.endswith(suffix):
                return None
            rest = rest[: len(rest) - len(suffix)]
        if not rest or not rest.isdigit():
            return None
        return int(rest)

    def _lot_serial_traceability_max_counter_on_lines(self, move_lines, prefix, suffix):
        """Highest numeric suffix among lot names on move lines (same layout as next_serial)."""
        max_counter = None
        for ml in move_lines:
            lot_name = ml.lot_name or (ml.lot_id.name if ml.lot_id else None)
            counter = self._lot_serial_traceability_counter_from_name(lot_name, prefix, suffix)
            if counter is None:
                continue
            max_counter = counter if max_counter is None else max(max_counter, counter)
        return max_counter

    def _use_custom_serial_reservation(self, location_id, lot_id):
        """Hook for stock_barcode_manual_serial to disable auto-reserve in manual scan mode."""
        self.ensure_one()
        return (
            self.product_id.tracking == 'serial'
            and not lot_id
            and location_id
            and location_id.usage in ('internal', 'transit')
        )

    def _should_sync_source_to_sale_shop(self):
        """Match delivery source to SO shop; never rewrite customer/supplier return paths."""
        self.ensure_one()
        if self.origin_returned_move_id:
            return False
        if self.location_id.usage in ('customer', 'supplier'):
            return False
        return True

    def _action_assign(self):
        """Ensure move source location matches SO shop before reservation."""
        moves_to_sync = self.filtered(
            lambda m: m._should_sync_source_to_sale_shop()
            and m.sale_line_id
            and m.sale_line_id.order_id
            and hasattr(m.sale_line_id.order_id, 'shop_id')
            and m.sale_line_id.order_id.shop_id
            and m.location_id != m.sale_line_id.order_id.shop_id
        )
        for move in moves_to_sync:
            shop_location = move.sale_line_id.order_id.shop_id
            move.write({'location_id': shop_location.id})
            if move.picking_id and move.picking_id.location_id != shop_location:
                move.picking_id.write({'location_id': shop_location.id})
            if move.move_line_ids:
                move.move_line_ids.write({'location_id': shop_location.id})
        return super(StockMove, self)._action_assign()

    def _update_reserved_quantity(self, need, available_quantity, location_id, lot_id=None, package_id=None, owner_id=None, strict=True):
        """Reserve serials from move source, with deterministic lot fallback (auto mode only)."""
        self.ensure_one()
        if not self._use_custom_serial_reservation(location_id, lot_id):
            return super(StockMove, self)._update_reserved_quantity(
                need,
                available_quantity,
                location_id,
                lot_id=lot_id,
                package_id=package_id,
                owner_id=owner_id,
                strict=strict,
            )

        taken_quantity = super(StockMove, self)._update_reserved_quantity(
            need,
            available_quantity,
            location_id,
            lot_id=lot_id,
            package_id=package_id,
            owner_id=owner_id,
            strict=True,
        )
        if taken_quantity:
            return taken_quantity

        remaining_need = need
        taken_quantity = 0.0
        quant_domain = [
            ('product_id', '=', self.product_id.id),
            ('location_id', '=', self.location_id.id),
            ('lot_id', '!=', False),
        ]
        if package_id:
            quant_domain.append(('package_id', '=', package_id.id))
        if owner_id:
            quant_domain.append(('owner_id', '=', owner_id.id))
        quants = self.env['stock.quant'].search(quant_domain, order='in_date,id')
        for quant in quants:
            if remaining_need <= 0:
                break
            quant_available = quant.quantity - quant.reserved_quantity
            if quant_available <= 0:
                continue
            reserved_on_lot = super(StockMove, self)._update_reserved_quantity(
                remaining_need,
                quant_available,
                location_id,
                lot_id=quant.lot_id,
                package_id=quant.package_id if package_id else package_id,
                owner_id=quant.owner_id if owner_id else owner_id,
                strict=True,
            )
            if reserved_on_lot <= 0:
                continue
            taken_quantity += reserved_on_lot
            remaining_need -= reserved_on_lot
        return taken_quantity

    def _generate_serial_numbers(self, next_serial_count=False):
        """Assign or generate serials depending on move type and operation mode."""
        self.ensure_one()
        if self._lot_serial_traceability_is_existing_serial_source():
            return self._lot_serial_traceability_assign_existing_serials(next_serial_count)
        return self._lot_serial_traceability_generate_new_serials(next_serial_count)

    def _lot_serial_traceability_assign_existing_serials(self, next_serial_count=False):
        """Fill move lines from serials available in the source location (auto mode)."""
        self.ensure_one()

        if not next_serial_count:
            next_serial_count = self.next_serial_count
        target_total = int(next_serial_count or 0)
        if target_total <= 0:
            return True

        relevant_mls = self._lot_serial_traceability_relevant_move_lines()
        filled_lines = relevant_mls.filtered(lambda ml: ml.lot_id or ml.lot_name)
        to_create = target_total - len(filled_lines)
        if to_create <= 0:
            return True

        used_lot_ids = set(filled_lines.mapped('lot_id').ids)
        rounding = self.product_id.uom_id.rounding
        quants = self.env['stock.quant'].search([
            ('product_id', '=', self.product_id.id),
            ('location_id', '=', self.location_id.id),
            ('lot_id', '!=', False),
        ], order='in_date, id')

        lot_ids = []
        for quant in quants:
            if len(lot_ids) >= to_create:
                break
            if quant.lot_id.id in used_lot_ids:
                continue
            available = quant.quantity - quant.reserved_quantity
            if float_compare(available, 0.0, precision_rounding=rounding) > 0:
                lot_ids.append(quant.lot_id.id)
                used_lot_ids.add(quant.lot_id.id)

        if not lot_ids:
            return True

        move_lines_commands = self._lot_serial_traceability_existing_serial_commands(lot_ids)
        field = 'move_line_ids' if self.picking_type_id.show_reserved else 'move_line_nosuggest_ids'
        self.write({field: move_lines_commands})
        return True

    def _lot_serial_traceability_existing_serial_commands(self, lot_ids):
        """Build write/create commands assigning each existing lot_id to a move line."""
        self.ensure_one()
        if self.picking_type_id.show_reserved:
            free_lines = self.move_line_ids.filtered(lambda ml: not ml.lot_id and not ml.lot_name)
        else:
            free_lines = self.move_line_nosuggest_ids.filtered(lambda ml: not ml.lot_id and not ml.lot_name)

        location_dest = self.location_dest_id._get_putaway_strategy(self.product_id)
        base_vals = {
            'picking_id': self.picking_id.id,
            'location_dest_id': location_dest.id or self.location_dest_id.id,
            'location_id': self.location_id.id,
            'product_id': self.product_id.id,
            'product_uom_id': self.product_id.uom_id.id,
            'qty_done': 1,
        }

        commands = []
        for lot_id in lot_ids:
            if free_lines:
                commands.append((1, free_lines[0].id, {'lot_id': lot_id, 'qty_done': 1}))
                free_lines = free_lines[1:]
            else:
                commands.append((0, 0, dict(base_vals, lot_id=lot_id)))
        return commands

    def _lot_serial_traceability_generate_new_serials(self, next_serial_count=False):
        """Generate serials, skipping existing lots for same product/company (optimized).

        Used for incoming/manufacturing moves where new serial names are expected.
        """
        self.ensure_one()

        if not next_serial_count:
            next_serial_count = self.next_serial_count

        caught_initial_number = regex_findall(r"\d+", self.next_serial or '')
        if not caught_initial_number:
            raise UserError(_('The serial number must contain at least one digit.'))

        initial_number_str = caught_initial_number[-1]
        padding = len(initial_number_str)

        splitted = regex_split(initial_number_str, self.next_serial)
        prefix = initial_number_str.join(splitted[:-1])
        suffix = splitted[-1]

        relevant_mls = self._lot_serial_traceability_relevant_move_lines()
        existing_serial_lines = relevant_mls.filtered(lambda ml: ml.lot_name or ml.lot_id)
        target_total = int(next_serial_count)
        already = len(existing_serial_lines)
        to_create = target_total - already
        if to_create <= 0:
            return True

        max_on_lines = self._lot_serial_traceability_max_counter_on_lines(
            existing_serial_lines, prefix, suffix
        )
        base_counter = int(initial_number_str)
        if max_on_lines is not None:
            current = max(base_counter, max_on_lines + 1)
        else:
            current = base_counter

        Lot = self.env['stock.production.lot']

        existing_lots = set(Lot.search([
            ('product_id', '=', self.product_id.id),
            ('company_id', 'in', [self.company_id.id, False]),
        ]).mapped('name'))

        lot_names = []
        max_iterations = max(to_create * 200, 200)
        iterations = 0

        while len(lot_names) < to_create:
            iterations += 1

            if iterations > max_iterations:
                raise UserError(_(
                    'Unable to generate %s unique serial(s) from "%s" without conflicts. '
                    'Please change the next serial number.'
                ) % (to_create, self.next_serial))

            candidate = '%s%s%s' % (
                prefix,
                str(current).zfill(padding),
                suffix
            )
            current += 1

            if candidate in existing_lots:
                continue

            lot_names.append(candidate)
            existing_lots.add(candidate)

        move_lines_commands = self._generate_serial_move_line_commands(lot_names)
        self.write({'move_line_ids': move_lines_commands})

        return True
