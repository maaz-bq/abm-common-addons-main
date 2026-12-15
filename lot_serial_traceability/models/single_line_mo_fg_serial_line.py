# -*- coding: utf-8 -*-
# Pre-assigned finished-good serials/lots for non-assembled Material Conversion.

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools.float_utils import float_compare


class SingleLineMoFgSerialLine(models.Model):
    _name = 'single.line.mo.fg.serial.line'
    _description = 'Material Conversion FG Serial Assignment'
    _rec_name = 'lot_id'
    _order = 'id'

    head_id = fields.Many2one(
        'single.line.mo2.head',
        string='Material Conversion',
        required=True,
        ondelete='cascade',
        index=True,
    )
    fg_line_id = fields.Many2one(
        'single.line.mo.fg.line',
        string='Finished Product Line',
        required=True,
        ondelete='cascade',
        index=True,
    )
    product_id = fields.Many2one(
        'product.product',
        related='fg_line_id.product_id',
        store=True,
        readonly=True,
    )
    lot_id = fields.Many2one(
        'stock.production.lot',
        string='Serial/Lot',
        required=True,
        ondelete='restrict',
    )
    qty = fields.Float(
        string='Quantity',
        default=1.0,
        digits='Product Unit of Measure',
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._check_head_allows_serial_edit(vals.get('head_id'))
            self._validate_lot_vals(vals)
        records = super().create(vals_list)
        records._check_qty_rules()
        for rec in records:
            rec.lot_id.sudo().write({'pending_mc_head_id': rec.head_id.id})
        return records

    def write(self, vals):
        if any(k in vals for k in ('head_id', 'fg_line_id', 'lot_id', 'qty')):
            for rec in self:
                self._check_head_allows_serial_edit(rec.head_id.id)
            merged = {}
            for rec in self:
                merged_vals = {
                    'head_id': vals.get('head_id', rec.head_id.id),
                    'fg_line_id': vals.get('fg_line_id', rec.fg_line_id.id),
                    'lot_id': vals.get('lot_id', rec.lot_id.id),
                    'qty': vals.get('qty', rec.qty),
                }
                self._validate_lot_vals(merged_vals, exclude_id=rec.id)
        res = super().write(vals)
        self._check_qty_rules()
        return res

    @api.model
    def _validate_lot_vals(self, vals, exclude_id=None):
        head = self.env['single.line.mo2.head'].browse(vals.get('head_id'))
        lot = self.env['stock.production.lot'].browse(vals.get('lot_id'))
        fg_line = self.env['single.line.mo.fg.line'].browse(vals.get('fg_line_id'))
        if not head or not lot or not fg_line:
            return
        if fg_line.head_id != head:
            raise ValidationError(_('Finished product line does not belong to this conversion.'))
        if (
            not fg_line.std_head_id
            or fg_line.std_head_id.is_assembled_conversion
            or fg_line.product_id.tracking not in ('lot', 'serial')
        ):
            raise ValidationError(_(
                'Serial assignment is only allowed for non-assembled tracked finished products.'
            ))
        if lot.product_id != fg_line.product_id:
            raise ValidationError(_(
                'Serial "%s" does not match finished product "%s".'
            ) % (lot.name, fg_line.product_id.display_name))
        head._check_pregenerated_lot_eligible(lot)
        if exclude_id:
            duplicate = self.search_count([
                ('head_id', '=', head.id),
                ('lot_id', '=', lot.id),
                ('id', '!=', exclude_id),
            ])
            if duplicate:
                raise ValidationError(_(
                    'Serial/lot "%s" is already assigned on this Material Conversion.'
                ) % lot.name)
        else:
            if head.fg_serial_line_ids.filtered(lambda sl: sl.lot_id == lot):
                raise ValidationError(_(
                    'Serial/lot "%s" is already assigned on this Material Conversion.'
                ) % lot.name)

    @api.constrains('head_id', 'fg_line_id', 'qty')
    def _check_fg_line_capacity(self):
        for rec in self:
            if not rec.head_id or not rec.fg_line_id:
                continue
            lines = rec.head_id.fg_serial_line_ids.filtered(
                lambda sl: sl.fg_line_id == rec.fg_line_id
            )
            fg_line = rec.fg_line_id
            required = fg_line.qty or 0
            if fg_line.product_id.tracking == 'serial':
                if len(lines) > int(required):
                    raise ValidationError(_(
                        'Too many serials assigned for "%s" (%s required).'
                    ) % (fg_line.product_id.display_name, int(required)))
            else:
                if sum(lines.mapped('qty')) > required:
                    raise ValidationError(_(
                        'Assigned lot quantity for "%s" exceeds required quantity (%s).'
                    ) % (fg_line.product_id.display_name, required))

    def unlink(self):
        lots_heads = [(rec.lot_id, rec.head_id) for rec in self]
        for rec in self:
            self._check_head_allows_serial_edit(rec.head_id.id)
        res = super().unlink()
        SerialLine = self.env['single.line.mo.fg.serial.line']
        for lot, head in lots_heads:
            if not lot:
                continue
            still_assigned = SerialLine.search_count([
                ('lot_id', '=', lot.id),
                ('head_id', '=', head.id),
            ])
            if not still_assigned and lot.pending_mc_head_id == head:
                lot.sudo().write({'pending_mc_head_id': False})
        return res

    @api.model
    def _check_head_allows_serial_edit(self, head_id):
        if not head_id:
            return
        head = self.env['single.line.mo2.head'].browse(head_id)
        if head.state != 'confirm':
            raise UserError(_(
                'Finished-good serials can only be added or removed while the '
                'Material Conversion is in Confirm state.'
            ))

    @api.constrains('head_id', 'lot_id')
    def _check_unique_lot_per_head(self):
        for rec in self:
            if not rec.head_id or not rec.lot_id:
                continue
            duplicate = self.search_count([
                ('head_id', '=', rec.head_id.id),
                ('lot_id', '=', rec.lot_id.id),
                ('id', '!=', rec.id),
            ])
            if duplicate:
                raise ValidationError(_(
                    'Serial/lot "%s" is already assigned on this Material Conversion.'
                ) % rec.lot_id.name)

    def _check_qty_rules(self):
        for rec in self:
            if rec.qty <= 0:
                raise ValidationError(_('Quantity must be positive.'))
            tracking = rec.product_id.tracking
            if tracking == 'serial' and float_compare(rec.qty, 1.0, precision_digits=6) != 0:
                raise ValidationError(_(
                    'Serial-tracked product "%s" requires quantity 1 per serial line.'
                ) % rec.product_id.display_name)
