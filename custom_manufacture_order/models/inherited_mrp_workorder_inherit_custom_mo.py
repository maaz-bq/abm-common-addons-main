from odoo import models, fields, api,_
from odoo.addons.helper import validator


class InheritedMRPWorkerOrderCustomMO(models.Model):
    _inherit = 'mrp.workorder'

    step = fields.Selection(related="workcenter_id.step")
    is_qc = fields.Boolean(related="workcenter_id.is_qc")