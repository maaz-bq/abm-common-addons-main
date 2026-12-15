from odoo import api, models

def remove_duplicate_vals(vals_list):
    """Dedupe follower create vals; channels use channel_id without partner_id."""
    seen_vals = set()
    unique_array_of_vals = []

    for val in vals_list:
        key = (
            val.get('res_model'),
            val.get('partner_id'),
            val.get('channel_id'),
            val.get('res_id'),
        )
        if key not in seen_vals:
            unique_array_of_vals.append(val)
        seen_vals.add(key)

    return unique_array_of_vals

class Followers(models.Model):
    _inherit = 'mail.followers'

    @api.model_create_multi
    def create(self, vals_list):
        unique_vals_list = remove_duplicate_vals(vals_list)

        res = super(Followers, self).create(unique_vals_list)._check_rights()
        return res