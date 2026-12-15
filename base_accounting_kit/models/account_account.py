from odoo import api, models, fields, _


# class InheritedAccountAccountKitMailThread(models.Model):
#     _inherit = ['account.account', 'mail.thread', 'mail.activity.mixin']

class InheritedAccountAccountKit(models.Model):
    _inherit = 'account.account'
    # _inherit = ['account.account', 'mail.thread', 'mail.activity.mixin']

    parent_child_type = fields.Selection([
        ('parent', 'Parent'),
        ('child', 'Child')
    ], string='Parent/Child', default='child', tracking=True)
    user_type_id_type = fields.Selection([], related='user_type_id.type')
    child_parent_child_type = fields.Selection([
        ('parent', 'Parent'),
        ('child', 'Child'),
        ('both', 'Parent/Child'),
        ('none', 'None'),
    ], string='Child- Parent/Child', default='none')
    child_code_digit = fields.Selection([
        ('1', '1'),
        ('2', '2'),
        ('3', '3'),
        ('4', '4')
    ], string='Child- Code Digits', default='1')
    is_po_discount = fields.Boolean(string='Purchase Order Discount', tracking=True)

#     def get_cash_flow_ids(self):
#         cash_flow_id = self.env.ref('base_accounting_kit.account_financial_report_cash_flow0')
#         if cash_flow_id:
#             return [('parent_id.id', '=', cash_flow_id.id)]
#
#     cash_flow_type = fields.Many2one('account.financial.report', string="Cash Flow type", domain=get_cash_flow_ids)
#
#     @api.onchange('cash_flow_type')
#     def onchange_cash_flow_type(self):
#         for rec in self.cash_flow_type:
#             # update new record
#             rec.write({
#                 'account_ids': [(4, self._origin.id)]
#             })
#
#         if self._origin.cash_flow_type.ids:
#             for rec in self._origin.cash_flow_type:
#                 # remove old record
#                 rec.write({'account_ids': [(3, self._origin.id)]})
#
#     report_by = fields.Selection([
#         ('debit', 'Debit'),
#         ('credit', 'Credit'),
#         ('balance', 'Balance'),
#     ], 'Report By', default='debit')
#
#
# class FRSumLine(models.Model):
#     _name = "fr.sum.line"
#     _description = "FR Summation Line"
#
#     acc_report_id = fields.Many2one('account.financial.report', string='Accounting Report', ondelete='cascade', index=True, copy=False)
#     report = fields.Many2one('account.financial.report', string='Report Name')