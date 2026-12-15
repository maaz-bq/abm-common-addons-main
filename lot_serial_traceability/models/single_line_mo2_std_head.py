# -*- coding: utf-8 -*-
# Extends Material Conversion Standard (single.line.mo2.std.head) with code (MCS), body part, search by code.

from odoo import _, api, fields, models


class SingleLineMo2StdHead(models.Model):
    _inherit = 'single.line.mo2.std.head'

    is_assembled_conversion = fields.Boolean(
        string='Assembled Conversion',
        default=False,
        help='Enable when this conversion standard requires selecting QC-checked assemblies during Material Conversion.',
    )

    code = fields.Char(
        'Serial Number',
        required=True,
        readonly=True,
        copy=False,
        default=lambda self: _('New'),
    )
    body_part_rm_line_id = fields.Many2one(
        'single.line.mo2.std.rm.line',
        string='Body Part',
        domain="[('head_id', '=', id)]",
        help='Which raw material line is the body part (serial used to identify the assembly).',
    )

    _MCS_SEQUENCE_BY_SHORT_CODE = {
        'GDL': 'slmo.material.conversion.standard.gdl',
        'AEL': 'slmo.material.conversion.standard.ael',
        'WBL': 'slmo.material.conversion.standard.wbl',
    }

    @api.model
    def create(self, vals):
        if vals.get('code', _('New')) == _('New'):
            short = (getattr(self.env.company, 'short_code', None) or '') if self.env.company else ''
            seq_code = self._MCS_SEQUENCE_BY_SHORT_CODE.get(short, 'slmo.material.conversion.standard.gdl')
            vals['code'] = self.env['ir.sequence'].next_by_code(seq_code) or _('New')
        return super(SingleLineMo2StdHead, self).create(vals)

    def _sync_track_in_assembly(self):
        """When product tracking changes, set track_in_assembly on rm_line_ids:
        True if product.tracking in ('serial', 'lot'), else False.
        Called from product.product write when tracking is updated.
        """
        for head in self:
            for line in head.rm_line_ids:
                if line.product_id:
                    line.track_in_assembly = line.product_id.tracking in ('serial', 'lot')
                else:
                    line.track_in_assembly = False

    @api.model
    def _sync_track_in_assembly_for_products(self, product_ids):
        """Sync track_in_assembly for heads that have rm_line_ids with product_id in product_ids."""
        heads = self.search([('rm_line_ids.product_id', 'in', product_ids)])
        heads._sync_track_in_assembly()

    @api.model
    def name_search(self, name='', args=None, operator='ilike', limit=100):
        args = args or []
        if name:
            domain = ['|', ('code', operator, name), ('product_id', operator, name)] + args
            recs = self.search(domain, limit=limit)
            if recs:
                return recs.name_get()
        return super(SingleLineMo2StdHead, self).name_search(name=name, args=args, operator=operator, limit=limit)
