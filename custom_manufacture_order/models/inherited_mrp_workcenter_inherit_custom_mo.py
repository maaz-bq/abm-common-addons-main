from odoo import models, fields, api,_
from odoo.addons.helper import validator


class InheritedMRPWorkerOrderCustomMO(models.Model):
    _inherit = 'mrp.workcenter'

    step = fields.Selection([
        ('1', 'Step 1'),
        ('2', 'Step 2'),
        ('3', 'Step 3'),
        ('4', 'Step 4'),
        ('5', 'Step 5'),
        ('6', 'Step 6'),
        ('7', 'Step 7'),
        ('8', 'Step 8'),
        ('9', 'Step 9'),
        ('10', 'Step 10'),
    ], string='Step', copy=False)
    is_qc = fields.Boolean(default=False, string="Is QC?", copy=False)