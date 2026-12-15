# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError

from odoo.addons.vat_management.models.vat_api_http import TARGET_MODELS
from odoo.addons.vat_management.models.vat_sync_constants import SYNC_TARGET_ORDER


class VatSyncGate(models.Model):
    _name = 'vat.sync.gate'
    _description = 'VAT Sync Target Gate (Phase 2)'
    _order = 'target'

    target = fields.Selection(
        selection=list(TARGET_MODELS),
        string='Target',
        required=True,
        index=True,
    )
    status = fields.Selection(
        [('open', 'Open'), ('blocked', 'Blocked')],
        string='Status',
        default='open',
        required=True,
        index=True,
    )
    reason_code = fields.Char(string='Reason Code', readonly=True)
    blocked_since = fields.Datetime(string='Blocked Since', readonly=True)
    drain_run_id = fields.Many2one('vat.sync.drain.run', string='Drain Run', readonly=True, ondelete='set null')
    rejected_state_ids = fields.Text(
        string='Rejected State IDs',
        readonly=True,
        help='Comma-separated vat.sync.state ids from the failing chunk.',
    )
    api_request_id = fields.Char(string='API Request ID', readonly=True)
    last_error_detail = fields.Text(string='Last Error', readonly=True)
    next_retry_at = fields.Datetime(string='Next Retry At', readonly=True)
    attempts = fields.Integer(string='Block Attempts', readonly=True, default=0)
    resumed_by = fields.Many2one('res.users', string='Resumed By', readonly=True)
    resumed_at = fields.Datetime(string='Resumed At', readonly=True)
    resume_note = fields.Text(string='Resume Note', readonly=True)

    _sql_constraints = [
        ('vat_sync_gate_target_uniq', 'unique(target)', 'One gate per VAT target.'),
    ]

    @api.model
    def init_gates(self):
        """Ensure one gate row exists per VAT target (tests and post-init)."""
        for target in SYNC_TARGET_ORDER:
            self._gate_for(target)

    @api.model
    def _gate_for(self, target):
        """Return the singleton gate for `target`, creating it if missing.

        Gates are infrastructure (see post_init_hook). ACLs deny create for
        normal users; bootstrap with sudo so the send wizard and jobs work.
        """
        Gate = self.sudo()
        gate = Gate.search([('target', '=', target)], limit=1)
        if not gate:
            gate = Gate.create({'target': target, 'status': 'open'})
        return gate

    def is_open(self):
        self.ensure_one()
        return self.status == 'open'

    def action_block(self, reason_code, detail, request_id=None, state_ids=None, drain_run=None):
        self.ensure_one()
        self.write({
            'status': 'blocked',
            'reason_code': reason_code or 'BLOCKED',
            'blocked_since': fields.Datetime.now(),
            'last_error_detail': (detail or '')[:4000],
            'api_request_id': request_id or False,
            'rejected_state_ids': ','.join(str(i) for i in (state_ids or [])),
            'drain_run_id': drain_run.id if drain_run else False,
            'attempts': self.attempts + 1,
        })

    def action_resume(self):
        self._check_manager()
        note = self.env.context.get('resume_note') or ''
        if not note.strip():
            raise UserError(_('Enter a resume note (why it is safe to continue).'))
        self.write({
            'status': 'open',
            'reason_code': False,
            'blocked_since': False,
            'last_error_detail': False,
            'api_request_id': False,
            'rejected_state_ids': False,
            'next_retry_at': False,
            'resumed_by': self.env.user.id,
            'resumed_at': fields.Datetime.now(),
            'resume_note': note.strip(),
        })
        self.env['vat.sync.state'].search([
            ('target', '=', self.target),
            ('status', '=', 'held'),
        ]).mark_pending_again()
        return True

    def action_open_retest_reset_wizard(self):
        self.ensure_one()
        self._check_manager()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Reset sync state for retest'),
            'res_model': 'vat.sync.retest.reset.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_target': self.target},
        }

    def _check_manager(self):
        if not (self.env.su or self.env.user.has_group('vat_management.group_vat_manager')):
            raise AccessError(_('Only a VAT Manager can resume a sync gate.'))
