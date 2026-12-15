# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    vat_api_eligible = fields.Boolean(
        string='VAT API Eligible',
        default=False,
        copy=False,
        tracking=True,
    )
    is_rebatable = fields.Selection(
        [('0', 'No'), ('1', 'Yes')],
        string='Rebatable',
        default='0',
        copy=False,
    )
    # VAT amount inputs (editable in every PO state, including Locked).
    # Visible/writable only for VAT Managers — no states=READONLY_STATES.
    amtexamvat = fields.Float(
        string='AMTEXAMVAT',
        default=0.0,
        copy=False,
        groups='vat_management.group_vat_manager',
    )
    atv_value = fields.Float(
        string='ATV_VALUE',
        default=0.0,
        copy=False,
        groups='vat_management.group_vat_manager',
    )
    vat_amt = fields.Float(
        string='VAT_AMT',
        default=0.0,
        copy=False,
        groups='vat_management.group_vat_manager',
    )
    sd_value = fields.Float(
        string='SD_VALUE',
        default=0.0,
        copy=False,
        groups='vat_management.group_vat_manager',
    )
    ait_value = fields.Float(
        string='AIT_VALUE',
        default=0.0,
        copy=False,
        groups='vat_management.group_vat_manager',
    )
    cd_value = fields.Float(
        string='CD_VALUE',
        default=0.0,
        copy=False,
        groups='vat_management.group_vat_manager',
    )
    rd_value = fields.Float(
        string='RD_VALUE',
        default=0.0,
        copy=False,
        groups='vat_management.group_vat_manager',
    )
    cfduties = fields.Float(
        string='CFDUTIES',
        default=0.0,
        copy=False,
        groups='vat_management.group_vat_manager',
    )

    def _vat_management_check_eligible_write(self, vals):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can edit VAT API Eligible.'))

        if vals.get('vat_api_eligible') and any(
            order.state not in ('purchase', 'done') for order in self
        ):
            raise UserError(_(
                'Only confirmed purchase orders can be marked as VAT API Eligible.'
            ))

    def _vat_moves_to_propagate(self):
        return self.mapped('invoice_ids').filtered(
            lambda move: move.state == 'posted' and move.type in ('in_invoice', 'in_refund')
        )

    def write(self, vals):
        propagate = 'vat_api_eligible' in vals
        eligible_value = vals.get('vat_api_eligible') if propagate else None
        if propagate:
            self._vat_management_check_eligible_write(vals)
        result = super(PurchaseOrder, self).write(vals)
        if propagate:
            self.env['account.move']._vat_propagate_order_eligible(
                self._vat_moves_to_propagate(), bool(eligible_value),
            )
        return result

    @api.model
    def create(self, vals):
        return super(PurchaseOrder, self).create(vals)

    def _vat_schedule_purchase(self):
        """Retired: purchase send is receipt-based (``stock.move.line``)."""
        return

    def action_toggle_vat_api_eligible(self):
        self.ensure_one()
        new_value = not self.vat_api_eligible
        self._vat_management_check_eligible_write({'vat_api_eligible': new_value})
        self.write({'vat_api_eligible': new_value})

    def action_set_vat_api_eligible(self):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can edit VAT API Eligible.'))

        marked = self.env['purchase.order']
        skipped_eligible = self.env['purchase.order']
        skipped_not_confirmed = self.env['purchase.order']

        for order in self:
            if order.vat_api_eligible:
                skipped_eligible |= order
            elif order.state not in ('purchase', 'done'):
                skipped_not_confirmed |= order
            else:
                marked |= order

        if marked:
            marked._vat_management_check_eligible_write({'vat_api_eligible': True})
            marked.write({'vat_api_eligible': True})

        message_parts = []
        if marked:
            message_parts.append(_('%d marked') % len(marked))
        if skipped_eligible:
            message_parts.append(_('%d skipped (already eligible)') % len(skipped_eligible))
        if skipped_not_confirmed:
            message_parts.append(_('%d skipped (not confirmed)') % len(skipped_not_confirmed))

        if not message_parts:
            message = _('No purchase orders were updated.')
            notification_type = 'warning'
        else:
            message = ', '.join(message_parts) + '.'
            notification_type = 'success' if marked else 'warning'

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Mark VAT API Eligible'),
                'message': message,
                'type': notification_type,
                'sticky': False,
            },
        }

    def action_unmark_vat_api_eligible(self):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can edit VAT API Eligible.'))

        unmarked = self.env['purchase.order']
        skipped_not_eligible = self.env['purchase.order']

        for order in self:
            if not order.vat_api_eligible:
                skipped_not_eligible |= order
            else:
                unmarked |= order

        if unmarked:
            unmarked._vat_management_check_eligible_write({'vat_api_eligible': False})
            unmarked.write({'vat_api_eligible': False})

        message_parts = []
        if unmarked:
            message_parts.append(_('%d unmarked') % len(unmarked))
        if skipped_not_eligible:
            message_parts.append(_('%d skipped (not eligible)') % len(skipped_not_eligible))

        if not message_parts:
            message = _('No purchase orders were updated.')
            notification_type = 'warning'
        else:
            message = ', '.join(message_parts) + '.'
            notification_type = 'success' if unmarked else 'warning'

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Unmark VAT API Eligible'),
                'message': message,
                'type': notification_type,
                'sticky': False,
            },
        }
