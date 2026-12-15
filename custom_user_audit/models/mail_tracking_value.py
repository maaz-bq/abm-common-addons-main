from odoo import models, fields, api


class MailTracking(models.Model):
    _inherit = 'mail.tracking.value'

    old_value = fields.Char('Old Value', compute='_calc_value')
    new_value = fields.Char('New Value', compute='_calc_value')

    reference = fields.Char(string='Reference', compute='_compute_reference', search='_search_reference')

    @api.depends('field_type')
    def _calc_value(self):
        for record in self:
            if record.field_type == 'date':
                format_value = lambda value: self.env['ir.qweb.field.date'].value_to_html(value, {})
            elif record.field_type == 'datetime':
                format_value = lambda value: self.env['ir.qweb.field.datetime'].value_to_html(value, {})
            else:
                format_value = lambda value: value

            record.old_value = format_value(record.get_old_display_value()[0])
            record.new_value = format_value(record.get_new_display_value()[0])

    @api.depends('mail_message_id')
    def _compute_reference(self):
        for record in self:
            record.reference = '%s,%s' % (record.mail_message_id.model, record.mail_message_id.res_id)

    def _search_reference(self, operator, value):
        assert operator == '='
        model, record_id = value.split(',')
        message_ids = self.env['mail.message'].search([('model', '=', model), ('res_id', '=', record_id)])
        return [('mail_message_id', 'in', message_ids.ids)]
