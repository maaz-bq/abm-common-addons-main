# coding=utf-8
from odoo import fields, models, api


class HRJobLevel(models.Model):
    """ Fields list Job Level """

    _name = "hr.job.level"
    _description = "hr.job.level"

    name = fields.Char(string="Job Level", required=True)

    @api.onchange("name")
    def _onchange_name(self):
        if self.name:
            self.name = str(self.name).strip()

    _sql_constraints = [
        ('name_uniq', 'unique (name)', "Level name already exists!"),
    ]
