from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
import datetime


class ProductWiseServiceReportWizard(models.TransientModel):
    _name = "product.wise.service.report.wizard"
    _description = "Product Wise Service Report Wizard"

    start_date = fields.Date(string='From Date', required=True)
    end_date = fields.Date(string='To Date',  required=True, default=fields.Date.context_today)
    partner_id = fields.Many2one('res.partner', string='Customer', domain="[('type', '=', 'contact'), ('active', '=', True), ('customer_rank', '>', 0)]")
    product_id = fields.Many2one('product.product', string='Product', help="Main Product")
    salesman_id = fields.Many2one('res.users', string='Salesperson')

    @api.constrains('start_date', 'end_date')
    def date_constrains(self):
        for rec in self:
            if rec.end_date < rec.start_date:
                raise ValidationError(_('End date cannot be greater than the start date.'))

    def product_wise_service_report_pdf(self):
        start_date = self.start_date
        end_date = self.end_date
        partner_id = self.partner_id
        product_id = self.product_id
        salesman_id = self.salesman_id

        # get data from sql
        data = self.product_wise_service_report_sql(start_date, end_date, partner_id, product_id, salesman_id)

        return self.env.ref(
            'service_ogroni_gdl.product_wise_service_report_tmpl').with_context(landscape=True).report_action(self,
                                                                                                         data=data)

    def product_wise_service_report_sql(self, start_date, end_date, partner_id, product_id, salesman_id):
        filter1 = ""
        filter2 = ""
        filter3 = ""
        if self.partner_id:
            filter1 = "AND amv.partner_id = %s" % partner_id.id
        if self.salesman_id:
            filter2 = "AND amv.invoice_user_id = '%s'" % salesman_id.id
        if self.product_id:
            filter3 = "AND amvl.product_id = '%s'" % product_id.id

        sql = """
                SELECT amv.partner_id, amv.invoice_partner_display_name as customer_name, DATE(amv.invoice_date) as invoice_date, 
                amv.name as invoice_name, amv.invoice_user_id, amvl.name as product_name, amvl.quantity, amvl.product_uom_id as unit, 
                amvl.price_unit, (amvl.quantity * amvl.price_unit) as total_price
                FROM account_move amv
                JOIN account_move_line amvl ON (amvl.move_id=amv.id)
                WHERE amv.state='posted'
                AND amv.type in ('out_invoice', 'out_refund')
                AND DATE(amv.invoice_date) >= '{0}'
                AND DATE(amv.invoice_date) <= '{1}'
                AND amv.invoice_for='service_order'
                {2} {3} {4}
                AND amvl.account_internal_type NOT IN ('receivable', 'payable')
                GROUP BY amv.partner_id, amv.invoice_partner_display_name,  amv.invoice_user_id, DATE(amv.invoice_date), amv.type, amv.name, amvl.name, amvl.quantity, amvl.product_uom_id, amvl.price_unit
                ORDER BY amv.invoice_partner_display_name, DATE(amv.invoice_date), amv.type
                   """.format(start_date, end_date, filter1, filter2, filter3)

        self.env.cr.execute(sql)
        records = self.env.cr.dictfetchall()

        customer_inv_list = []

        for rec in records:
            vals = {
                'partner_id': rec['partner_id'],
                'customer_name': rec['customer_name'],
                'invoice_date': datetime.datetime.strptime(str(rec['invoice_date']), '%Y-%m-%d').strftime('%d-%b-%Y'),
                'invoice_name': rec['invoice_name'],
                'salesperson': self.env['res.users'].browse(rec['invoice_user_id']).name,
                'product_name': rec['product_name'],
                'quantity': rec['quantity'],
                'uom': self.env['uom.uom'].browse(rec['unit']).name,
                'price_unit': rec['price_unit'],
                'total_price': rec['total_price'],
            }
            customer_inv_list.append(vals)

        data = {
            'model': "product.wise.service.report.wizard",
            'form': self.read()[0],
            'csr': customer_inv_list,
            'start_date': datetime.datetime.strptime(str(start_date), '%Y-%m-%d').strftime('%d-%b-%Y'),
            'end_date': datetime.datetime.strptime(str(end_date), '%Y-%m-%d').strftime('%d-%b-%Y'),
        }
        return data
