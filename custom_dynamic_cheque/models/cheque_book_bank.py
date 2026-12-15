from odoo import models, fields, api
from odoo.addons.helper import validator


class ChequeBookBank(models.Model):
    _name = "cheque.book.bank"
    _description = "Cheque Book Bank"

    name = fields.Char(string='Name', reuired=True)
    swift_code = fields.Char(string='Swift Code')
    routing = fields.Char(string='Routing')

    @api.constrains('name')
    def _check_unique_constraint_cheque_name(self):
        for rec in self:
            msg = 'Bank name "%s"' % rec.name
            envobj = self.env['cheque.book.bank']
            conditionlist = [('name', '=', rec.name)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)

