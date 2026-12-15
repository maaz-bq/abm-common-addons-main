# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError

ICP_HRMS_ENABLED = 'warranty_service.hrms_enabled'


class WarrantyConfig(models.Model):
    _name = 'warranty.config'
    _description = 'Warranty Service Configuration'
    _rec_name = 'name'

    name = fields.Char(
        string='Name',
        default='Warranty Service',
        required=True,
        readonly=True,
    )
    hrms_enabled = fields.Boolean(
        string='Enable HRMS Warranty Push',
        compute='_compute_hrms_enabled',
        inverse='_inverse_hrms_enabled',
        help='Push warranty delivery and return events to HRMS through S2S Peer. '
             'Configure outbound peer HRMS under Settings → S2S Peer.',
    )

    @api.model
    def _get_singleton(self):
        config = self.search([], limit=1)
        if not config:
            config = self.create({'name': 'Warranty Service'})
        return config

    @api.model
    def create(self, vals):
        if self.search_count([]):
            raise UserError(_('Only one warranty configuration record is allowed.'))
        return super(WarrantyConfig, self).create(vals)

    def unlink(self):
        raise UserError(_('Warranty configuration cannot be deleted.'))

    @api.depends()
    def _compute_hrms_enabled(self):
        enabled = (
            self.env['ir.config_parameter'].sudo().get_param(ICP_HRMS_ENABLED) == 'True'
        )
        for record in self:
            record.hrms_enabled = enabled

    def _inverse_hrms_enabled(self):
        icp = self.env['ir.config_parameter'].sudo()
        for record in self:
            icp.set_param(ICP_HRMS_ENABLED, record.hrms_enabled and 'True' or 'False')
