# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class AccountMove(models.Model):
    _inherit = 'account.move'

    vat_api_eligible = fields.Boolean(
        string='VAT API Eligible',
        default=False,
        copy=False,
        tracking=True,
    )
    vat_api_sent = fields.Boolean(
        string='VAT API Sent',
        default=False,
        copy=False,
        tracking=True,
    )

    @api.constrains('vat_api_sent', 'vat_api_eligible')
    def _check_vat_api_sent_requires_eligible(self):
        for move in self:
            if move.vat_api_sent and not move.vat_api_eligible:
                raise ValidationError(_(
                    'VAT API Sent can only be set when the journal entry is VAT API Eligible.'
                ))

    def _vat_management_check_eligible_write(self, vals):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can edit VAT API Eligible.'))

        if any(move.vat_api_sent for move in self):
            raise UserError(_(
                'VAT API Eligible cannot be changed after the entry has been sent to the VAT API.'
            ))

        if vals.get('vat_api_eligible') and any(move.state != 'posted' for move in self):
            raise UserError(_('Only posted journal entries can be marked as VAT API Eligible.'))

    def _vat_management_check_sent_write(self, vals):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can edit VAT API Sent.'))

        if vals.get('vat_api_sent') is False and any(move.vat_api_sent for move in self):
            raise UserError(_('VAT API Sent cannot be unset once it has been marked as sent.'))

        if vals.get('vat_api_sent'):
            for move in self:
                eligible = vals.get('vat_api_eligible', move.vat_api_eligible)
                if not eligible:
                    raise UserError(_(
                        'VAT API Sent can only be set when the journal entry is VAT API Eligible.'
                    ))

    def write(self, vals):
        vat_eligible_fields = {'vat_api_eligible'}
        vat_sent_fields = {'vat_api_sent'}
        if vat_eligible_fields & set(vals):
            self._vat_management_check_eligible_write(vals)
        if vat_sent_fields & set(vals):
            self._vat_management_check_sent_write(vals)
        result = super().write(vals)
        if set(vals) & {'state', 'invoice_line_ids'}:
            posted = self.filtered(lambda move: move.state == 'posted')
            if posted:
                posted._vat_sync_eligible_from_orders()
                posted.mapped(
                    'invoice_line_ids.sale_line_ids.move_ids.picking_id',
                )._vat_schedule_sale_credit()
                posted.mapped('invoice_line_ids.purchase_line_id.order_id')._vat_schedule_purchase()
        return result

    def _vat_linked_sale_pickings(self):
        pickings = self.mapped('invoice_line_ids.sale_line_ids.move_ids.picking_id')
        if self.reversed_entry_id:
            pickings |= self.reversed_entry_id.mapped(
                'invoice_line_ids.sale_line_ids.move_ids.picking_id',
            )
        return pickings.filtered(
            lambda picking: (
                picking.picking_type_id.code == 'outgoing' and picking.state == 'done'
            )
        )

    def _vat_linked_purchase_orders(self):
        return self.mapped('invoice_line_ids.purchase_line_id.order_id')

    @api.model
    def _vat_propagate_picking_eligible(self, moves, eligible):
        """Delivery toggles: mirror eligible on related posted moves (respect vat_api_sent)."""
        self._vat_propagate_order_eligible(moves, eligible)

    @api.model
    def _vat_propagate_order_eligible(self, moves, eligible):
        """SO/PO toggles: mirror eligible on related posted moves (respect vat_api_sent)."""
        if eligible:
            to_mark = moves.filtered(
                lambda move: move.state == 'posted'
                and not move.vat_api_sent
                and not move.vat_api_eligible
            )
            if to_mark:
                to_mark.with_context(vat_api_skip_sync=True).write({'vat_api_eligible': True})
        else:
            to_unmark = moves.filtered(
                lambda move: not move.vat_api_sent and move.vat_api_eligible
            )
            if to_unmark:
                to_unmark.with_context(vat_api_skip_sync=True).write({'vat_api_eligible': False})

    def _vat_sync_eligible_from_orders(self):
        """When a bill/invoice posts, mirror eligible from deliveries / PO."""
        for move in self:
            if move.vat_api_sent or move.vat_api_eligible:
                continue
            purchase_orders = move._vat_linked_purchase_orders()
            purchase_eligible = any(order.vat_api_eligible for order in purchase_orders)
            if purchase_eligible:
                move.with_context(vat_api_skip_sync=True).write({'vat_api_eligible': True})

    def action_toggle_vat_api_eligible(self):
        self.ensure_one()
        new_value = not self.vat_api_eligible
        self._vat_management_check_eligible_write({'vat_api_eligible': new_value})
        self.write({'vat_api_eligible': new_value})

    def action_set_vat_api_eligible(self):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can edit VAT API Eligible.'))

        marked = self.env['account.move']
        skipped_sent = self.env['account.move']
        skipped_eligible = self.env['account.move']
        skipped_not_posted = self.env['account.move']

        for move in self:
            if move.vat_api_sent:
                skipped_sent |= move
            elif move.vat_api_eligible:
                skipped_eligible |= move
            elif move.state != 'posted':
                skipped_not_posted |= move
            else:
                marked |= move

        if marked:
            marked._vat_management_check_eligible_write({'vat_api_eligible': True})
            marked.write({'vat_api_eligible': True})

        message_parts = []
        if marked:
            message_parts.append(_('%d marked') % len(marked))
        if skipped_sent:
            message_parts.append(_('%d skipped (already sent)') % len(skipped_sent))
        if skipped_eligible:
            message_parts.append(_('%d skipped (already eligible)') % len(skipped_eligible))
        if skipped_not_posted:
            message_parts.append(_('%d skipped (not posted)') % len(skipped_not_posted))

        if not message_parts:
            message = _('No journal entries were updated.')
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

        unmarked = self.env['account.move']
        skipped_sent = self.env['account.move']
        skipped_not_eligible = self.env['account.move']

        for move in self:
            if move.vat_api_sent:
                skipped_sent |= move
            elif not move.vat_api_eligible:
                skipped_not_eligible |= move
            else:
                unmarked |= move

        if unmarked:
            unmarked._vat_management_check_eligible_write({'vat_api_eligible': False})
            unmarked.write({'vat_api_eligible': False})

        message_parts = []
        if unmarked:
            message_parts.append(_('%d unmarked') % len(unmarked))
        if skipped_sent:
            message_parts.append(_('%d skipped (already sent)') % len(skipped_sent))
        if skipped_not_eligible:
            message_parts.append(_('%d skipped (not eligible)') % len(skipped_not_eligible))

        if not message_parts:
            message = _('No journal entries were updated.')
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
