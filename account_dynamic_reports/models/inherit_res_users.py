from odoo import fields, models


class InheritResUsers(models.Model):
    _inherit = "res.users"

    account_books_title_ids = fields.Many2many('account.books.title', 'user_book_rel', 'user_id', 'book_id', string='Book Titles')
