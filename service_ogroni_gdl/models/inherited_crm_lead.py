from datetime import datetime

from odoo import api, fields, models


class InheritedCRMLead(models.Model):
    _inherit = 'crm.lead'
    
    crm_employee_id = fields.Many2one('hr.employee', string = 'CRM Employee') #not used
    