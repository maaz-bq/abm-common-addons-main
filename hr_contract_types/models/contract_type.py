from odoo import fields, models, api


class ContractType(models.Model):
    _name = 'hr.contract.type'
    _description = 'Contract Type'
    _order = 'sequence, id'

    name = fields.Char(string='Contract Type', required=True, help="Name")
    sequence = fields.Integer(help="Gives the sequence when displaying a list of Contract.", default=10)
    is_att_bonus = fields.Boolean(string='Is Attendance Bonus?', default=False, help="Is Attendance Bonus apply or not?")
    is_tiffin_alw_allowed = fields.Boolean(string="Is Tiffin Allowance?",
                                           help="Tiffin Allowance allowed or not.")
    tiffin_alw_type = fields.Selection([
        ('0', 'Daily'),
        ('1', 'Monthly'),
    ], string="Daily/Monthy?", default="")
    is_ot_allowed = fields.Boolean(string="Is OT Allowed?", help="OT allowed or not.", default=True)

class ContractInherit(models.Model):
    _inherit = 'hr.contract'

    type_id = fields.Many2one('hr.contract.type', string="Employee Category",
                              required=True, help="Employee Category/Contract Type",
                              default=lambda self: self.env['hr.contract.type'].search([], limit=1))

    @api.onchange('type_id', 'gross_salary')
    def _onchange_type_id(self):
        if self.type_id:
            if self.type_id.is_att_bonus:
                self.is_att_bonus_allowed = True
            else:
                self.is_att_bonus_allowed = False
            #---------
            if self.type_id.is_tiffin_alw_allowed:
                self.is_tiffin_alw_allowed = True
                self.tiffin_alw_type = self.type_id.tiffin_alw_type
            else:
                self.is_tiffin_alw_allowed = False

            if self.type_id.is_ot_allowed:
                self.is_ot_allowed = True
            else:
                self.is_ot_allowed = False

            #----------------
            attendance_fixed_bonus_value = 0
            attendance_fixed_tiffin_value = 0

            basic_row = self.env['hr.contract.particular.settings'].search([('name','in',['attendance_fixed_bonus','attendance_fixed_tiffin'])])
            for rec in basic_row:
                if rec.name == 'attendance_fixed_bonus' and (rec.value > 0 and rec.value <= 100):
                    attendance_fixed_bonus_value = rec.value
                elif rec.name == 'attendance_fixed_tiffin' and (rec.value > 0 and rec.value <= 100):
                    attendance_fixed_tiffin_value = rec.value

            # ------------
            if attendance_fixed_bonus_value:
                self.att_bonus_rate = round(attendance_fixed_bonus_value, 2)
            if attendance_fixed_tiffin_value:
                self.tiffin_allowance = round(attendance_fixed_tiffin_value, 2)


