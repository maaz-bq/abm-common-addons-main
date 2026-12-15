from psycopg2 import IntegrityError

from odoo import models, fields, api, _, exceptions
from odoo.addons.helper import validator
from odoo.osv import expression
from odoo.exceptions import UserError

_PARTNER_CODE_ASSIGN_MAX_ATTEMPTS = 100


class InheritedResPartnerInheritCustomCommonSettings(models.Model):
    _inherit = 'res.partner'
    _description = 'Inherited Res Partner Inherit Custom Common Settings'

    is_employee = fields.Boolean(string='Is Employee?', default=False)
    is_po_cost = fields.Boolean(string='Is PO Cost?', default=False)
    employee_id = fields.Char(string='Employee ID')
    address_info = fields.Char(string='Address', compute='_compute_full_address', store=True)
    reference_id = fields.Many2one('res.users', string="Reference ID")
    base_id = fields.Many2one('region.list', string='Region (Base)', domain="[('type', '=', 'base')]")
    region_details = fields.Char(string='Region (Details)')
    customer_type_id = fields.Many2one('customer.type', string='Customer Type', help='Customer Promotion type')
    # state = fields.Selection([
    #     ('draft', 'Draft'),
    #     ('approve', 'Approve')
    # ], string="State ID", default='draft', copy=False, tracking=True)
    date_of_birth = fields.Date(string='Date of Birth')
    secondary_mobile = fields.Char(string='Secondary Mobile No.')

    mobile_customer_type = fields.Selection([
        ('retail', 'Retail Customer'),
        ('distributor', 'Distributor/Reseller'),
        ('corporate', 'Corporate Customer'),
        ('vendor', 'Vendor/Supplier'),
        ('special', 'Special Discount'),
        ('e_commerce', 'E-Commerce'),
        ('service', 'Service'),
        ('plumber', 'Plumber'),
        ('influencer', 'Influencer'),
        ('employee', 'Employee')], string='Type', default='retail',
        required=True)  # Customer Type, not only mobile but also common.
    partner_code = fields.Char(string='Partner Code')
    vendor_code = fields.Char(string='Code', readonly=True)

    _sql_constraints = [
        (
            'res_partner_partner_code_uniq',
            'unique(partner_code)',
            _('Partner code must be unique.'),
        ),
    ]
    is_serv_card_provided = fields.Boolean(string='Is Service Card Provided?', default=False)
    vendor_type = fields.Selection([
        ('local', 'LOCAL'),
        ('foreign', 'FOREIGN')
    ], string='Local/Foreign', default='local', copy=False)

    @api.model
    def __def_categ_id(self):
        terms_cond = self.env['customer.category'].search([('id', '!=', False)], order="sequence asc", limit=1)
        if terms_cond:
            return terms_cond.id
        else:
            return ''

    categ_id = fields.Many2one('customer.category', 'Customer Category', ondelete='cascade',default=lambda self: self.__def_categ_id())
    postcode_id = fields.Many2one("postcode", string="Postcode")
    thana_id = fields.Many2one("district.thana", string="Upazila/Thana")
    district_id = fields.Many2one("district", string="District")
    division_id = fields.Many2one("division", string="Division")
    is_from_mobile = fields.Boolean(string='Create from mobile?', default=False)

    @api.onchange('vendor_type')
    def _onchange_vendor_type(self):
        self.division_id = False
        self.district_id = False
        self.thana_id = False
        self.postcode_id = False
        if self.vendor_type == 'local':
            self.country_id = self.env['res.country'].search([('code', '=', 'BD')]).id
        else:
            self.country_id = False

    @api.onchange('division_id')
    def _onchange_division(self):
        self.district_id = False
        self.thana_id = False
        self.postcode_id = False

    @api.onchange('district_id')
    def _onchange_district(self):
        self.thana_id = False
        self.postcode_id = False

    @api.onchange('thana_id')
    def _onchange_thana(self):
        self.postcode_id = False

    @api.onchange('division_id', 'district_id', 'thana_id', 'postcode_id')
    def _onchange_division_district_thana(self):
        street2 = ''
        if self.thana_id:
            street2 = street2 + 'Upazila/Thana- ' + self.thana_id.name
        if self.postcode_id:
            street2 = street2 + ', P.O- ' + self.postcode_id.name
        if self.district_id:
            street2 = street2 + ', Dist.- ' + self.district_id.name
        if self.division_id:
            street2 = street2 + ', Div.- ' + self.division_id.name
        self.street2 = street2

    @api.onchange('base_id')
    def _onchange_base_id(self):
        region_details = ''
        if self.base_id.parent_id.parent_id.parent_id.parent_id.parent_id:
            region_details = region_details + 'National- ' + self.base_id.parent_id.parent_id.parent_id.parent_id.parent_id.name
        if self.base_id.parent_id.parent_id.parent_id.parent_id:
            region_details = region_details + ', Wings- ' + self.base_id.parent_id.parent_id.parent_id.parent_id.name
        if self.base_id.parent_id.parent_id.parent_id:
            region_details = region_details + ', Division- ' + self.base_id.parent_id.parent_id.parent_id.name
        if self.base_id.parent_id.parent_id:
            region_details = region_details + ', Region- ' + self.base_id.parent_id.parent_id.name
        if self.base_id.parent_id:
            region_details = region_details + ', Territory- ' + self.base_id.parent_id.name
        self.region_details = region_details

    def action_approve(self):
        for records in self:
            records.sudo().write({'state': 'approve'})

    def action_set_to_draft(self):
        for records in self:
            records.sudo().write({'state': 'draft'})

    @api.depends('street', 'city')
    def _compute_full_address(self):
        address = ''

        for rec in self:
            if rec.street:
                address = address + rec.street
            if rec.city:
                address = address + ', ' + rec.city
            rec.address_info = address

    def js_python_method(self, model_name, active_id):
        pass

    # date_of_birth = fields.Date(string='Date of Birth')
    # secondary_mobile = fields.Char(string='Secondary Mobile No.')
    #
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
    #
    # mobile_customer_type = fields.Selection(selection=_get_customer_type, string='Customer Type')
    #
    # def sanitize_number(self, mobile):
    #
    #     # mobile = str('+88') + str(mobile)[-11:]
    #     mobile = str(mobile)[-11:]
    #
    #     return mobile
    #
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
    #
    # @api.model
    # def create(self, vals):
    #     res = super(InheritedResPartnerInheritCustomCommonSettings, self).create(vals)
    #     if len(vals) <= 2:
    #         raise exceptions.ValidationError(_('Too few information to create a customer'))
    #     for rec in res:
    #         if rec.mobile_customer_type == 'vendor':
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
    #     res = super(InheritedResPartnerInheritCustomCommonSettings, self).write(vals)
    #     # for rec in self:
    #     if self.mobile_customer_type == 'vendor':
    #         if self.supplier_rank in (0, ''):
    #             self.supplier_rank = 1
    #             self.customer_rank = 0
    #     else:
    #         if self.customer_rank in (0, ''):
    #             self.customer_rank = 1
    #             self.supplier_rank = 0
    #     return res
    #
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

    @api.onchange('is_po_cost')
    def _onchange_po_cost(self):
        if self.is_po_cost == True:
            settings_row = self.env['custom.common.settings'].search([('key', '=', 'particular_bill')], limit=1)
            if settings_row.value == True:
                raise UserError(_('You can not enable PO Cost as it is restricted for this company'))

    @api.model
    def _name_search(self, name, args=None, operator='ilike', limit=100, name_get_uid=None):
        args = args or []
        domain = []
        if operator == 'ilike' and not (name or '').strip():
            domain = []
        else:
            domain = ['|', '|', ('name', operator, name), ('partner_code', operator, name), ('mobile', operator, name)]
        rec = self._search(expression.AND([domain, args]), limit=limit, access_rights_uid=name_get_uid)
        return models.lazy_name_get(self.browse(rec).with_user(name_get_uid))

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

    def sanitize_number(self, mobile):
        # mobile = str('+88') + str(mobile)[-11:]
        mobile = str(mobile)[-11:]
        return mobile

    @api.constrains('mobile')
    def _check_unique_constraint_mobile(self):
        for rec in self:
            if rec.mobile:
                msg = 'Mobile number"%s"' % rec.mobile
                envobj = self.env['res.partner']
                conditionlist = [('mobile', '=', rec.mobile)]
                validator.check_duplicate_value(rec, envobj, conditionlist, msg)

    @api.model
    def init(self):
        """Empty strings break PostgreSQL UNIQUE (NULL duplicates are allowed)."""
        self._cr.execute(
            """
            UPDATE res_partner
               SET partner_code = NULL
             WHERE partner_code = ''
            """
        )
        super(InheritedResPartnerInheritCustomCommonSettings, self).init()

    @api.model
    def _ir_sequence_code_for_mobile_customer_type(self, mobile_customer_type):
        return {
            'retail': 'retail_cust_code',
            'distributor': 'distributor_cust_code',
            'corporate': 'corporate_cust_code',
            'special': 'special_cust_code',
            'employee': 'employee_code',
            'e_commerce': 'e_commerce_code',
            'service': 'service_code',
            'plumber': 'plumber_code',
            'influencer': 'influencer_code',
            'vendor': 'vendor_code',
        }.get(mobile_customer_type)

    def _next_partner_code_for_type(self, mobile_customer_type):
        seq_code = self._ir_sequence_code_for_mobile_customer_type(mobile_customer_type)
        if not seq_code:
            return False
        return self.env['ir.sequence'].get(seq_code)

    def _prepare_partner_code_write_vals(self, mobile_customer_type):
        partner_code = self._next_partner_code_for_type(mobile_customer_type)
        if not partner_code:
            return {}
        vals = {'partner_code': partner_code}
        if mobile_customer_type == 'vendor':
            vals['vendor_code'] = partner_code
        return vals

    def _partner_code_is_taken(self, partner_code):
        """True if another partner already uses this code (NULL/empty are not unique keys)."""
        self.ensure_one()
        if not partner_code:
            return False
        domain = [
            ('partner_code', '=', partner_code),
            ('id', '!=', self.id),
        ]
        return bool(self.env['res.partner'].sudo().search(domain, limit=1))

    def _assign_unique_partner_code(self, mobile_customer_type, force=False):
        """Assign the next sequence code, skipping values already stored on other partners."""
        self.ensure_one()
        if self.partner_code and not force:
            return True
        partner = self.with_context(skip_partner_code_autogenerate=True)
        for _attempt in range(_PARTNER_CODE_ASSIGN_MAX_ATTEMPTS):
            code_vals = partner._prepare_partner_code_write_vals(mobile_customer_type)
            if not code_vals:
                return False
            if partner._partner_code_is_taken(code_vals['partner_code']):
                continue
            try:
                with self.env.cr.savepoint():
                    partner.write(code_vals)
                return True
            except IntegrityError:
                continue
        return False

    def _update_customer_supplier_rank(self):
        for partner in self:
            rank_vals = {}
            if partner.mobile_customer_type == 'vendor':
                if partner.supplier_rank in (0, ''):
                    rank_vals = {'customer_rank': 0, 'supplier_rank': 1}
            elif partner.customer_rank in (0, ''):
                rank_vals = {'customer_rank': 1, 'supplier_rank': 0}
            if rank_vals:
                partner.with_context(
                    skip_partner_code_autogenerate=True
                ).write(rank_vals)

    def _assign_partner_code_after_create(self):
        for rec in self:
            if rec.partner_code:
                continue
            rec._update_customer_supplier_rank()
            rec._assign_unique_partner_code(rec.mobile_customer_type)

    def action_generate_partner_code(self):
        generated = 0
        skipped = 0
        failed = []
        for partner in self:
            if partner.partner_code:
                skipped += 1
                continue
            if partner._assign_unique_partner_code(partner.mobile_customer_type):
                generated += 1
            else:
                failed.append(partner.display_name)
        message = _(
            '%s partner(s) assigned a code, %s skipped (already set).'
        ) % (generated, skipped)
        if failed:
            message = '%s %s' % (
                message,
                _('Could not generate code for: %s') % ', '.join(failed),
            )
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Generate Partner Code'),
                'message': message,
                'type': 'success' if not failed else 'warning',
                'sticky': bool(failed),
            },
        }

    @api.model
    def action_resolve_duplicate_partner_codes(self):
        """Keep the lowest id per code; re-sequence the rest (unblocks DB UNIQUE)."""
        self.env.cr.execute(
            """
            SELECT partner_code, array_agg(id ORDER BY id) AS partner_ids
              FROM res_partner
             WHERE partner_code IS NOT NULL
               AND partner_code <> ''
             GROUP BY partner_code
            HAVING COUNT(*) > 1
            """
        )
        rows = self.env.cr.dictfetchall()
        fixed = 0
        touched_ids = []
        for row in rows:
            partner_ids = row['partner_ids']
            for partner_id in partner_ids[1:]:
                partner = self.browse(partner_id)
                if partner._assign_unique_partner_code(
                    partner.mobile_customer_type, force=True
                ):
                    touched_ids.append(partner.id)
                    fixed += 1
        if touched_ids:
            self.invalidate_cache(
                ['partner_code', 'vendor_code'], touched_ids
            )
        if fixed:
            message = _(
                'Re-assigned partner code on %s duplicate row(s). '
                'Upgrade module custom_common_settings to apply the DB unique constraint.'
            ) % fixed
            ntype = 'success'
        else:
            message = _('No duplicate partner codes found.')
            ntype = 'info'
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Resolve Duplicate Partner Codes'),
                'message': message,
                'type': ntype,
                'sticky': bool(fixed),
            },
        }

    @api.onchange('mobile', 'vendor_type')
    def _onchange_check_mobile_number(self):
        for rec in self:
            if rec.mobile:
                if rec.vendor_type != 'foreign':
                    if not (rec.mobile.startswith("01") and len(rec.mobile) == 11):
                        raise exceptions.ValidationError(
                            _('Mobile number is not valid. It should be unique, start with 01, and 11 digits. E.g. 01842647664'))

    @api.model
    def create(self, vals):
        res = super(InheritedResPartnerInheritCustomCommonSettings, self).create(vals)
        if len(vals) <= 2:
            raise exceptions.ValidationError(_('Too few information to create a customer'))
        res._assign_partner_code_after_create()
        return res

    def write(self, vals):
        if self.env.context.get('skip_partner_code_autogenerate'):
            return super(InheritedResPartnerInheritCustomCommonSettings, self).write(vals)

        previews = {
            partner.id: (partner.mobile_customer_type, partner.partner_code)
            for partner in self
        }
        explicit_code = vals.get('partner_code')

        res = super(InheritedResPartnerInheritCustomCommonSettings, self).write(vals)

        for partner in self:
            prev_type, prev_code = previews[partner.id]
            partner._update_customer_supplier_rank()
            type_changed = prev_type != partner.mobile_customer_type
            if explicit_code:
                continue
            if type_changed or not prev_code:
                partner._assign_unique_partner_code(
                    partner.mobile_customer_type,
                    force=bool(type_changed and prev_code),
                )

        return res

    @api.onchange('mobile_customer_type')
    def _onchange_mobile_customer_type(self):

        customer_type_obj = self.env['customer.type'].sudo()
        pricelist_obj = self.env['product.pricelist'].sudo()

        customer_type = customer_type_obj.search([('name', 'ilike', str(self.mobile_customer_type))])

        if customer_type:
            mapping_line_obj = self.env['customer.pricelist.mapping.line'].sudo()
            mapping_line = mapping_line_obj.search([('customer_type', '=', customer_type.id)])
            if mapping_line and mapping_line.pricelist:
                pricelist = mapping_line.pricelist

                self.property_product_pricelist = pricelist.id
            else:
                self.property_product_pricelist = pricelist_obj.search([('name', '=', 'Default Pricelist- BDT')]).id

        else:
            self.property_product_pricelist = pricelist_obj.search([('name', '=', 'Default Pricelist- BDT')]).id
