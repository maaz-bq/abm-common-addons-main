from odoo import models, fields, api


class ResPartnerInheritVendor(models.Model):
    _inherit = "res.partner"
    _description = "Vendor Modification"

    vat_exempted = fields.Selection([
        ('no', 'No'),
        ('yes', 'Yes'), ], string="VAT Exempted", default="no")
    tin_number = fields.Char(string='TIN No.')
    bin_no = fields.Char(string='BIN', tracking=True)
    trade_license_nd_authority = fields.Char(string='Trade License No. & Authority')
    credit_limit = fields.Char(string='Credit Limit')
    business_type = fields.Many2one('business.type', string='Business Type')
    bank_ids_new = fields.One2many('res.partner.line', 'bank_line_id', string='Bank Line', index=True, tracking=True)
    cheque_ids_new = fields.One2many('res.partner.cheque.line', 'cheque_line_id', string='Cheque Line', index=True, tracking=True)
    vendor_code = fields.Char(string='Code', readonly=True, default='')

    # @api.model
    # def create(self, values):
    #     search_partner_mode = self.env.context.get('res_partner_search_mode')
    #     is_supplier = search_partner_mode == 'supplier'
    #     if is_supplier:
    #         try:
    #             values['vendor_code'] = self.env['ir.sequence'].get('vendor_code')
    #         except:
    #             pass
    #     return super(ResPartnerInheritVendor, self).create(values)
    
    def name_get(self):
        result = []
        for record in self:
            name = record.name
            if record.mobile:
                #name = "%s [%s]" % (record.parent_id.name_get()[0][1])
                name = "%s [%s]" % (name,record.mobile)
                #name = "%s - %s" % (name,record.company_id.short_code)            
            result.append((record.id, name))
        return result
    
class ResPartnerInheritAccountInfo(models.Model):
    _name = "res.partner.line"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin', 'utm.mixin']
    _description = "Account Info"

    bank_line_id = fields.Many2one('res.partner', required=True, index=True, tracking=True)
    bank_name = fields.Char(string='Bank Name', index=True, tracking=True)
    branch = fields.Char(string='Branch Name', index=True, tracking=True)
    acc_name = fields.Char(string='Account Name', index=True, tracking=True)
    acc_no = fields.Char(string='Account No', index=True, tracking=True)
    routing_no = fields.Char(string='Routing No', index=True, tracking=True)


class ResPartnerInheritChequeInfo(models.Model):
    _name = "res.partner.cheque.line"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin', 'utm.mixin']
    _description = "Cheque Info"

    cheque_line_id = fields.Many2one('res.partner', required=True, index=True, tracking=True)
    bank_details = fields.Char(string='Bank Details', index=True, tracking=True)
    cheque_no = fields.Char(string='Cheque No.', index=True, tracking=True)
    credit_limit = fields.Char(string='Cheque No.', index=True, tracking=True)
    scanned_copy = fields.Many2many('ir.attachment', 'scan_copy_id', string='Scan Copy', help="Attach files here")
    responsible_person = fields.Char(string='responsible person', index=True, tracking=True)

