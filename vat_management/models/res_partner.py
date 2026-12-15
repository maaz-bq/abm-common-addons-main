# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class ResPartner(models.Model):
    _inherit = 'res.partner'

    _VAT_SYNC_OK_FIELDS = frozenset({'customer_sync_ok', 'supplier_sync_ok'})

    customer_sync_ok = fields.Boolean(
        string='VAT Customer Sync OK',
        default=False,
        copy=False,
        help='True after a successful VAT API customer send for this partner.',
    )
    supplier_sync_ok = fields.Boolean(
        string='VAT Supplier Sync OK',
        default=False,
        copy=False,
        help='True after a successful VAT API supplier send for this partner.',
    )

    def write(self, vals):
        # zb_partner_approve blocks ORM writes on approved partners except
        # state/signup. VAT sync flags must still update after a successful send
        # / backfill / reset without forcing partners back to draft.
        if vals and set(vals) <= self._VAT_SYNC_OK_FIELDS:
            return models.Model.write(self, vals)
        return super(ResPartner, self).write(vals)

    def _vat_sync_ok_field(self, target_model):
        if target_model == 'customer':
            return 'customer_sync_ok'
        if target_model == 'supplier':
            return 'supplier_sync_ok'
        return False

    @api.model
    def _vat_set_sync_ok_by_codes(self, target_model, codes):
        """Mark partners sync_ok when VAT accepted their customer/supplier codes."""
        field = self._vat_sync_ok_field(target_model)
        if not field:
            return self.browse()
        normalized = {
            (code or '').strip().upper()
            for code in codes
            if (code or '').strip()
        }
        if not normalized:
            return self.browse()
        Partner = self.sudo().with_context(active_test=False)
        candidates = Partner.search([
            ('parent_id', '=', False),
            (field, '=', False),
        ])
        if target_model == 'customer':
            partners = candidates.filtered(
                lambda p: (p.partner_code or '').strip().upper() in normalized
            )
        else:
            partners = candidates.filtered(
                lambda p: (
                    (p.partner_code or p.vendor_code or '').strip().upper() in normalized
                )
            )
        if partners:
            partners.write({field: True})
        return partners

    @api.model
    def _vat_set_sync_ok_partners(self, target_model, partners):
        field = self._vat_sync_ok_field(target_model)
        if not field or not partners:
            return self.browse()
        to_mark = partners.sudo().filtered(lambda p: not p[field])
        if to_mark:
            to_mark.write({field: True})
        return to_mark

    def action_open_vat_reset_customer_sync_ok(self):
        return self._action_open_vat_reset_sync_ok('customer')

    def action_open_vat_reset_supplier_sync_ok(self):
        return self._action_open_vat_reset_sync_ok('supplier')

    def _action_open_vat_reset_sync_ok(self, sync_kind):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can reset VAT sync flags.'))
        if not self:
            raise UserError(_('Select at least one partner.'))
        return {
            'type': 'ir.actions.act_window',
            'name': (
                _('Reset VAT customer sync')
                if sync_kind == 'customer'
                else _('Reset VAT supplier sync')
            ),
            'res_model': 'vat.partner.sync.reset.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_sync_kind': sync_kind,
                'default_partner_ids': [(6, 0, self.ids)],
            },
        }

    @api.model
    def action_vat_backfill_customer_sync_ok(self):
        return self._vat_backfill_sync_ok('customer')

    @api.model
    def action_vat_backfill_supplier_sync_ok(self):
        return self._vat_backfill_sync_ok('supplier')

    @api.model
    def _vat_backfill_sync_ok(self, target_model):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can backfill VAT sync flags.'))
        field = self._vat_sync_ok_field(target_model)
        codes = self.env['vat.api.sent.code'].sudo().search([
            ('target_model', '=', target_model),
        ]).mapped('code')
        marked = self._vat_set_sync_ok_by_codes(target_model, codes)
        states = self.env['vat.sync.state'].sudo().search([
            ('target', '=', target_model),
            ('status', '=', 'sent_ok'),
            ('res_model', '=', 'res.partner'),
        ])
        from_state = self.browse(states.mapped('res_id')).exists()
        from_state = self._vat_set_sync_ok_partners(target_model, from_state)
        total = len(marked | from_state)
        label = _('customer') if target_model == 'customer' else _('supplier')
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('VAT sync backfill'),
                'message': _(
                    'Set %(field)s on %(count)s partner(s) from sent %(label)s codes.'
                ) % {
                    'field': field,
                    'count': total,
                    'label': label,
                },
                'type': 'success',
                'sticky': False,
            },
        }
