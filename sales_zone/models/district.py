from odoo import fields, models


class District(models.Model):
    _name = "district"
    _inherit = ["district", "mail.thread", "mail.activity.mixin"]

    thana_ids = fields.One2many(
        comodel_name="district.thana",
        inverse_name="district_id",
        string="Upazila/Thana",
        readonly=True,
    )

