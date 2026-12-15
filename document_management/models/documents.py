from odoo import models, fields


# Documents parent table
class DocumentDocument(models.Model):
    _name = "document.document"
    _description = "Documents Information"
    # _inherit = ['mail.thread', 'mail.activity.mixin']
    # _order = "name desc"

    name = fields.Char(string='Name', required=True, copy=False)
    ref_type = fields.Selection([
        ('po', 'Purchase Order'),
        ('so', 'Sales Order'),
        ('day_book', 'Day Book'),
    ], string='Reference Type', required=True, default='po')
    po_id = fields.Many2one('purchase.order', string="Purchase Order")
    so_id = fields.Many2one('sale.order', string="Sales Order")
    daybook_id = fields.Many2one('account.move', string="Day Book")
    note = fields.Text(string="Note")
    document_line_ids = fields.One2many('document.document.line', 'document_id', string='Document Line Ids')


# Documents child table
class DocumentDocumentLine(models.Model):
    _name = "document.document.line"
    _description = "Documents Line Information"
    # _rec_name = 'document_name'
    # _order = 'document_name'

    document_id = fields.Many2one('document.document', string='Document Id')
    document_name = fields.Char(string="Document Name", required=True)
    attachement_file_ids = fields.Many2many('ir.attachment',
                                            'attachment_id', string='Attachments', help="Attach files here")

    def save(self):
        return {'type': 'ir.actions.act_window_close'}
