from odoo import models, fields


class ChequeBookAccountType(models.Model):
    _name = "cheque.book.account.type"
    _description = "Cheque Book Account Type"

    name = fields.Char(string='Name', reuired=True)