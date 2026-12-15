from odoo import fields, models, _
from odoo.exceptions import ValidationError
import datetime


class ReferalWisePurchaseReportWizard(models.TransientModel):
    _name = "referal.wise.purchase.report.wizard"
    _description = "Referal Wise Purchase Report Wizard"

    start_date = fields.Date(string='Start Date', default=fields.Date.context_today)
    end_date = fields.Date(string='End Date', default=fields.Date.context_today)
    referal_id = fields.Many2one('res.users', string='Referal', help="Main Product",
                                 domain="[('state', '=', 'approve')]")

    def date_constrains(self, start_date, end_date):
        if start_date > end_date:
            raise ValidationError(_('Start date cannot be greater than the end date.'))

        return [start_date, end_date]

    def referal_wise_purchase_report_pdf(self):
        date = self.date_constrains(self.start_date, self.end_date)
        start_date = date[0]
        end_date = date[1]
        referal_id = self.referal_id.id

        # get data from sql
        data = self.purchase_report_sql(start_date, end_date, referal_id)

        return self.env.ref(
            'custom_purchase_order.referal_wise_purchase_report_tmpl').with_context(landscape=False).report_action(self, data=data)

    def purchase_report_sql(self, start_date, end_date, referal_id):
        if referal_id:
            po_referal_id = "po.purchase_referal = %s" % referal_id
        else:
            po_referal_id = "po.purchase_referal != %s" % 0

        # summarized report
        self.env.cr.execute("""select po.purchase_referal, sum(am.amount_total) as total_amount, count(am.id) as count_bill,
                              rp.name as po_ref from account_move am 
                              left join purchase_order po on am.po_id = po.id 
                              left join res_users ru on ru.id = po.purchase_referal 
                              left join res_partner rp on rp.id = ru.partner_id 
                              where {0} and DATE(am.create_date) between '{1}' and '{2}' and am.state != 'cancel' group by po.purchase_referal,rp.name
                               """.format(po_referal_id, start_date, end_date))
        summarized_list = self.env.cr.dictfetchall()

        # detailed report
        # self.env.cr.execute("""select po.purchase_referal, sum(po.amount_total), rp.name as referal_name from purchase_order po
        #                        left join res_users ru on ru.id = po.purchase_referal
        #                        left join res_partner rp on rp.id = ru.partner_id
        #                        where state != 'cancel' and {0} and DATE(po.create_date) between '{1}' and '{2}' group by po.purchase_referal , rp.name
        #                        """.format(po_referal_id, start_date, end_date))
        # referal_list = self.env.cr.dictfetchall()
        for rec in summarized_list:
            self.env.cr.execute("""select am.name, am.amount_total,rp.name as po_ref, rpac.name as partner_name, am.date from account_move am
                                   left join purchase_order po on am.po_id = po.id
                                   left join res_users ru on ru.id = po.purchase_referal 
                                   left join res_partner rp on rp.id = ru.partner_id 
                                   left join res_partner rpac on rpac.id = am.partner_id 
                                   where po.purchase_referal = {0} and am.state != 'cancel'
                                   and DATE(am.create_date) between  '{1}' and '{2}'  order by po.id desc 
                                   """.format(rec['purchase_referal'],start_date, end_date))
            referal_wise_po = self.env.cr.dictfetchall()
            if referal_wise_po != []:
                rec['po_list'] = referal_wise_po

        print(summarized_list)
        data = {
            'model': 'referal.wise.purchase.report.wizard',
            'form': self.read()[0],
            'csr': summarized_list,
            'start_date': start_date,
            'end_date': end_date,
        }

        return data