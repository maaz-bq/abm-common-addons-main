from odoo import api, fields, models, _, exceptions


class CustomerFeedback(models.Model):
    _name = "customer.feedback"
    _description = "Customer Feedback"

    # rating = fields.Integer('Rating')
    name = fields.Char(string='Customer Feedback Number')
    rating = fields.Selection([
        ('1', 'Poor'),
        ('2', 'Moderate'),
        ('3', 'Satisfied'),
    ], string='Rating', index=True, default='1')
    comment = fields.Text(string='Customer Comment')
    customer = fields.Many2one('res.partner', string='Customer')
    so_no = fields.Many2one('sale.order', string='Service Order', ondelete='set null')
    ss_no = fields.Many2one('service.schedule', string='Service Schedule', ondelete='set null')
    technician_name = fields.Many2one('hr.employee', string='Technician', related='ss_no.technician_name')
    comment_from_service = fields.Text(string='Comment from Service Department')
    
    @api.model
    def create(self, vals):

        # create customer feedback
        if 'ss_no' in vals and vals['ss_no']:
            customer_feedback = super(CustomerFeedback, self).create(vals)
            customer_feedback["name"] = "CF0" + str(customer_feedback.id)
            return customer_feedback
        else:
            raise exceptions.ValidationError(_('Your are not allowed to create feedback from ERP!!!'))
