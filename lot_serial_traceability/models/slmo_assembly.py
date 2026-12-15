# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
"""
Assembly record linked to Conversion Standard (single.line.mo2.std.head).
User scans/enters body + raw serials; when Material Conversion is done, FG serial is assigned.
"""

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class SlmoAssembly(models.Model):
    _name = 'single.line.mo2.assembly'
    _description = 'Assembly (Conversion Standard + Serials)'
    _order = 'id desc'
    _rec_name = 'display_name'

    _ASM_SEQUENCE_BY_SHORT_CODE = {
        'GDL': 'slmo.assembly.code.gdl',
        'AEL': 'slmo.assembly.code.ael',
        'WBL': 'slmo.assembly.code.wbl',
    }

    code = fields.Char(
        'Assembly Code',
        readonly=True,
        copy=False,
        index=True,
    )
    std_head_id = fields.Many2one(
        'single.line.mo2.std.head', 'Conversion Standard',
        required=True, ondelete='restrict',
        domain=[('state', '=', 'done')])
    product_id = fields.Many2one(
        'product.product', 'Finish Product',
        related='std_head_id.product_id', store=True, readonly=True)
    body_lot_id = fields.Many2one(
        'stock.production.lot', 'Body Serial/Lot',
        ondelete='set null',
        help='Primary body component serial (one of the raw materials).')
    raw_serial_line_ids = fields.One2many(
        'single.line.mo2.assembly.raw', 'assembly_id', 'Raw Material Serials',
        copy=False)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('assembled', 'Assembled'),
        ('qc_checked', 'QC Checked'),
        ('produced', 'Produced'),
    ], string='State', default='draft', required=True)
    finished_lot_id = fields.Many2one(
        'stock.production.lot', 'Finished Good Serial/Lot',
        ondelete='set null',
        help='Set when produced via Material Conversion.')
    raw_serial_lot_ids = fields.Many2many(
        'stock.production.lot',
        relation='slmo_assembly_raw_serial_lot_rel',
        column1='assembly_id',
        column2='lot_id',
        string='Raw Serial Lots',
        compute='_compute_raw_serial_lot_ids',
        store=True,
        help='Lots/serials from raw material lines, for search.')
    company_id = fields.Many2one(
        'res.company', default=lambda self: self.env.company, required=True)

    display_name = fields.Char(compute='_compute_display_name', store=True)

    @api.depends('raw_serial_line_ids', 'raw_serial_line_ids.lot_id')
    def _compute_raw_serial_lot_ids(self):
        for rec in self:
            rec.raw_serial_lot_ids = rec.raw_serial_line_ids.mapped('lot_id')

    @api.model
    def _set_used_in_assembly(self, lot_ids, value=True):
        """Batch toggle used_in_assembly on lots."""
        lot_ids = [lid for lid in set(lot_ids or []) if lid]
        if not lot_ids:
            return
        lots = self.env['stock.production.lot'].browse(lot_ids)
        if lots:
            lots.write({'used_in_assembly': value})

    @api.model
    def _lots_still_used_in_assembly(self, lot_ids):
        """Return set of lot_ids that are still referenced by any assembly/raw line."""
        lot_ids = set(lot_ids or [])
        if not lot_ids:
            return set()
        assemblies = self.search([
            '|', '|',
            ('body_lot_id', 'in', list(lot_ids)),
            ('finished_lot_id', 'in', list(lot_ids)),
            ('raw_serial_line_ids.lot_id', 'in', list(lot_ids)),
        ])
        used = set()
        for asm in assemblies:
            if asm.body_lot_id:
                used.add(asm.body_lot_id.id)
            if asm.finished_lot_id:
                used.add(asm.finished_lot_id.id)
            used.update(asm.raw_serial_line_ids.mapped('lot_id').ids)
        return used & lot_ids

    @api.model
    def create(self, vals):
        if not vals.get('code') and vals.get('std_head_id'):
            std = self.env['single.line.mo2.std.head'].browse(vals['std_head_id'])
            std_code = std.code or 'MCS000000'
            short = (getattr(self.env.company, 'short_code', None) or '') if self.env.company else ''
            seq_code = self._ASM_SEQUENCE_BY_SHORT_CODE.get(short, 'slmo.assembly.code.gdl')
            asm_part = self.env['ir.sequence'].next_by_code(seq_code) or 'ASM00000001'
            vals['code'] = '%s/%s' % (std_code, asm_part)
        elif not vals.get('code'):
            vals['code'] = 'ASM/%s' % (self.env['ir.sequence'].next_by_code('slmo.assembly.code.gdl') or '00000001')
        assembly = super(SlmoAssembly, self).create(vals)
        lot_ids = set()
        if assembly.body_lot_id:
            lot_ids.add(assembly.body_lot_id.id)
        if assembly.finished_lot_id:
            lot_ids.add(assembly.finished_lot_id.id)
        lot_ids.update(assembly.raw_serial_line_ids.mapped('lot_id').ids)
        if lot_ids:
            self._set_used_in_assembly(lot_ids, True)
        return assembly

    @api.depends('std_head_id', 'body_lot_id', 'finished_lot_id', 'state')
    def _compute_display_name(self):
        for r in self:
            parts = []
            if r.std_head_id:
                parts.append(r.std_head_id.product_id.display_name or '')
            if r.body_lot_id:
                parts.append('[' + r.body_lot_id.name + ']')
            if r.finished_lot_id:
                parts.append('FG:' + r.finished_lot_id.name)
            if r.state:
                parts.append('(' + r.state + ')')
            r.display_name = ' '.join(parts) or 'Assembly'

    def _get_expected_rm_products(self):
        """Expected raw material products and qty from conversion standard."""
        self.ensure_one()
        return [(line.product_id, line.qty) for line in self.std_head_id.rm_line_ids]

    def action_done_assembly(self):
        """Validate component serials match BoM and set state to assembled."""
        for rec in self:
            if rec.state != 'draft':
                continue
            expected = rec._get_expected_rm_products()
            from collections import defaultdict
            entered = defaultdict(lambda: 0)
            for line in rec.raw_serial_line_ids:
                if line.lot_id and line.product_id:
                    entered[line.product_id.id] += 1
            for product, qty in expected:
                if product.tracking in ('lot', 'serial'):
                    if entered.get(product.id, 0) != int(qty):
                        raise ValidationError(_(
                            'Product "%s": expected %s serial(s)/lot(s) from conversion standard, got %s.'
                        ) % (product.display_name, int(qty), entered.get(product.id, 0)))
            rec.state = 'assembled'

    def action_qc_checked(self):
        """Open wizard to enter finished product serial number, then set state to qc_checked."""
        self.ensure_one()
        if self.state != 'assembled':
            raise UserError(_('Only assembled units can be set to QC Checked.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('QC Checked - Enter Serial'),
            'res_model': 'slmo.assembly.qc.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_assembly_id': self.id},
        }

    def action_material_conversion(self):
        """
        Create a draft Material Conversion (single.line.mo2.head) from selected
        QC-checked assemblies. Only assemblies in state 'qc_checked' are used;
        others are discarded and a warning is shown. Sets assembly_ids and
        fg_line_ids (grouped by product_id with qty = count per product).
        Returns an action to open the new head form.
        """
        qc_checked = self.filtered(lambda a: a.state == 'qc_checked')
        discarded = self - qc_checked
        if discarded:
            names = ', '.join(discarded.mapped('code') or discarded.mapped('display_name'))
            raise UserError(_(
                'The following assemblies were discarded (only QC Checked assemblies are used): %s'
            ) % names)
        if not qc_checked:
            raise UserError(_(
                'No assemblies in QC Checked state selected. Select at least one assembly with state QC Checked.'
            ))
        warehouse = self.env['stock.warehouse'].search(
            [('company_id', '=', self.env.company.id)], limit=1
        )
        location_id = warehouse.lot_stock_id if warehouse else False
        if not location_id:
            raise UserError(_('No stock location found for the current company.'))
        head_vals = {
            'state': 'draft',
            'date': fields.Date.context_today(self),
            'location_id': location_id.id,
            'assembly_ids': [(6, 0, qc_checked.ids)],
        }
        head = self.env['single.line.mo2.head'].create(head_vals)
        fg_line_obj = self.env['single.line.mo.fg.line']
        for product in qc_checked.mapped('product_id'):
            assemblies_for_product = qc_checked.filtered(lambda a: a.product_id == product)
            qty = len(assemblies_for_product)
            std_head = assemblies_for_product[0].std_head_id
            fg_line_obj.create({
                'head_id': head.id,
                'product_id': product.id,
                'std_head_id': std_head.id,
                'qty': qty,
            })
        return {
            'type': 'ir.actions.act_window',
            'name': _('Material Conversion'),
            'res_model': 'single.line.mo2.head',
            'res_id': head.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def write(self, vals):
        lots_to_check_clear = set()
        if 'body_lot_id' in vals and not vals.get('body_lot_id'):
            lots_to_check_clear.update(self.mapped('body_lot_id').ids)
        if 'finished_lot_id' in vals and not vals.get('finished_lot_id'):
            lots_to_check_clear.update(self.mapped('finished_lot_id').ids)
        res = super(SlmoAssembly, self).write(vals)
        # Set True for any lots now linked to these assemblies (body, finished, raw)
        lots_to_set_true = set()
        if any(k in vals for k in ('body_lot_id', 'finished_lot_id')):
            for rec in self:
                if rec.body_lot_id:
                    lots_to_set_true.add(rec.body_lot_id.id)
                if rec.finished_lot_id:
                    lots_to_set_true.add(rec.finished_lot_id.id)
        if lots_to_set_true:
            self._set_used_in_assembly(lots_to_set_true, True)
        # Clear flag for lots no longer used anywhere
        if lots_to_check_clear:
            still_used = self._lots_still_used_in_assembly(lots_to_check_clear)
            to_clear = lots_to_check_clear - still_used
            if to_clear:
                self._set_used_in_assembly(to_clear, False)
        return res

    def unlink(self):
        lot_ids = set(self.mapped('body_lot_id').ids)
        lot_ids.update(self.mapped('finished_lot_id').ids)
        lot_ids.update(self.mapped('raw_serial_line_ids.lot_id').ids)
        res = super(SlmoAssembly, self).unlink()
        if lot_ids:
            still_used = self._lots_still_used_in_assembly(lot_ids)
            to_clear = lot_ids - still_used
            if to_clear:
                self._set_used_in_assembly(to_clear, False)
        return res


class SlmoAssemblyRaw(models.Model):
    _name = 'single.line.mo2.assembly.raw'
    _description = 'Assembly Raw Serial Line'

    assembly_id = fields.Many2one(
        'single.line.mo2.assembly', required=True, ondelete='cascade')
    product_id = fields.Many2one(
        'product.product', 'Raw Material', required=True)
    lot_id = fields.Many2one(
        'stock.production.lot', 'Lot/Serial',
        domain="[('product_id', '=', product_id)]")
    tracking = fields.Boolean('Tracking', default=False)

    @api.model
    def create(self, vals):
        line = super(SlmoAssemblyRaw, self).create(vals)
        if line.lot_id:
            self.env['single.line.mo2.assembly']._set_used_in_assembly({line.lot_id.id}, True)
        return line

    def write(self, vals):
        old_lot_ids = set()
        if 'lot_id' in vals:
            old_lot_ids.update(self.mapped('lot_id').ids)
        res = super(SlmoAssemblyRaw, self).write(vals)
        if 'lot_id' in vals:
            new_lot_ids = set(self.mapped('lot_id').ids)
            # Newly linked lots
            to_set_true = new_lot_ids - old_lot_ids
            if to_set_true:
                self.env['single.line.mo2.assembly']._set_used_in_assembly(to_set_true, True)
            # Lots potentially released
            candidates_clear = old_lot_ids - new_lot_ids
            if candidates_clear:
                still_used = self.env['single.line.mo2.assembly']._lots_still_used_in_assembly(candidates_clear)
                to_clear = candidates_clear - still_used
                if to_clear:
                    self.env['single.line.mo2.assembly']._set_used_in_assembly(to_clear, False)
        return res

    def unlink(self):
        lot_ids = set(self.mapped('lot_id').ids)
        res = super(SlmoAssemblyRaw, self).unlink()
        if lot_ids:
            still_used = self.env['single.line.mo2.assembly']._lots_still_used_in_assembly(lot_ids)
            to_clear = lot_ids - still_used
            if to_clear:
                self.env['single.line.mo2.assembly']._set_used_in_assembly(to_clear, False)
        return res
