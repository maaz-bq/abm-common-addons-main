# -*- coding: utf-8 -*-

import json

from odoo import api, fields, models, _


class WarrantyPushLog(models.Model):
    _name = 'warranty.push.log'
    _description = 'Warranty HRMS Push Log'
    _order = 'create_date desc, id desc'

    name = fields.Char(string='Reference', required=True, copy=False, default='/')
    event_type = fields.Selection(
        selection=[
            ('delivery', 'Delivery Push'),
            ('return', 'Return Cancel'),
        ],
        string='Event Type',
        required=True,
    )
    state = fields.Selection(
        selection=[
            ('pending', 'Pending'),
            ('success', 'Success'),
            ('failed', 'Failed'),
            ('skipped', 'Skipped'),
        ],
        string='Status',
        default='pending',
        required=True,
    )
    picking_id = fields.Many2one('stock.picking', string='Picking', ondelete='set null')
    lot_id = fields.Many2one('stock.production.lot', string='Product Serial/Lot', ondelete='set null')
    product_id = fields.Many2one('product.product', string='Product', ondelete='set null')
    partner_id = fields.Many2one(
        'res.partner',
        string='Delivered To',
        ondelete='set null',
        help='Same as Delivered To (legacy column).',
    )
    sold_by_id = fields.Many2one(
        'res.partner',
        string='Sold By',
        ondelete='set null',
    )
    delivered_to_id = fields.Many2one(
        'res.partner',
        string='Delivered To',
        ondelete='set null',
    )
    sold_by_customer_type = fields.Char(
        string='Sold By Type',
        compute='_compute_customer_types',
        store=True,
    )
    delivered_to_customer_type = fields.Char(
        string='Delivered To Type',
        compute='_compute_customer_types',
        store=True,
    )
    policy_id = fields.Many2one('warranty.policy', string='Warranty Policy', ondelete='set null')
    intercompany = fields.Boolean(string='Intercompany Delivery')
    origin_erp = fields.Char(string='Origin ERP', readonly=True)
    warranty_provider = fields.Char(string='Warranty Provider', readonly=True)
    delivering_erp = fields.Char(
        string='Delivering ERP',
        readonly=True,
        help='ERP instance that validated this picking.',
    )
    product_serial = fields.Char(string='Product Serial')
    payload = fields.Text(string='Request Payload')
    response = fields.Text(string='Response')
    error_message = fields.Text(string='Error')
    hrms_reference = fields.Char(string='HRMS Reference')
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        required=True,
    )

    @api.model
    def create(self, vals):
        if vals.get('name', '/') == '/':
            vals['name'] = self.env['ir.sequence'].next_by_code('warranty.push.log') or '/'
        return super(WarrantyPushLog, self).create(vals)

    @api.depends('sold_by_id', 'delivered_to_id')
    def _compute_customer_types(self):
        Partner = self.env['res.partner']
        has_type = 'mobile_customer_type' in Partner._fields
        for rec in self:
            sold = rec.sold_by_id
            delivered = rec.delivered_to_id
            rec.sold_by_customer_type = (
                sold.mobile_customer_type if has_type and sold else False
            )
            rec.delivered_to_customer_type = (
                delivered.mobile_customer_type if has_type and delivered else False
            )

    def action_retry_push(self):
        service = self.env['warranty.hrms.service']
        groups = {}
        for log in self:
            if log.state not in ('failed', 'skipped'):
                continue
            if not log.picking_id:
                continue
            key = (log.picking_id.id, log.event_type)
            groups.setdefault(key, log.picking_id)
        for (picking_id, event_type), picking in groups.items():
            service.retry_picking_push(picking, event_type)

    def name_get(self):
        result = []
        for rec in self:
            label = rec.name
            if rec.product_serial:
                label = '%s (%s)' % (rec.name, rec.product_serial)
            result.append((rec.id, label))
        return result

    def set_payload_json(self, payload_dict):
        self.ensure_one()
        self.payload = json.dumps(payload_dict, indent=2, default=str)
