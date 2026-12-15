from odoo import fields, models


class Division(models.Model):
    _name = "division"
    _inherit = ["division", "mail.thread", "mail.activity.mixin"]

    district_ids = fields.One2many(
        comodel_name="district",
        inverse_name="division_id",
        string="Districts",
        readonly=True,
    )

    thana_ids = fields.One2many(
        comodel_name="district.thana",
        inverse_name="division_id",
        string="Upazila/Thana",
        readonly=True,
    )

