import time

from odoo import api, exceptions, fields, models, _
from odoo.exceptions import UserError
import base64
import datetime, time


class CustomerTypeChangeWizard(models.TransientModel):
    _name = "customer.partner.code.change"
    _description = "Customer Partner Code Change"

    customer_id = fields.Many2one('res.partner', string="Customer", required=True)
    prev_mobile_customer_type = fields.Selection([
        ('retail', 'Retail Customer'),
        ('distributor', 'Distributor/Reseller'),
        ('corporate', 'Corporate Customer'),
        ('vendor', 'Vendor/Supplier'),
        ('special', 'Special Discount'),
        ('e_commerce', 'E-Commerce'),
        ('service', 'Service'),
        ('plumber', 'Plumber'),
        ('influencer', 'Influencer'),
        ('employee', 'Employee')], string='Previous Type',
        required=True)
    prev_partner_code = fields.Char(string='Previous partner Code')
    new_partner_code = fields.Char(string='New partner Code')
    new_mobile_customer_type = fields.Selection([
        ('retail', 'Retail Customer'),
        ('distributor', 'Distributor/Reseller'),
        ('corporate', 'Corporate Customer'),
        ('vendor', 'Vendor/Supplier'),
        ('special', 'Special Discount'),
        ('e_commerce', 'E-Commerce'),
        ('service', 'Service'),
        ('plumber', 'Plumber'),
        ('influencer', 'Influencer'),
        ('employee', 'Employee')], string='New Type',
        required=True)

    @api.onchange('customer_id')
    def onchange_customer(self):
        if self.customer_id:
            prev_code = self.env['res.partner'].search([('id', '=', self.customer_id.id)])
            self.prev_mobile_customer_type = prev_code.mobile_customer_type
            self.prev_partner_code = prev_code.partner_code

    def change_partner_code(self):
        for rec in self:
            if not rec.customer_id:
                continue
            customer = rec.customer_id
            customer.with_context(skip_partner_code_autogenerate=True).write({
                'mobile_customer_type': rec.new_mobile_customer_type,
            })
            customer._update_customer_supplier_rank()
            if not customer._assign_unique_partner_code(
                rec.new_mobile_customer_type, force=True
            ):
                raise UserError(
                    _('Cannot generate partner code for type "%s".')
                    % rec.new_mobile_customer_type
                )
