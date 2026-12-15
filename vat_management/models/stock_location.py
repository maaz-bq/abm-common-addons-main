# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class StockLocation(models.Model):
    _inherit = 'stock.location'

    vat_sale_branch = fields.Boolean(
        string='VAT Sale Branch',
        default=False,
        copy=False,
        help='When set, this location is sent as BRANCHINFO master data and may '
             'supply BRANCHINFOID on sales/purchases (full Location No / store_no).',
    )
    branch_sync_ok = fields.Boolean(
        string='VAT Branch Sync OK',
        default=False,
        copy=False,
        help='True after a successful VAT API branch (BRANCHINFO) send.',
    )

    @api.model
    def _vat_set_branch_sync_ok_locations(self, locations):
        to_mark = locations.sudo().filtered(lambda loc: not loc.branch_sync_ok)
        if to_mark:
            to_mark.write({'branch_sync_ok': True})
        return to_mark

    @api.model
    def _vat_set_branch_sync_ok_by_codes(self, codes):
        """Mark locations sync_ok when VAT accepted their BRANCH_CODE values."""
        normalized = {
            (code or '').strip().upper()
            for code in codes
            if (code or '').strip()
        }
        if not normalized:
            return self.browse()
        candidates = self.sudo().with_context(active_test=False).search([
            ('vat_sale_branch', '=', True),
            ('branch_sync_ok', '=', False),
            ('store_no', '!=', False),
        ])
        locations = candidates.filtered(
            lambda loc: (loc.store_no or '').strip().upper() in normalized
        )
        return self._vat_set_branch_sync_ok_locations(locations)

    def action_open_vat_reset_branch_sync_ok(self):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can reset VAT sync flags.'))
        if not self:
            raise UserError(_('Select at least one stock location.'))
        branches = self.filtered('vat_sale_branch')
        if not branches:
            raise UserError(_(
                'Reset VAT Branch Sync OK applies to locations marked VAT Sale Branch. '
                'Select one or more such locations.'
            ))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Reset VAT Branch Sync OK'),
            'res_model': 'vat.branch.sync.reset.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_location_ids': [(6, 0, branches.ids)],
            },
        }

    def _action_vat_set_sale_branch(self, enabled):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can change VAT Sale Branch.'))
        if not self:
            raise UserError(_('Select at least one stock location.'))
        self.write({'vat_sale_branch': bool(enabled)})
        label = _('enabled') if enabled else _('disabled')
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('VAT Sale Branch'),
                'message': _('VAT Sale Branch %s on %s location(s).') % (label, len(self)),
                'type': 'success',
                'sticky': False,
            },
        }

    def action_vat_set_sale_branch_true(self):
        return self._action_vat_set_sale_branch(True)

    def action_vat_set_sale_branch_false(self):
        return self._action_vat_set_sale_branch(False)

    @api.model
    def action_vat_backfill_branch_sync_ok(self):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can backfill VAT sync flags.'))
        codes = self.env['vat.api.sent.code'].sudo().search([
            ('target_model', '=', 'branch'),
        ]).mapped('code')
        marked = self._vat_set_branch_sync_ok_by_codes(codes)
        states = self.env['vat.sync.state'].sudo().search([
            ('target', '=', 'branch'),
            ('status', '=', 'sent_ok'),
            ('res_model', '=', 'stock.location'),
        ])
        from_state = self._vat_set_branch_sync_ok_locations(
            self.browse(states.mapped('res_id')).exists(),
        )
        total = len(marked | from_state)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('VAT sync backfill'),
                'message': _(
                    'Set branch_sync_ok on %s location(s) from sent branch codes.'
                ) % total,
                'type': 'success',
                'sticky': False,
            },
        }
