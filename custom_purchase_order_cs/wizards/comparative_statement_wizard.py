from odoo import models, fields, _, api
from odoo.exceptions import AccessError

class ComparativeStatementWizard(models.TransientModel):
    _name = 'comparative.statement.wizard'
    _description = 'Comparative Statement (RFQ)'

    # @api.model
    # def default_get(self, fields):
    #     res = super(ComparativeStatement, self).default_get(fields)
    #     active_ids = self.env.context.get('active_ids')        
    #     return res
    