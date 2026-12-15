from odoo import fields, models,api

class PurchaseConfigSettingsCustomPo(models.TransientModel):
    _inherit = 'res.config.settings'
    
    is_po_product_line = fields.Boolean(related='company_id.is_po_product_line', string="Batch Products In Purchase Order",
                                        default=False, readonly=False, implied_group='custom_purchase_order.group_batch_product_in_po')
    is_purchase_rate_btn = fields.Boolean(related='company_id.is_purchase_rate_btn',string="Purchase Rate Button In Purchase Order",
                                          implied_group='custom_purchase_order.group_confirm_rate_in_po',default=False, readonly=False)

    @api.onchange('is_po_product_line')
    def onchange_product_line_check(self):
        users = self.env['res.users'].search([])  # if you not want to set group to specific user then set proper domain instead of []
        if self.is_po_product_line:
            group_e = self.env.ref('custom_purchase_order.group_batch_product_in_po', False)
            group_e.write({'users': [(4, user.id) for user in users]})
            self.is_po_product_line = True
        else:
            group_e = self.env.ref('custom_purchase_order.group_batch_product_in_po', False)
            group_e.write({'users': [(3, user.id) for user in users]})
            self.is_po_product_line = False

    @api.onchange('is_purchase_rate_btn')
    def onchange_purchase_rate_btn(self):
        users = self.env['res.users'].search([])
        if self.is_purchase_rate_btn:
            group_e = self.env.ref('custom_purchase_order.group_confirm_rate_in_po', False)
            group_e.write({'users': [(4, user.id) for user in users]})
            self.is_purchase_rate_btn = True
        else:
            group_e = self.env.ref('custom_purchase_order.group_confirm_rate_in_po', False)
            group_e.write({'users': [(3, user.id) for user in users]})
            self.is_purchase_rate_btn = False