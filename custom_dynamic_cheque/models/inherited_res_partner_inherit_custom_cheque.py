from odoo import models, fields


class InheritedAccountMoveDynamicCheque(models.Model):
    _inherit = 'res.partner'

    def _compute_cheque_book_count(self):
        all_partners = self.with_context(active_test=False).search([('id', 'child_of', self.ids)])
        all_partners.read(['parent_id'])
        all_cheque = self.env['cheque.book.account.details'].search([('partner_id', '=', self.id)])
        total_cheue = len(all_cheque)
        self.cheque_book_count = total_cheue

    def _compute_receipt_cheque_book_count(self):
        all_partners = self.with_context(active_test=False).search([('id', 'child_of', self.ids)])
        all_partners.read(['parent_id'])
        all_cheque = self.env['receipt.cheque.book'].search([('partner_id', '=', self.id)])
        total_cheue = len(all_cheque)
        self.receipt_cheque_count = total_cheue

    cheque_book_count = fields.Integer(compute='_compute_cheque_book_count', string='Cheque Book Count')
    receipt_cheque_count = fields.Integer(compute='_compute_receipt_cheque_book_count', string='Receipt Cheque Book Count')