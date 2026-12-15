from odoo import api, fields, models


class ServiceRequest(models.Model):
    _name = "service.request"
    _description = "Service Request"

    service_schedule = fields.Many2one('service.schedule', string='Service Schedule')
    request_by = fields.Many2one('res.partner', string='Request By')
    request_detail = fields.Text(string='Request Detail')
    state = fields.Selection([
        ('requested', 'Requested'),
        ('pending', 'Pending'),
        ('done', 'Done'),
        ('cancel', 'Cancelled'),
        ], string='Status', copy=False, index=True, default='pending')


    """
    For every new service request a new "Sale Order" will be created.
    """
    @api.model
    def create(self, vals):
        service_request = super(ServiceRequest, self).create(vals)

        # create a new sale order
        
        return service_request

    