import hashlib
import uuid
from odoo.addons.helper import validator
from odoo import api, fields, models, _, exceptions
from odoo.osv import expression
from datetime import date


class Customer(models.Model):
    _inherit = 'res.partner'

    # @api.model
    # def _name_search(self, name, args=None, operator='ilike', limit=100, name_get_uid=None):
    #
    #     args = args or []
    #     if operator == 'ilike' and not (name or '').strip():
    #         domain = []
    #     else:
    #         domain = ['|', ('name', operator, name), ('mobile', operator, name), ('type', '=', 'contact')]
    #     rec = self._search(expression.AND([domain, args]), limit=limit, access_rights_uid=name_get_uid)
    #     return models.lazy_name_get(self.browse(rec).with_user(name_get_uid))

    # def _get_customer_type(self):
    #     customer_type = list()
    #
    #     customer_type_obj = self.env['customer.type'].sudo()
    #     customer_type.append(('', ''))
    #
    #     for type in customer_type_obj.search([]):
    #         if "/" in type.name:
    #             type_key = str(type.name).split("/")[0].lower()
    #             customer_type.append((type_key, type.name))
    #         elif " " in type.name:
    #             type_key = str(type.name).split(" ")[0].lower()
    #             customer_type.append((type_key, type.name))
    #         elif "-" in type.name:
    #             type_key = str(type.name).split("-")[0].lower()
    #             customer_type.append((type_key, type.name))
    #
    #     return customer_type

    mobile_customer = fields.Boolean(string='Allow Login through App', default=False, help="Uncheck this button to disable the customer from using app.")
    password = fields.Char(string='Password', readonly=False)
    # """
    # mobile_customer_type = fields.Selection(selection=[
    #         ('retail', 'Retail Customer'),
    #         ('distributor', 'Distributor/Reseller'),
    #         ('corporate', 'Corporate Customer'),
    #         ('vendor', 'Vendor/Supplier'),
    #     ], string='Partner Type', required=True, store=True, index=True)
    # """
    # mobile_customer_type = fields.Selection(selection=_get_customer_type, string='Customer Type')
    division = fields.Char(string='Division')
    district = fields.Char(string='District')
    gdl_zone = fields.Char(string='GDL Zone') 
    # secondary_mobile = fields.Char(string='Secondary Mobile No.')
    assigned_kam = fields.Char(string='Assigned KAM')
    customer_access_token = fields.Char(string='Customer Access Token')
    # date_of_birth = fields.Date(string='Date of Birth')
    service_schedule_count = fields.Integer(compute='_compute_service_schedule_count', string='Sale Order Count')
    registration_time = fields.Datetime(string='Registration Date', readonly=True)
    last_login_time = fields.Datetime(string='Last Login (App)', readonly=True)
    greeting_sms = fields.Boolean( string='Greeting SMS', default=False, readonly=True)

    # @api.onchange('mobile_customer_type')
    # def _onchange_mobile_customer_type(self):
    #
    #     customer_type_obj = self.env['customer.type'].sudo()
    #     pricelist_obj = self.env['product.pricelist'].sudo()
    #
    #     customer_type = customer_type_obj.search([('name', 'ilike', str(self.mobile_customer_type))])
    #
    #     if customer_type:
    #         mapping_line_obj = self.env['customer.pricelist.mapping.line'].sudo()
    #         mapping_line = mapping_line_obj.search([('customer_type', '=', customer_type.id)])
    #         if mapping_line and mapping_line.pricelist:
    #             pricelist = mapping_line.pricelist
    #
    #             self.property_product_pricelist = pricelist.id
    #         else:
    #             self.property_product_pricelist = pricelist_obj.search([('name', '=', 'Default Pricelist- BDT')]).id
    #
    #     else:
    #         self.property_product_pricelist = pricelist_obj.search([('name', '=', 'Default Pricelist- BDT')]).id

    def _compute_service_schedule_count(self):
        # retrieve all children partners and prefetch 'parent_id' on them
        all_partners = self.with_context(active_test=False).search([('id', 'child_of', self.ids)])
        all_partners.read(['parent_id'])

        service_schedule_groups = self.env['service.schedule'].read_group(
            domain=[('customer', 'in', all_partners.ids)],
            fields=['customer'], groupby=['customer']
        )
        partners = self.browse()
        for group in service_schedule_groups:
            partner = self.browse(group['customer'][0])
            while partner:
                if partner in self:
                    partner.service_schedule_count += group['customer_count']
                    partners |= partner
                partner = partner.parent_id
        (self - partners).service_schedule_count = 0
    
    def get_customer_access_token(self):
        return str(uuid.uuid4())

    def hash_password(self, value):

        pass_hash = hashlib.sha512(value.encode('utf-8')).hexdigest()

        return pass_hash

    def action_archive(self):
        res = super(Customer, self).action_archive()
        # cancel upcoming service schedules
        ss_obj = self.env['service.schedule'].search([('customer', '=', self.id), ('service_date', '>', date.today())])
        if ss_obj:
            for rec in ss_obj:
                rec.service_schedule_cancel()
        return res
    
    # def sanitize_number(self, mobile):
    #
    #     # mobile = str('+88') + str(mobile)[-11:]
    #     mobile = str(mobile)[-11:]
    #
    #     return mobile

    # @api.constrains('mobile')
    # def _check_unique_constraint_product(self):
    #     for rec in self:
    #         msg = 'Mobile number "%s"' % rec.mobile
    #         envobj = self.env['res.partner']
    #         conditionlist = [('mobile', '=', rec.mobile)]
    #         validator.check_duplicate_value(rec, envobj, conditionlist, msg)
    #
    # @api.onchange('mobile')
    # def _onchange_check_mobile_number(self):
    #     for rec in self:
    #         if rec.mobile:
    #             if not (rec.mobile.startswith("01") and len(rec.mobile) == 11):
    #                 raise exceptions.ValidationError(
    #                     _('Mobile number is not valid. It should be unique, start with 01, and 11 digits. E.g. 01842647664'))


    # @api.model
    # def create(self, vals):
    #     res = super(Customer, self).create(vals)
    #     if len(vals) <= 2:
    #         raise exceptions.ValidationError(_('Too few information to create a customer'))
    #     for rec in res:
    #         if rec.mobile_customer_type=='vendor':
    #             if rec.supplier_rank in (0, ''):
    #                 rec.customer_rank = 0
    #                 rec.supplier_rank = 1
    #         else:
    #             if rec.customer_rank in (0, ''):
    #                 rec.customer_rank = 1
    #                 rec.supplier_rank = 0
    #     return res
    #
    # def write(self, vals):
    #     res = super(Customer, self).write(vals)
    #     # for rec in self:
    #     if self.mobile_customer_type=='vendor':
    #         if self.supplier_rank in (0, ''):
    #             self.supplier_rank = 1
    #             self.customer_rank = 0
    #     else:
    #         if self.customer_rank in (0, ''):
    #             self.customer_rank = 1
    #             self.supplier_rank = 0
    #     return res

    # @api.model
    # def create(self, values):
    #
    #     """
    #     (Pdb) values
    #         {'name': 'test-castomer', 'email': False}
    #     """
    #
    #     if len(values) <= 2:
    #         raise exceptions.ValidationError(_('Too few information to create a customer'))
    #
    #     elif 'mobile' in values:
    #
    #         customer_mobile = str(values['mobile'])
    #
    #         if customer_mobile.startswith("01") and len(customer_mobile) == 11:
    #
    #             if 'type' in values and values['type'] in ('invoice', 'delivery'):
    #                 return super(Customer, self).create(values)
    #             else:
    #                 if self.search([('mobile', '=', customer_mobile), ('type', '=', 'contact'), ('mobile_customer', '=', True)]):
    #                     raise exceptions.ValidationError(_('Customer already exists!!!'))
    #                 else:
    #                     values['mobile_customer'] = True
    #                     return super(Customer, self).create(values)
    #         else:
    #             raise exceptions.ValidationError(_('Mobile number is not valid. It should be unique, start with 01, and 11 digits. E.g. 01842647664'))
    #     else:
    #         return super(Customer, self).create(values)
