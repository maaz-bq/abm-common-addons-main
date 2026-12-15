from odoo import models, fields, api,_,tools
from odoo.exceptions import RedirectWarning, UserError, ValidationError, AccessError


class InheritedAccountMovePOCost(models.Model):
    _inherit = 'account.move'

    is_other_cost_bill = fields.Boolean('Other Cost Bill?', default=False, readonly=True, copy=False)
    po_id = fields.Many2one('purchase.order', string='Purchase Order', ondelete='cascade', copy=False)
    lc_no = fields.Char(string="LC No.", copy=False)
    po_lc_id = fields.Many2one("purchase.order.lc", string="PO LC", domain="[('state','in',['confirm','approve'])]")

    # def _check_balanced(self):
    #     button_name = self.env.context.get('button_name')
    #     ''' Assert the move is fully balanced debit = credit.
    #     An error is raised if it's not the case.
    #     '''
    #     moves = self.filtered(lambda move: move.line_ids)
    #
    #     if not moves:
    #         return
    #
    #     # /!\ As this method is called in create / write, we can't make the assumption the computed stored fields
    #     # are already done. Then, this query MUST NOT computed stored fields (e.g. balance).
    #     # It happens as the ORM makes the with the 'no_recompute' statement.
    #     self.env['account.move.line'].flush(['debit', 'credit', 'move_id'])
    #     self.env['account.move'].flush(['journal_id'])
    #     self._cr.execute('''
    #         SELECT line.move_id, ROUND(SUM(line.debit - line.credit), currency.decimal_places)
    #         FROM account_move_line line
    #         JOIN account_move move ON move.id = line.move_id
    #         JOIN account_journal journal ON journal.id = move.journal_id
    #         JOIN res_company company ON company.id = journal.company_id
    #         JOIN res_currency currency ON currency.id = company.currency_id
    #         WHERE line.move_id IN %s
    #         GROUP BY line.move_id, currency.decimal_places
    #         HAVING ROUND(SUM(line.debit - line.credit), currency.decimal_places) != 0.0;
    #     ''', [tuple(self.ids)])
    #
    #     query_res = self._cr.fetchall()
    #     # if button_name != 'apply':
    #     #     if query_res:
    #     #         ids = [res[0] for res in query_res]
    #     #         sums = [res[1] for res in query_res]
    #     #         raise UserError(_("Cannot create unbalanced journal entry. Ids: %s\nDifferences debit - credit: %s") % (ids, sums))


class InheritedAccountMoveLinePOCost(models.Model):
    _inherit = 'account.move.line'

    is_bonus_product = fields.Boolean(default=False, string="Bonus?", readonly=True)


class InheritedUnitOfMeasurementPOCost(models.Model):
    _inherit = "uom.uom"
    _description = "Account Account Inherit"

    def _compute_quantity(self, qty, to_unit, round=True, rounding_method='UP', raise_if_failure=False):
        if not self or not qty:
            return qty
        self.ensure_one()

        if self != to_unit and self.category_id.id != to_unit.category_id.id:
            if raise_if_failure:
                raise UserError(_('The unit of measure %s defined on the order line doesn\'t belong to the same category than the unit of measure %s defined on the product. Please correct the unit of measure defined on the order line or on the product, they should belong to the same category.') % (self.name, to_unit.name))
            else:
                return qty

        if self == to_unit:
            amount = qty
        else:
            amount = qty / self.factor
            if to_unit:
                amount = amount * to_unit.factor

        if to_unit and round:
            amount = tools.float_round(amount, precision_rounding=to_unit.rounding, rounding_method=rounding_method)

        return amount