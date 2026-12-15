from odoo import api, fields, models, _
from odoo.exceptions import Warning
from num2words import num2words


class PrintChequeWizard(models.TransientModel):
    _name = 'dynamic.cheque.register.report.wizard'
    _description = "Print Dynamic Cheque"

    @api.model
    def default_get(self, fields):
        res = super(PrintChequeWizard, self).default_get(fields)
        cheque_id = self.env.context.get('active_id')
        cheque_details = self.env['cheque.book.account.details'].browse(cheque_id)
        cheque_format_id = self.env['dynamic.cheque'].search([], limit=1)
        res.update({'cheque_format_id': cheque_format_id.id,'next_check_number': cheque_details.cheque_number})
        return res

    cheque_format_id = fields.Many2one('dynamic.cheque', string='Cheque Format')
    next_check_number = fields.Char('Next Check Number', required=True)

    def print_dynamic_cheque_register_report(self):
        # self._create_paper_format()
        cheque_format_id = self.env['dynamic.cheque'].sudo().search([], limit=1)
        # coa_obj = self.env['account.account'].sudo()
        data = self.read()
        cheque_id = self.env.context.get('active_id')
        delay = """select * from dynamic_cheque where id = %s"""
        self._cr.execute(delay, [cheque_format_id.id])
        record = self.env.cr.dictfetchall()

        cheque_details = """select * from cheque_book_account_details where id = %s"""
        self._cr.execute(cheque_details, [cheque_id])
        cheque_record = self.env.cr.dictfetchall()

        partner_id = cheque_record[0]['partner_id']
        if not partner_id:
            raise Warning(_("Partner Info Is Mandatory."))

        partner_info = """select * from res_partner where id = %s"""
        self._cr.execute(partner_info, [partner_id])
        partner_record = self.env.cr.dictfetchall()
        country_id = self.env['res.country'].browse(partner_record[0]['country_id'])
        country_name = country_id.name
        user_id = self.env['res.users'].browse(cheque_record[0]['create_uid'])
        amount_in_word = num2words(cheque_record[0]['amount'])

        datas = {
            'ids': self._context.get('active_ids', []),
            'model': 'dynamic.cheque.register.report.wizard',
            'form': data,
            'cheque_format': record[0],
            'cheque_info': cheque_record[0],
            'partner_name': partner_record[0]['name'],
            'partner_record': partner_record[0],
            'symbol': user_id.company_id.currency_id.symbol,
            'symbol_name': user_id.company_id.currency_id.name,
            'country_name': country_name,
            'amount_in_word': amount_in_word,
        }

        return self.env.ref('custom_dynamic_cheque.dynamic_cheque_register_print_report_action').report_action(self, datas)

    @api.model
    def _create_paper_format(self):
        report_action_id = self.env['ir.actions.report'].search(
            [('report_name', '=', 'custom_dynamic_cheque.report_dynamic_check_register_print')])
        if not report_action_id:
            raise Warning('Someone has deleted the reference view of report, Please Update the module!')
        config_rec = self.env['dynamic.cheque'].search([], limit=1)
        if not config_rec:
            raise Warning(_("Report format not found! Please Update Module."))

        margin_top = 5
        margin_bottom = 10
        margin_left = 10
        margin_right = 10
        dpi = 90
        header_spacing = 0
        orientation = 'Portrait'
        self._cr.execute(""" DELETE FROM report_paperformat WHERE custom_report=TRUE""")
        paperformat_id = self.env['report.paperformat'].create({
            'name': 'Custom Report',
            'format': 'A4',
            'page_height': 0.0,
            'page_width': 0.0,
            'dpi': dpi,
            'custom_report': True,
            'margin_top': margin_top,
            'margin_bottom': margin_bottom,
            'margin_left': margin_left,
            'margin_right': margin_right,
            'header_spacing': header_spacing,
            'orientation': orientation,
        })
        report_action_id.write({'paperformat_id': paperformat_id.id})
        return True


