# coding=utf-8
from odoo import fields, models, api


class HRJobGradeType(models.Model):
    """ Create HR Job grade type like(Managerial, Executive etc.) """
    _name = 'hr.job.grade.type'
    _description = 'hr.job.grade.type'

    name = fields.Char(string="Grade Type", required=True)

    @api.onchange("name")
    def _onchange_name(self):
        if self.name:
            self.name = str(self.name).strip()

    _sql_constraints = [
        ('name_uniq', 'unique (name)', "Type name already exists !"),
    ]
