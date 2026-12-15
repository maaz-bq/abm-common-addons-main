from odoo import fields, models


class TechnicianChangePasswordWizard(models.TransientModel):
    """ A wizard to manage the change of users' passwords. """
    _name = "technician.change.password.wizard"
    _description = "Change Password Wizard"

    def _default_user(self):
        user_id = self._context.get('active_ids') or []
        return self.env['hr.employee'].browse(user_id)

    user_id = fields.Many2one('hr.employee', string="Technician Name", default=_default_user, required=True)
    password = fields.Char(string='Password', required=True)

    def technician_change_password(self):
        self.ensure_one()
        #new_password = self.user_id.hash_password(self.password)
        new_password = self.password
        self.user_id.write({'password': new_password})
        return {'type': 'ir.actions.act_window_close'}
        