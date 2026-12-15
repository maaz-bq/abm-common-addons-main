from odoo import models, fields, _,api
from odoo.exceptions import AccessError, UserError
from odoo.addons.helper import validator


class ComparativeStatement(models.Model):
    _name = "comparative.statement"
    _description = "Comparative Statement (CS)"
    _order = "name desc"

    cs_date = fields.Date(string='Date', required=True, readonly=True, index=True,
                          states={'draft': [('readonly', False)]}, copy=False, default=fields.Date.today())
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirm'),
        ('done', 'Done'),
        ('cancel', 'Cancelled'),
    ], string='Status', readonly=True, copy=False, default='draft')
    
    rfq_ids = fields.One2many('comparative.statement.rfq', 'cs_id', string='RFQ Line', required=True)
    line_ids = fields.One2many('comparative.statement.line', 'cs_id', string='CS Line')
    is_cs_generate = fields.Boolean(default=False, string="CS Generate")
    vendors = fields.Text('Vendors', readonly=True, states={'draft': [('readonly', False)]})
    name = fields.Char(string='CS Name', required=True, copy=False, readonly=True,
                       states={'draft': [('readonly', False)]}, index=True, default=lambda self: _('New'))

    # CS report
    def cs_report_pdf_download(self):
        data = self.action_cs_report_sql()

        return self.env.ref('custom_purchase_order_cs.cs_report').with_context(
            landscape=True).report_action(self, data=data)

    def action_cs_report_sql(self):
        prod_sql = """        
                SELECT product_id, vendor_id,max(price_unit) as price_unit
                from comparative_statement_line
                WHERE
                     cs_id = %s
                GROUP BY 
                    product_id,vendor_id
           """ % (self.id)
        prod_count_sql = "SELECT distinct(vendor_id) as vendor_id FROM(" + prod_sql + ") tbl1"
        self.env.cr.execute(prod_count_sql)
        prod_count_sql_result = self.env.cr.dictfetchall()
        vendor_list = []
        vendor_dict_list = []
        for row in prod_count_sql_result:
            vendor_list.append(row['vendor_id'])
        vendor_rows = self.env['res.partner'].search([('id', 'in', vendor_list)], order="id")
        for rec in vendor_rows:
            vendor_dict_list.append({'vid': rec.id, 'vname': rec.name, 'price_unit':0})
            
        self.env.cr.execute(prod_sql)
        prod_sql_result = self.env.cr.dictfetchall()
        
        customer_cs_list = []
        
        prod_data_sql = "SELECT distinct(product_id) as product_id,pt.name, pt.description FROM(" + prod_sql + ") as tbl1 JOIN product_product pp on pp.id = tbl1.product_id JOIN product_template pt on pt.id = pp.product_tmpl_id  ORDER BY pt.name"
        self.env.cr.execute(prod_data_sql)
        prod_data_sql_result = self.env.cr.dictfetchall()

        for prddata in prod_data_sql_result:
            pro_info = self.env['product.product'].search([('id', '=', prddata['product_id'])])
            display_name = pro_info.display_name
            prod_details_dict_list = []
            for k in range(len(vendor_dict_list)):
                prod_details_dict_list.append(vendor_dict_list[k].copy())
                
            for prdrow in prod_sql_result:
                product_id = prdrow['product_id']
                if product_id == prddata['product_id']:
                    vendor_id = prdrow['vendor_id']
                    for i in range(len(prod_details_dict_list)):
                        dict_data = prod_details_dict_list[i]
                        if dict_data['vid'] == vendor_id:
                            dict_data['price_unit'] = prdrow['price_unit']
                            break
            vals = {
                'pro_name': display_name,
                'pro_description': prddata['description'],
                'quantity': prod_details_dict_list
            }
            customer_cs_list.append(vals)

        data = {
            'model': "comparative.statement",
            'form': self.read()[0],
            'csr': customer_cs_list,
            'vendors': vendor_dict_list,
            'vendor_len': len(vendor_dict_list),
        }
        return data

    @api.model
    def create(self, vals):
        if vals.get('name', 'New') == 'New':
            name = self.env['ir.sequence'].get('cs_code')
            vals['name'] = name
            return super(ComparativeStatement, self.with_context()).create(vals)

    # state changing actions
    def action_done(self):
        for rec in self:
            rec.state = 'done'

    def action_cancel(self):
        for rec in self:
            rec.state = 'cancel'


    def action_confirm(self):
        for rec in self:
            po_list = []
            for data in rec.rfq_ids:
                po_list.append(data.purchase_rfq_id.id)
            if len(po_list) == 0:
                raise UserError(
                    _("Warning! Required Purchase RFQ!.")
                    )
            else:
                if rec.line_ids:
                    self.env.cr.execute("""DELETE FROM comparative_statement_line WHERE cs_id = %s;""" %(rec.id))
                    
                self.env.cr.execute(
                    """SELECT product_id,partner_id,price_unit FROM purchase_order_line where order_id in %s group by product_id ,partner_id,price_unit """,
                    [tuple(po_list)])
                dataList = self.env.cr.dictfetchall()
                
                self.env.cr.execute(
                    """SELECT distinct(partner_id) as partner_id FROM purchase_order_line where order_id in %s """,
                    [tuple(po_list)])
                partner_res = self.env.cr.dictfetchall()
                
                partner_list = []
                for data in partner_res:
                    partner_list.append(data['partner_id'])

                vendor_string = ''
                if len(partner_list)>0:
                    partner_rows = self.env['res.partner'].search([('id', 'in', partner_list)])
                    for prow in partner_rows:
                        if vendor_string == '':
                            vendor_string = prow.name
                        else:
                            vendor_string = vendor_string +','+ prow.name

                for data in dataList:
                    data = self.env['comparative.statement.line'].create({
                        'cs_id': rec.id,
                        'product_id': data['product_id'],
                        'vendor_id': data['partner_id'],
                        'price_unit': data['price_unit']                        
                    })

                rec.state = 'confirm'
                rec.vendors = vendor_string
                rec.is_cs_generate = True
                
    def action_sent_to_draft(self):
        for rec in self:
            rec.state = 'draft'
            rec.is_cs_generate = False
            
    def action_generate_cs(self):
        if(len(self.line_ids) > 0):
            self.env.cr.execute("""DELETE FROM comparative_statement_line WHERE cs_id = %s """, [self.id])
        po_list = []
        for data in self.rfq_ids:
            po_list.append(data.purchase_rfq_id.id)
        self.env.cr.execute("""SELECT product_id,partner_id,price_unit FROM purchase_order_line where order_id in %s group by product_id ,partner_id, price_unit""",
                            [tuple(po_list)])
        dataList = self.env.cr.dictfetchall()

        for data in dataList:
            data = self.env['comparative.statement.line'].create({
                'product_id': data['product_id'],
                'cs_id': self.id,
                'price_unit': data['price_unit'],
                'vendor_id': data['partner_id'],
            })
        self['is_cs_generate'] = True

    def action_delete_cs_details(self):
        self.env.cr.execute("""DELETE FROM comparative_statement_line WHERE cs_id = %s """, [self.id])
        self.is_cs_generate = False
        

# requisition child table
class ComparativeStatementRFQ(models.Model):
    _name = "comparative.statement.rfq"
    _description = "Requisition Line Information"
    _order = 'cs_id, purchase_rfq_id'

    cs_id = fields.Many2one('comparative.statement', ondelete='cascade', required=True)
    purchase_rfq_id = fields.Many2one('purchase.order', string="Purchase RFQ", required=True)#, domain="[('state', '=', 'draft')]"
    vendor_id = fields.Many2one('res.partner',related='purchase_rfq_id.partner_id')
    
    @api.constrains('cs_id','purchase_rfq_id')
    def _check_unique_constraint_name(self):
        for rec in self:        
            msg = 'Purchase RFQ "%s"' % rec.purchase_rfq_id.name
            envobj = self.env['comparative.statement.rfq']
            conditionlist = [('cs_id', '=', rec.cs_id.id),('purchase_rfq_id', '=', rec.purchase_rfq_id.id)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)
        
    
class ComparativeStatementLine(models.Model):
    _name = "comparative.statement.line"
    _description = "Comparative Statement Line"
    _order = 'cs_id, product_id, vendor_id'

    cs_id = fields.Many2one('comparative.statement', required=True, ondelete='cascade')
    product_id = fields.Many2one('product.product', required=True)
    product_details = fields.Text(string='Product Details',related='product_id.description')
    vendor_id = fields.Many2one('res.partner', required=True)
    price_unit = fields.Float(string='Cost Price', required=True, digits='Product Price', default=0)

    



