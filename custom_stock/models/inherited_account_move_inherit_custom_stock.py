from odoo import models, fields
from odoo.exceptions import UserError


class InheritedAccountMoveDynamicCheque(models.Model):
    _inherit = 'account.move'

    courier_id = fields.Many2one('courier.service')
    picking_id = fields.Many2one('stock.picking', string='Origin Reference', required=False)
    challan_no = fields.Char(string="Challan No.")
    credit_tenor_date = fields.Date(string='Credit Tenor')
    # advance_journal_entry = fields.Many2one('account.move', string="Advance Journal Entry")

    # def button_draft(self):
        
    #     if self.advance_journal_entry and self.advance_journal_entry != self:
    #         self.advance_journal_entry.button_draft()
        
    #     super(InheritedAccountMoveDynamicCheque, self).button_draft()


    # def _create_advanced_payment_journal_entry(self, advance_amount):
    #     advance_account = self.partner_id.customer_advance_account_id
    #     receivable_account = self.partner_id.property_account_receivable_id

    #     if not advance_account or not receivable_account:
    #         raise UserError("Missing required accounts for the journal entry.")

    #     journals = self.env['account.journal'].search([
    #         ('active', '=', True),
    #         ('account_control_ids', 'in', [advance_account.id, receivable_account.id])
    #     ])

    #     customer_advance_journal = next((j for j in journals if advance_account.id in j.account_control_ids.ids and receivable_account.id in j.account_control_ids.ids), None)

    #     if not customer_advance_journal:
    #         raise UserError("Missing required journal for the journal entry. Set Accounts Allowed in Journals.")

    #     journal_entry_vals = {
    #         'partner_id': self.partner_id.id,
    #         'journal_id': customer_advance_journal.id,
    #         'date': self.date,
    #         'ref': f'{self.name}',
    #         'type': 'entry',
    #         'invoice_origin': None,
    #         'invoice_user_id': None,
    #         'line_ids': [
    #             (0, 0, {
    #                 'account_id': advance_account.id,
    #                 'partner_id': self.partner_id.id,
    #                 'debit': advance_amount,
    #                 'credit': 0.0,
    #                 'name': 'Retrieved from Customer Advance'
    #             }),
    #             (0, 0, {
    #                 'account_id': receivable_account.id,
    #                 'partner_id': self.partner_id.id,
    #                 'debit': 0.0,
    #                 'credit': advance_amount,
    #                 'name': 'Retrieved from Customer Advance'
    #             }),
    #         ],
    #     }

    #     try:
    #         journal_entry = self.env['account.move'].create(journal_entry_vals)
    #         journal_entry.action_post()
    #         self.advance_journal_entry = journal_entry
    #         self.message_post(body=f"Advance Payment {journal_entry.display_name} has been created. Please reconcile it for further invoices.")
    #     except Exception as e:
    #         raise Exception(f"Failed to create journal entry: {str(e)}")


    # def action_post(self):
    #     advance_amount = 0.0

    #     if self.type == 'out_invoice' and self.partner_balance_amount < 0 and self.total_price_amount:
    #         advance_amount = min(abs(self.partner_balance_amount), self.total_price_amount)

    #     res = super(InheritedAccountMoveDynamicCheque, self).action_post()

    #     if advance_amount:
    #         self._create_advanced_payment_journal_entry(advance_amount)

    #     return res
