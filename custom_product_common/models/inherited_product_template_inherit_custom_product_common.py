from odoo import models, fields, api, _
from odoo.addons.helper import validator
from odoo.exceptions import UserError, ValidationError
from odoo.exceptions import AccessError


class ProductTemplateLineIds(models.Model):
    _inherit = "product.template.attribute.line"

    @api.constrains('attribute_id')
    def _check_unique_constraint_attribute_id(self):
        for rec in self:
            msg = 'Attribute Name "%s"' % rec.attribute_id.name
            envobj = self.env['product.template.attribute.line']
            conditionlist = [('product_tmpl_id', '=', rec.product_tmpl_id.id), ('attribute_id', '=', rec.attribute_id.id)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)

class ProductTemplate(models.Model):
    _inherit = "product.template"

    categ_id = fields.Many2one(
        'product.category', 'Product Category',
        change_default=True, default='', group_expand='_read_group_categ_id',
        required=True, help="Select category for the current product")

    # brand_id = fields.Many2one("product.brand", string="Brand Name") #will be delete for abm existing
    minimum_stock_qty = fields.Float('Minimum Stock Qty', copy=False)
    country_id = fields.Many2one('res.country', 'Country')  # for abm old
    brand = fields.Many2one('product.brand', 'Product Brand', domain="[('active', '=', True)]")  # for abm old
    product_description = fields.Char(string="Product Description")
    product_code = fields.Char(size=20, string='Product Code', copy=False, help="Code can be maximum 20 characters")

    _sql_constraints = [
        (
            'product_template_product_code_uniq',
            'unique(product_code)',
            _('Product code must be unique.'),
        ),
    ]

    product_old_code = fields.Char(size=20, string='Product Old Code', help="Code can be maximum 20 characters")
    category_code = fields.Char(string="Category Code")
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirmed'),
        ('approve', 'Approved'),
    ], string='Product Status', readonly=True, copy=False, default='draft')
    product_group = fields.Selection([
        ('product', 'Product'),
        ('parts', 'Parts')], string='Product Group', default='product')
    type = fields.Selection([
        ('consu', 'Consumable'),
        ('service', 'Service'),
        ('product', 'Storable Product')], string='Product Type', default='product', required=True, tracking=True,
        help='A storable product is a product for which you manage stock. The Inventory app has to be installed.\n'
             'A consumable product is a product for which stock is not managed.\n'
             'A service is a non-material product you provide.')
    # list_price: catalog price, user defined
    list_price = fields.Float(
        'Sales Price', default=0.0,
        digits='Product Price',
        copy=False,
        help="Price at which the product is sold to customers.")
    is_old_product = fields.Boolean(string='Is Old Product?', default=False)
    style_id = fields.Many2one("product.style", string="Product Style", domain="[('active', '=', True)]")
    default_qty = fields.Float(string="Default Quantity")

    product_item_group_id = fields.Many2one("product.item.group", string="Item Group", copy=False,
                                            domain="[('active', '=', True)]")
    product_item_group_type_id = fields.Many2one("product.item.group.type", string="Item Common Type", copy=False,
                                            domain="[('active', '=', True)]")

    color_id = fields.Many2one("product.color", string="Product Color", copy=False, domain="[('active', '=', True)]")
    size_id = fields.Many2one("product.size", string="Product Size", copy=False, domain="[('active', '=', True)]")
    cmt_fob_id = fields.Many2one("product.cmt.fob", string="Product CMT/FOB", domain="[('active', '=', True)]")
    customer_id = fields.Many2one('res.partner', 'Customer', ondelete="cascade", domain="[('type', '=', 'contact'), ('active', '=', True), ('customer_rank', '>', 0)]")
    vendor_id = fields.Many2one('res.partner', string="Vendor", ondelete="cascade", domain="[('type', '=', 'contact'), ('active', '=', True), ('supplier_rank', '>', '0')]")

    foreign_sales_currency_id = fields.Many2one('res.currency', 'Foreign Sales Currency',
                                                domain="['|', ('active', '=', True), ('active', '=', False)]")
    foreign_cost_currency_id = fields.Many2one('res.currency', 'Foreign Cost Currency',
                                               domain="['|', ('active', '=', True), ('active', '=', False)]")
    foreign_sales_rate = fields.Float(string='Foreign Sales Rate (BDT)', default=0.00, digits=(16, 2))
    foreign_cost_rate = fields.Float(string='Foreign Cost Rate (BDT)', default=0.00, digits=(16, 2))
    foreign_sales_price = fields.Float(string='Foreign Sales Price', default=0.00, digits=(16, 2))
    foreign_cost_price = fields.Float(string='Foreign Cost Price', default=0.00, digits=(16, 2))
    material_type = fields.Selection([
        ('1', 'Raw Material'),
        ('2', 'Packing Material'),
        ('3', 'Others Material'),
        ('4', 'Service Material'),
    ], string='Material Type', copy=False)

    # extra settings
    commercial_code = fields.Char(size=20, string='Commercial Code', copy=False,
                                  help="Code can be maximum 20 characters")
    commercial_desc = fields.Text(string='Commercial Description', copy=False,
                                  help="Commercial description of the product")
    tariff_type = fields.Selection([
        ('1', 'Tariff'),
        ('2', 'Non-Tariff')], string='Tariff Type', copy=False)
    vat_type = fields.Selection([
        ('1', 'Vatable'),
        ('2', 'Non-Vatable')], string='VAT Type', copy=False, default='1')
    carton_size = fields.Char(string='Carton Size', copy=False, help="Carton Size of the product")
    rebate_percent = fields.Float(string='Revat Percent', digits=(16, 2), help="Revat Percent on VAT Amount")
    atv_percent = fields.Float(string='ATV Percent', digits=(16, 2), help="Average Transaction Value (ATV)")
    sd_percent = fields.Float(string='SD Percent', digits=(16, 2), help="Standard Deviation (SD)")
    ait_percent = fields.Float(string='AIT Percent', digits=(16, 2), help="Advance Income Tax (AIT)")
    psi_percent = fields.Float(string='PSI Percent', digits=(16, 2), help="Population Stability Index (PSI)")
    cd_percent = fields.Float(string='CD Percent', digits=(16, 2), help="Certificate of Deposit (CD)")
    rd_percent = fields.Float(string='RD Percent', digits=(16, 2), help="Recurring Deposit (RD)")
    cfd_percent = fields.Float(string='CFD Percent', digits=(16, 2), help="Contract for Differences (CFD)")
    product_variant_count = fields.Integer(
        '# Product Variants', compute='_compute_product_variant_count', search='_value_search')

    def _value_search(self, operator, value):
        recs = self.search([]).filtered(lambda x: len(x.product_variant_ids) < 1)
        if recs:
            return [('id', 'in', [x.id for x in recs] if recs else False)]
        else:
            return [('id', '=', 0)]

    @api.onchange('minimum_stock_qty')
    def _onchange_minimum_stock_qty(self):
        if self.minimum_stock_qty < 0:
            raise UserError(_('Minimum stock cannot be less than zero.'))

    def unlink(self):
        for rec in self:
            if any(rec.filtered(lambda rec: rec.state in ('confirm', 'approve'))):
                raise UserError(_('%s can be deleted only in draft state.') % rec.display_name)

        return super(ProductTemplate, self).unlink()

    def js_python_method(self, model_name, active_id):
        pass

    @api.constrains('attribute_id')
    def _check_unique_constraint_attribute_id(self):
        for rec in self:
            msg = 'Attribute Name "%s"' % rec.attribute_id.name
            envobj = self.env['product.template.attribute.line']
            conditionlist = [('attribute_id', '=', rec.attribute_id.id)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)

    # def _check_illegal_char(self, values, msg):
    #     flag = True
    #     for value in values:
    #         checkIllegal = values[value].strip()
    #         if checkIllegal:
    #             if re.search("[^A-Za-z0-9 ]", checkIllegal) == None:
    #                 flag = True
    #             else:
    #                 error = 'Remove Special  Character from ' + msg
    #                 raise exceptions.ValidationError(error)
    #                 #                 raise osv.except_osv(('Validation Error'), (msg))
    #                 flag = False
    #         else:
    #             flag = False
    #     if (flag):
    #         return flag
    #     else:
    #         error = msg
    #         raise exceptions.ValidationError(error)
    #         #         raise osv.except_osv(('Validation Error'), (msg))
    #         return flag


    @api.model
    def create(self, vals):
        res = super(ProductTemplate, self).create(vals)
        if res.categ_id.product_uom_line_ids:
            for rec in res.categ_id.product_uom_line_ids:
                if rec.product_uom_id.id == res.uom_id.id:
                    res.default_qty = rec.default_qty
        # updating product by template
        for pr in res.product_variant_ids:
            pr.default_qty = res.default_qty
        return res

    @api.onchange('categ_id')
    def _onchange_product_cat_code(self):
        for rec in self:
            parent_cat_code = self.get_parent_cat_code(rec.categ_id)
            if rec.categ_id.default_uom_id:
                rec.uom_id = rec.categ_id.default_uom_id.id
            rec.category_code = parent_cat_code

    @api.constrains('name', 'color_id', 'size_id', 'country_id', 'brand', 'style_id', 'customer_id', 'product_group')
    def _check_unique_constraint_product(self):
        for rec in self:
            msg = 'Product "%s"' % rec.name
            envobj = self.env['product.template']

            conditionlist = [('name', '=', rec.name),
                             ('color_id', '=', rec.color_id.id if rec.color_id else None),
                             ('size_id', '=', rec.size_id.id if rec.size_id else None),
                             ('country_id', '=', rec.country_id.id if rec.country_id else None),
                             ('brand', '=', rec.brand.id if rec.brand else None),
                             ('style_id', '=', rec.style_id.id if rec.style_id else None),
                             ('customer_id', '=', rec.customer_id.id if rec.customer_id else None),
                             ('product_group', '=', rec.product_group)
                             ]

            validator.check_duplicate_value(rec, envobj, conditionlist, msg)

    @api.model
    def init(self):
        """Empty / placeholder codes break PostgreSQL UNIQUE (NULL duplicates are allowed)."""
        self._cr.execute(
            """
            UPDATE product_template
               SET product_code = NULL
             WHERE product_code = ''
                OR product_code = '/'
            """
        )
        # Remove partial index from earlier custom_product_common releases.
        self._cr.execute('DROP INDEX IF EXISTS product_template_product_code_uniq')
        super(ProductTemplate, self).init()

    @api.constrains('product_old_code')
    def _check_unique_constraint_product_old_code(self):
        for rec in self:
            if rec.product_old_code:
                msg = 'Old Product Code "%s"' % rec.product_old_code
                envobj = self.env['product.template']
                conditionlist = [('id', '!=', rec.id), ('product_old_code', '=', rec.product_old_code)]
                validator.check_duplicate_value(rec, envobj, conditionlist, msg)

    def get_parent_cat_code(self, categ_id):
        code = ''
        categ_id.parent_id.code
        # need code update to recurtion function
        if categ_id.parent_id:
            p_id1 = categ_id.parent_id
            if not p_id1.parent_id:
                code = p_id1.code
            else:
                p_id2 = p_id1.parent_id
                if not p_id2.parent_id:
                    code = p_id2.code
                else:
                    p_id3 = p_id2.parent_id
                    if not p_id3.parent_id:
                        code = p_id3.code
                    else:
                        p_id4 = p_id3.parent_id
                        if not p_id4.parent_id:
                            code = p_id4.code
                        else:
                            p_id5 = p_id4.parent_id
                            if not p_id5.parent_id:
                                code = p_id5.code
                            else:
                                p_id6 = p_id5.parent_id
                                if not p_id6.parent_id:
                                    code = p_id6.code
        else:
            code = categ_id.code
        return code

    def action_draft(self):
        if not self.env.user.has_group('custom_product_common.group_product_controller'):
            raise AccessError("You do not have permission to perform this action.")
        for rec in self:
            rec.state = 'draft'

    def action_confirm(self):
        for rec in self:
            if rec.is_old_product:
                rec.default_code = rec.product_old_code
                rec.barcode = rec.product_old_code
                rec.product_code = rec.product_old_code
                for x in rec.product_variant_ids:
                    if not x.default_code:
                        x.default_code = rec.product_old_code
            else:
                rec.action_generate_product_template_code()
                rec.default_code = rec.product_code
                # COMMENTED OUT PREVIOUS PRODUCT CODE GENERATOR
            #     if rec.category_code:
            #         last_code_row = self.env['product.template'].search(
            #             [('category_code', '=', rec.category_code), ('state', '!=', 'draft'),
            #              ('product_code', '!=', ''), ('is_old_product', '=', False), '|', ('active', '=', True),
            #              ('active', '=', False)], order='product_code desc',
            #             limit=1)
            #         if last_code_row:
            #             product_code = str(int(last_code_row[0].product_code) + 1)
            #         else:
            #             product_code = str(rec.category_code) + str(1).zfill(4)
            #         rec.default_code = product_code
            #         if not rec.product_code:
            #             rec.product_code = product_code
            #         for x in rec.product_variant_ids:
            #             if not x.default_code:
            #                 x.default_code = product_code
                # else:
                #     raise UserError("Category code doesn't exist!")
            rec.state = 'confirm'

    def action_approve(self):
        for rec in self:
            if not rec.barcode:
                if rec.product_code:
                    count = 1
                    for line in rec.product_variant_ids:
                        line.barcode = rec.product_code + str(count).zfill(2)
                        count = count + 1

            rec.state = 'approve'

    def action_regen_barcode(self):
        for rec in self:
            product_obj = self.env['product.product'].search([('product_tmpl_id', '=', rec.id), '|', ('active', '=', True), ('active', '=', False)], order='barcode asc')
            exist_barcode = ''
            for pp in product_obj:
                if not rec.product_code:
                    raise ValidationError(
                        _("Warning! Required Product Code.")
                    )
                pp_barcode = pp.barcode
                if pp_barcode:
                    exist_barcode = pp_barcode
                    pp.default_code = pp.product_code
                else:
                    if not exist_barcode:
                        exist_barcode = str(rec.product_code) + '00'
                    new_barcode = int(exist_barcode) + 1
                    pp.barcode = new_barcode
                    pp.default_code = pp.product_code
                    exist_barcode = new_barcode

    def action_get_cat_code(self):
        for rec in self:
            categ_id = rec.categ_id
            code = ''
            if not rec.category_code:
                # need code update to recursion function
                if categ_id.parent_id:
                    p_id1 = categ_id.parent_id
                    if not p_id1.parent_id:
                        code = p_id1.code
                    else:
                        p_id2 = p_id1.parent_id
                        if not p_id2.parent_id:
                            code = p_id2.code
                        else:
                            p_id3 = p_id2.parent_id
                            if not p_id3.parent_id:
                                code = p_id3.code
                            else:
                                p_id4 = p_id3.parent_id
                                if not p_id4.parent_id:
                                    code = p_id4.code
                                else:
                                    p_id5 = p_id4.parent_id
                                    if not p_id5.parent_id:
                                        code = p_id5.code
                                    else:
                                        p_id6 = p_id5.parent_id
                                        if not p_id6.parent_id:
                                            code = p_id6.code
                else:
                    code = categ_id.code
                rec.category_code = code

    def action_get_product_code(self):
        for rec in self:
            if not rec.product_code:
                if rec.category_code:
                    last_code_row = self.env['product.template'].search(
                        [('category_code', '=', rec.category_code), ('state', '!=', 'draft'),
                         ('product_code', '!=', ''), ('is_old_product', '=', False), '|', ('active', '=', True),
                         ('active', '=', False)], order='product_code desc',
                        limit=1)
                    if last_code_row:
                        product_code = str(int(last_code_row[0].product_code) + 1)
                    else:
                        product_code = str(rec.category_code) + str(1).zfill(4)
                    if not rec.product_code:
                        rec.product_code = product_code
                        rec.default_code = product_code

    def action_get_barcode(self):
        for rec in self:
            if not rec.barcode:
                if rec.product_code:
                    count = 1
                    for line in rec.product_variant_ids:
                        line.barcode = rec.product_code + str(count).zfill(2)
                        count = count + 1

    def write(self, values): 
        if self.state == 'approve' and 'state' not in values:
            raise AccessError("Approved products can not be modified!")       
        
        return super(ProductTemplate, self).write(values)