from odoo import models, api, fields, SUPERUSER_ID
from .. import READ, CREATE, WRITE, UNLINK
import base64


def intersect(list1, list2):
    for item in list1:
        if item in list2:
            return True
    return False


def get_display(record):
    if not record:
        return ''
    return '[%d] %s' % (record.id, record.sudo().display_name)


def binary_info(value):
    value = value or b''
    return '%d bytes' % len(base64.b64decode(value))


class Base(models.AbstractModel):
    _inherit = 'base'

    @api.model_create_multi
    @api.returns('self', lambda value: value.id)
    def create(self, vals_list):
        records = super(Base, self).create(vals_list)
        for record in records:
            record._audit_log(CREATE)
        return records

    def write(self, vals):
        self._audit_log(WRITE, vals)
        return super(Base, self).write(vals)

    def unlink(self):
        self._audit_log(UNLINK)
        return super(Base, self).unlink()

    def read(self, fields=None, load='_classic_read'):
        self._audit_log(READ, fields)
        return super(Base, self).read(fields=fields, load=load)

    def _audit_log(self, operation, vals=None):
        if self._name.startswith('audit.'):
            return
        if self._uid == SUPERUSER_ID:
            return
        config_ids = self.env['audit.config']._get_audit_config(self._name, operation)
        if not config_ids:
            return
        env_sudo = self.env(su=True)
        config_ids = env_sudo['audit.config'].browse(config_ids)
        for config in config_ids:
            if config.field_ids and vals:
                if not intersect(config.mapped('field_ids.name'), vals):
                    continue
            action_id = self._context.get('params', {}).get('action')
            if not isinstance(action_id, int) or not env_sudo['ir.actions.act_window'].browse(action_id).exists():
                action_id = False
            # for record in self:
            #     log_id = env_sudo['audit.log'].create({
            #         'name': record.sudo().display_name,
            #         'record_id': record.id,
            #         'model_id': self.env['ir.model']._get_id(record._name),
            #         'user_id': self._uid,
            #         'date': fields.Datetime.now(),
            #         'type': operation,
            #         'action_id': action_id
            #     })
            #     if config.full_log and operation == WRITE:
            #         for name in vals:
            #             field = self._fields[name]
            #             if field.type == 'many2one':
            #                 old_value = get_display(record[name])
            #                 new_value = vals[name]
            #                 if new_value:
            #                     new_value = env_sudo[field.comodel_name].browse(new_value)
            #                 new_value = get_display(new_value)
            #             elif field.type == 'one2many':
            #                 continue
            #             else:
            #                 old_value = record[name]
            #                 new_value = vals[name]
            #
            #             if field.type == 'binary':
            #                 old_value = binary_info(old_value)
            #                 new_value = binary_info(new_value)
            #
            #             env_sudo['audit.log.detail'].create({
            #                 'log_id': log_id.id,
            #                 'field_id': self.env['ir.model.fields']._get(record._name, name).id,
            #                 'old_value': old_value,
            #                 'new_value': new_value
            #             })
