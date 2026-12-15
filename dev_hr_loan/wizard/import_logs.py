from odoo import fields, models, _


class import_logs(models.TransientModel):
    _name = "import.logs"
    _description = "import.logs"

    name = fields.Text(string='Logs')
