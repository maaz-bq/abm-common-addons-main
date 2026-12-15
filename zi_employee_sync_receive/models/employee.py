# -*- coding: utf-8 -*-
import json

from lxml import etree

from odoo import api, fields, models
from odoo.exceptions import ValidationError

# The company-ERP form marks these required. Sync does not send them, and
# HR must be able to open the new employee without filling them first.
_OPTIONAL_ON_FORM = (
    'device_user_id',
    'initial_employment_date',
    'employee_type_id',
    'contact_no',  # Mobile (Personal) — sync uses Work Mobile instead
)


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    id_card_no = fields.Char(
        string='Employee ID',
        size=20,
        index=True,
        groups='hr.group_hr_user',
    )
    work_location_id = fields.Many2one(
        'stock.location',
        string='Job Location',
        ondelete='restrict',
        domain="[('is_work_loc', '=', True), ('state', '=', 'done')]",
        groups='hr.group_hr_user',
    )

    @api.constrains('work_email')
    def _check_unique_constraint_work_email(self):
        """Empty work email is allowed more than once; only set values must be unique."""
        for record in self:
            email = (record.work_email or '').strip()
            if not email:
                continue
            duplicate = self.with_context(active_test=False).search([
                ('id', '!=', record.id),
                ('work_email', '=', record.work_email),
            ], limit=1)
            if duplicate:
                raise ValidationError('Work Email "%s" already exists!' % email)

    @api.constrains('contact_no')
    def _check_unique_constraint_contact_no(self):
        """Empty personal mobile is allowed more than once."""
        for record in self:
            contact = (record.contact_no or '').strip()
            if not contact:
                continue
            duplicate = self.with_context(active_test=False).search([
                ('id', '!=', record.id),
                ('contact_no', '=', record.contact_no),
            ], limit=1)
            if duplicate:
                raise ValidationError(
                    'Mobile (Personal) "%s" already exists!' % contact
                )

    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        res = super(HrEmployee, self).fields_view_get(
            view_id=view_id,
            view_type=view_type,
            toolbar=toolbar,
            submenu=submenu,
        )
        if view_type != 'form' or not res.get('arch'):
            return res
        arch = etree.fromstring(res['arch'])
        changed = False
        for name in _OPTIONAL_ON_FORM:
            if name not in self._fields:
                continue
            for node in arch.xpath("//field[@name='%s']" % name):
                node.set('required', '0')
                raw = node.get('modifiers')
                if raw:
                    modifiers = json.loads(raw)
                    modifiers['required'] = False
                    node.set('modifiers', json.dumps(modifiers))
                changed = True
        if changed:
            res['arch'] = etree.tostring(arch, encoding='unicode')
        return res
