# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models


class AssemblyTraceability(models.Model):
    _name = 'assembly.traceability'
    _description = 'Assembly Traceability (Raw to Finished)'
    _order = 'id desc'
    _check_company_auto = True

    state = fields.Selection(
        [('draft', 'Draft'), ('done', 'Done')],
        string='State', default='draft', required=True,
        help='Draft: assembly not yet produced. Done: finished product produced.')
    production_id = fields.Many2one(
        'mrp.production', 'Manufacturing Order',
        ondelete='set null', index=True,
        help='Optional. Set when created from a real MO; leave empty for manual/demo records.')
    body_lot_id = fields.Many2one(
        'stock.production.lot', 'Body Serial/Lot',
        ondelete='set null', check_company=True)
    finished_lot_id = fields.Many2one(
        'stock.production.lot', 'Finished Good Serial/Lot',
        ondelete='set null', check_company=True)
    raw_lot_line_ids = fields.One2many(
        'assembly.traceability.line', 'traceability_id', 'Raw Material Lots/Serials')
    company_id = fields.Many2one(
        'res.company', 'Company',
        default=lambda self: self.env.company, required=True)

    @api.onchange('production_id')
    def _onchange_production_id(self):
        if self.production_id:
            self.company_id = self.production_id.company_id


class AssemblyTraceabilityLine(models.Model):
    _name = 'assembly.traceability.line'
    _description = 'Assembly Traceability Line (Raw Lot)'

    traceability_id = fields.Many2one(
        'assembly.traceability', 'Traceability',
        ondelete='cascade', required=True)
    lot_id = fields.Many2one(
        'stock.production.lot', 'Lot/Serial',
        ondelete='cascade', required=True)
    product_id = fields.Many2one(
        'product.product', related='lot_id.product_id', store=True)
