from odoo import api, fields, models, _
from odoo.exceptions import Warning


class PrintChequeWizard(models.TransientModel):
    _name = 'dynamic.cheque.wizard'
    _description = "Print Dynamic Cheque"

    @api.model
    def default_get(self, fields):
        active_id = self.env.context.get('active_id')
        payment_id = self.env['account.payment'].browse(active_id)
        cheque_id = payment_id.cheque_number_details_id
        cheque_details = self.env['cheque.book.account.details'].browse(cheque_id.id)
        res = super(PrintChequeWizard, self).default_get(fields)
        cheque_format_id = self.env['dynamic.cheque'].search([], limit=1)
        res.update({'cheque_format': cheque_format_id.id,'next_check_number': cheque_details.cheque_number})
        return res

    cheque_format = fields.Many2one('dynamic.cheque', string='Cheque Format', required=True)
    payment_id = fields.Many2one('account.payment', string='Payment Id')
    next_check_number = fields.Char('Next Check Number', required=True)

    def print_dynamic_cheque_report(self):
        self._create_paper_format()
        # self._amount_in_word_line()
        active_id = self.env.context.get('active_id')
        payment_id = self.env['account.payment'].browse(active_id)
        cheque_id = payment_id.cheque_number_details_id
        cheque_details = """select * from cheque_book_account_details where id = %s"""
        self._cr.execute(cheque_details, [cheque_id.id])
        cheque_record = self.env.cr.dictfetchall()
        data = self.read()
        datas = {
            'ids': self._context.get('active_ids', []),
            'model': 'dynamic.cheque.wizard',
            'form': data,
            'cheque_info': cheque_record[0],
        }
        return self.env.ref('custom_dynamic_cheque.dynamic_cheque_print_report_action').report_action(self,
                                                                                                            data=datas)

    @api.model
    def _create_paper_format(self):
        report_action_id = self.env['ir.actions.report'].search(
            [('report_name', '=', 'custom_dynamic_cheque.report_dynamic_check_print')])
        if not report_action_id:
            raise Warning('Someone has deleted the reference view of report, Please Update the module!')
        config_rec = self.env['dynamic.cheque'].search([], limit=1)
        if not config_rec:
            raise Warning(_("Report format not found! Please Update Module."))
        # page_height = config_rec.cheque_hight or 10
        # page_width = config_rec.cheque_width or 10
        page_height = self.cheque_format.cheque_hight or 80
        page_width = self.cheque_format.cheque_width or 180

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

    @api.model
    def _amount_in_word_line(self):
        payment_id = self.env['account.payment'].browse(self._context.get('active_id'))
        partner = payment_id.partner_id.name_get()
        partner_id = payment_id.partner_id.display_name
        self.cheque_format.partner_id = partner_id
        amount_word = payment_id.currency_id.amount_to_text(payment_id.amount)
        first_line = (amount_word[0:self.cheque_format.words_in_fl_line])
        self.cheque_format.first_line_amount = first_line
        s1 = self.cheque_format.words_in_fl_line
        s2 = self.cheque_format.words_in_fl_line + self.cheque_format.words_in_sc_line
        second_line = (amount_word[s1:s2])
        self.cheque_format.second_line_amount = second_line

