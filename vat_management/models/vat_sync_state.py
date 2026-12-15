# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import SUPERUSER_ID, api, fields, models, _
from odoo.exceptions import AccessError, UserError
from odoo.tools.float_utils import float_round

from odoo.addons.vat_management.models.vat_api_http import (
    KEY_PARTS,
    TARGET_MODELS,
    payload_hash,
    row_key,
    unit_identifier_value,
)
from odoo.addons.vat_management.models.vat_sync_constants import (
    STATE_CANCEL,
    STATE_OPEN,
    SYNC_UPSTREAM,
)
from odoo.addons.vat_management.models.vat_sync_presend import check_presend
from odoo.addons.vat_management.models.vat_api_http import product_vat_code


class VatSyncState(models.Model):
    _name = 'vat.sync.state'
    _description = 'VAT Sync Record State (Phase 2)'
    _rec_name = 'record_name'
    _order = 'order_date, order_id, id'

    target = fields.Selection(selection=list(TARGET_MODELS), required=True, index=True)
    res_model = fields.Char(string='Odoo Model', required=True, index=True)
    res_id = fields.Integer(string='Record ID', required=True, index=True)
    sub_key = fields.Char(string='Sub Key', default='', index=True)
    record_name = fields.Char(string='Record', readonly=True)
    doc_key = fields.Char(string='Document Key', index=True)
    group_key = fields.Char(string='Group Key', index=True)
    order_date = fields.Date(string='Order Date', index=True)
    order_id = fields.Integer(string='Order ID', index=True, default=0)
    status = fields.Selection(
        [
            ('pending', 'Pending'),
            ('changed', 'Changed'),
            ('waiting_dep', 'Waiting Dependency'),
            ('held', 'Held'),
            ('cancel', 'Cancelled'),
            ('sent_ok', 'Sent OK'),
            ('unknown', 'Unknown'),
        ],
        default='pending',
        required=True,
        index=True,
    )
    hold_code = fields.Char(string='Hold Code', index=True)
    hold_detail = fields.Text(string='Hold Detail')
    payload_hash = fields.Char(string='Payload Hash', readonly=True)
    last_sent_hash = fields.Char(string='Last Sent Hash', readonly=True)
    first_eligible_at = fields.Datetime(string='First Eligible At', readonly=True)
    last_attempt_at = fields.Datetime(string='Last Attempt At', readonly=True)
    sent_at = fields.Datetime(string='Sent At', readonly=True)
    sent_unit_price = fields.Float(
        string='Sent Unit Price',
        digits=(16, 2),
        readonly=True,
        help='POST body UNIT_PRICE at last successful send (sale/purchase).',
    )
    sent_product_qty = fields.Float(
        string='Sent Product Qty',
        digits=(16, 2),
        readonly=True,
        help='POST body PRODUCT_QTY (sale) or RECEIVE_QTY (purchase) at last successful send.',
    )
    sent_line_amount = fields.Float(
        string='Sent Line Amount',
        digits=(16, 2),
        readonly=True,
        help='Sent unit price × sent qty at last successful POST.',
    )
    sent_price_snapshot = fields.Boolean(
        string='Sent Price Snapshot',
        default=False,
        readonly=True,
        help='True when sent unit/qty/amount were stored from the POST body.',
    )
    attempts = fields.Integer(string='Attempts', default=0, readonly=True)
    last_request_id = fields.Char(string='Last API Request ID', readonly=True)
    last_api_code = fields.Char(string='Last API Code', readonly=True)
    drain_run_id = fields.Many2one('vat.sync.drain.run', string='Drain Run', ondelete='set null')

    _sql_constraints = [
        (
            'vat_sync_state_uniq',
            'unique(target, res_model, res_id, sub_key)',
            'One sync state row per target and source record.',
        ),
    ]

    @api.model
    def _res_model_for_target(self, target):
        if target in ('sale', 'purchase'):
            config = self.env['vat.api.config'].sudo().search(
                [('active', '=', True)], limit=1,
            )
            if config and config.sync_phase2_grain_states:
                return 'stock.picking'
        wizard = self.env['vat.data.send.wizard'].new({'target_model': target})
        model_name, _domain = wizard._get_source_model_and_domain()
        return model_name

    @api.model
    def upsert_scoped_records(self, target, res_model, record_ids, sub_key='', mark_sent_ok=False):
        """Upsert sync state for scoped test sends (explicit res_model, e.g. stock.move.line)."""
        if not record_ids:
            return self.browse()
        rows = self.sudo()._upsert_from_records_impl(target, res_model, record_ids, sub_key=sub_key)
        if mark_sent_ok:
            wizard = self.env['vat.data.send.wizard'].sudo().new({'target_model': target})
            for state in rows:
                row, _err = state._prepare_row_for_scoped(wizard, res_model)
                if row:
                    state.mark_sent_ok(row)
        return rows

    @api.model
    def upsert_from_records(self, target, record_ids, sub_key=''):
        """Create or refresh state rows when masters/transactions are scheduled."""
        if not record_ids:
            return self.browse()
        res_model = self._res_model_for_target(target)
        return self.sudo()._upsert_from_records_impl(target, res_model, record_ids, sub_key=sub_key)

    @api.model
    def _upsert_from_records_impl(self, target, res_model, record_ids, sub_key=''):
        if not record_ids:
            return self.browse()
        records = self.env[res_model].sudo().browse(record_ids).exists()
        existing = {
            (row.res_id, row.sub_key or ''): row
            for row in self.search([
                ('target', '=', target),
                ('res_model', '=', res_model),
                ('res_id', 'in', records.ids),
            ])
        }
        result = self.browse()
        now = fields.Datetime.now()
        for record in records.sorted(key=lambda r: r.id):
            key = (record.id, sub_key or '')
            vals = self._vals_from_scoped_record(target, res_model, record, sub_key)
            row = existing.get(key)
            if row:
                if row.status in STATE_CANCEL:
                    vals['status'] = 'cancel'
                elif row.status == 'sent_ok' and vals.get('payload_hash') and vals['payload_hash'] != row.last_sent_hash:
                    vals['status'] = 'changed'
                elif row.status in ('held', 'waiting_dep'):
                    vals.setdefault('status', 'pending')
                row.write(vals)
            else:
                vals.setdefault('status', 'pending')
                vals.setdefault('first_eligible_at', now)
                row = self.create(vals)
            result |= row
        return result

    @api.model
    def _vals_from_record(self, target, res_model, record, sub_key):
        return self._vals_from_scoped_record(target, res_model, record, sub_key)

    @api.model
    def _vals_from_scoped_record(self, target, res_model, record, sub_key):
        order_date, order_id, group_key, doc_key = self._sort_keys(
            target, record, sub_key=sub_key,
        )
        wizard = self.env['vat.data.send.wizard'].sudo().new({'target_model': target})
        try:
            if target == 'sale' and res_model == 'stock.move.line':
                row = wizard._prepare_sale_row(record)
            elif target == 'purchase' and res_model == 'stock.move.line':
                row = wizard._prepare_purchase_row(record)
            elif target == 'sale' and res_model == 'stock.picking':
                Grain = self.env['vat.transaction.grain']
                product = Grain._product_for_code_on_picking(record, sub_key)
                full_lines = Grain.full_send_lines_for_grain(
                    'sale', record, product, wizard,
                )
                row = wizard._prepare_sale_row_for_move_line_group(full_lines)
            elif target == 'purchase' and res_model == 'stock.picking':
                Grain = self.env['vat.transaction.grain']
                product = Grain._product_for_code_on_picking(record, sub_key)
                full_lines = Grain.full_send_lines_for_grain(
                    'purchase', record, product, wizard,
                )
                row = wizard._prepare_purchase_row_for_move_line_group(full_lines)
            else:
                row = getattr(wizard, '_prepare_%s_row' % target)(record)
        except UserError:
            row = {}
        except Exception:
            row = {}
        record_name = record.display_name
        if res_model == 'stock.picking' and sub_key:
            record_name = '%s | %s' % (record.display_name, sub_key)
        return {
            'target': target,
            'res_model': res_model,
            'res_id': record.id,
            'sub_key': sub_key or '',
            'record_name': record_name,
            'doc_key': doc_key,
            'group_key': group_key,
            'order_date': order_date,
            'order_id': order_id,
            'payload_hash': payload_hash(row) if row else False,
        }

    @api.model
    def _sort_keys(self, target, record, sub_key=''):
        order_date = False
        order_id = record.id
        group_key = str(record.id)
        doc_key = row_key(target, {}) or str(record.id)
        if record._name == 'stock.picking' and target in ('sale', 'purchase') and sub_key:
            order_date = (
                fields.Date.to_date(record.date_done) if record.date_done else False
            )
            group_key = record.name or str(record.id)
            wizard = self.env['vat.data.send.wizard'].new({'target_model': target})
            Grain = self.env['vat.transaction.grain']
            product = Grain._product_for_code_on_picking(record, sub_key)
            full_lines = Grain.full_send_lines_for_grain(
                target, record, product, wizard,
            )
            try:
                if target == 'sale':
                    row = wizard._prepare_sale_row_for_move_line_group(full_lines)
                else:
                    row = wizard._prepare_purchase_row_for_move_line_group(full_lines)
                doc_key = row_key(target, row) or '%s:%s' % (record.id, sub_key)
            except Exception:
                doc_key = '%s:%s' % (record.id, sub_key)
            order_id = record.id
        elif record._name == 'stock.move.line' and target == 'sale':
            picking = record.picking_id
            order_date = fields.Date.to_date(picking.date_done) if picking.date_done else False
            group_key = picking.name or str(picking.id)
            wizard = self.env['vat.data.send.wizard'].new({'target_model': target})
            try:
                row = wizard._prepare_sale_row(record)
                doc_key = row_key(target, row) or str(record.id)
            except Exception:
                doc_key = str(record.id)
        elif record._name == 'stock.move.line' and target == 'purchase':
            picking = record.picking_id
            order_date = fields.Date.to_date(picking.date_done) if picking.date_done else False
            group_key = picking.name or str(picking.id)
            wizard = self.env['vat.data.send.wizard'].new({'target_model': target})
            try:
                row = wizard._prepare_purchase_row(record)
                doc_key = row_key(target, row) or str(record.id)
            except Exception:
                doc_key = str(record.id)
        elif record._name == 'account.move.line':
            move = record.move_id
            order_date = move.invoice_date or move.date
            group_key = move.name or str(move.id)
            doc_key = group_key
        elif record._name == 'purchase.order.line':
            order = record.order_id
            order_date = order.date_order.date() if order.date_order else False
            group_key = order.name or str(order.id)
        elif 'write_date' in record._fields:
            order_date = fields.Date.to_date(record.write_date) if record.write_date else False
        return order_date, order_id, group_key, doc_key

    def _prepare_row_for_scoped(self, wizard, res_model):
        self.ensure_one()
        record = self.env[res_model].sudo().browse(self.res_id).exists()
        if not record:
            return None, _('Source record %s,%s no longer exists.') % (res_model, self.res_id)
        if self.target == 'sale' and res_model == 'stock.move.line':
            try:
                return wizard._prepare_sale_row(record), ''
            except UserError as exc:
                return None, str(exc)
        if self.target == 'purchase' and res_model == 'stock.move.line':
            try:
                return wizard._prepare_purchase_row(record), ''
            except UserError as exc:
                return None, str(exc)
        row = getattr(wizard, '_prepare_%s_row' % self.target)(record)
        return row, ''

    def _prepare_row(self, wizard=None):
        self.ensure_one()
        expected_model = self._res_model_for_target(self.target)
        if self.res_model != expected_model:
            return None, _(
                'Obsolete sync grain for %s: state is %s,%s but current mapping uses %s.'
            ) % (self.target, self.res_model, self.res_id, expected_model)
        record = self.env[self.res_model].sudo().browse(self.res_id).exists()
        if not record:
            return None, _('Source record %s,%s no longer exists.') % (self.res_model, self.res_id)
        wizard = wizard or self.env['vat.data.send.wizard'].sudo().new({
            'target_model': self.target,
            'sale_date_from': False,
            'sale_date_to': False,
        })
        if not wizard._record_matches_send_eligibility(record, exclude_synced=False):
            return None, _(
                'Record %s is outside the VAT send domain for target "%s".'
            ) % (record.display_name, self.target)
        if self.target == 'sale' and self.res_model == 'stock.move.line':
            try:
                return wizard._prepare_sale_row(record), ''
            except UserError as exc:
                return None, str(exc)
        if self.target == 'purchase' and self.res_model == 'stock.move.line':
            try:
                return wizard._prepare_purchase_row(record), ''
            except UserError as exc:
                return None, str(exc)
        if self.target == 'sale' and self.res_model == 'stock.picking':
            Grain = self.env['vat.transaction.grain']
            product = Grain._product_for_code_on_picking(record, self.sub_key)
            full_lines = Grain.full_send_lines_for_grain(
                'sale', record, product, wizard,
            )
            try:
                return wizard._prepare_sale_row_for_move_line_group(full_lines), ''
            except UserError as exc:
                return None, str(exc)
        if self.target == 'purchase' and self.res_model == 'stock.picking':
            Grain = self.env['vat.transaction.grain']
            product = Grain._product_for_code_on_picking(record, self.sub_key)
            full_lines = Grain.full_send_lines_for_grain(
                'purchase', record, product, wizard,
            )
            try:
                return wizard._prepare_purchase_row_for_move_line_group(full_lines), ''
            except UserError as exc:
                return None, str(exc)
        row = getattr(wizard, '_prepare_%s_row' % self.target)(record)
        if self.target in ('product', 'raw_material') and record._name == 'product.product':
            if record.uom_id:
                field = 'UNITID' if self.target == 'product' else 'MAT_UNITID'
                row[field] = unit_identifier_value(record.uom_id)
        return row, ''

    def run_presend_checks(self, row):
        self.ensure_one()
        return check_presend(self, row)

    def _check_duplicate_code(self, row):
        self.ensure_one()
        parts = KEY_PARTS.get(self.target) or ()
        if not parts:
            return ''
        field = parts[0]
        raw = row.get(field)
        if raw is None:
            return ''
        code = str(raw).strip()
        if not code:
            return ''
        res_model = self._res_model_for_target(self.target)
        wizard = self.env['vat.data.send.wizard'].new({
            'target_model': self.target,
            'sale_date_from': False,
            'sale_date_to': False,
        })
        # Same business filters as the send, without the active filter, so an
        # archived row that still holds the code is still a duplicate.
        # Include already-synced partners so duplicate codes stay detectable.
        model_name, domain = wizard._get_source_model_and_domain(exclude_synced=False)
        if model_name != res_model:
            return ''
        peers = self.env[model_name].sudo().with_context(active_test=False).search(domain)
        if self.target in ('customer', 'supplier'):
            matches = peers.filtered(
                lambda p: (p.partner_code or '').strip().upper() == code.upper()
            )
        elif self.target in ('product', 'raw_material'):
            matches = peers.filtered(
                lambda p: (product_vat_code(p) or '').strip().upper() == code.upper()
            )
        elif self.target == 'unit':
            matches = peers.filtered(
                lambda u: str(u.unique_identifier or '').strip() == code
            )
        elif self.target == 'branch':
            matches = peers.filtered(
                lambda loc: (loc.store_no or '').strip().upper() == code.upper()
            )
        else:
            return ''
        matches = matches.filtered(lambda r: r.id != self.res_id)
        if len(matches) > 0:
            return _('Code "%s" is also used on %d other record(s), e.g. %s.') % (
                code, len(matches), matches[0].display_name,
            )
        return ''

    def _check_upstream(self):
        self.ensure_one()
        for upstream_target in SYNC_UPSTREAM.get(self.target, ()):
            if not self._upstream_target_sent(upstream_target):
                return _('Waiting for target "%s" to reach Sent OK for dependencies.') % upstream_target
        return ''

    def _upstream_target_sent(self, upstream_target):
        """True when no open failure on upstream for this record's dependencies (simplified)."""
        State = self.env['vat.sync.state'].sudo()
        blocking = State.search_count([
            ('target', '=', upstream_target),
            ('status', 'in', ('held', 'waiting_dep', 'unknown')),
        ])
        if blocking:
            return False
        pending = State.search_count([
            ('target', '=', upstream_target),
            ('status', 'in', ('pending', 'changed')),
        ])
        return pending == 0

    def _check_cancel_access(self):
        if (
            self.env.uid != SUPERUSER_ID
            and not self.env.user.has_group('vat_management.group_vat_manager')
        ):
            raise AccessError(_('Only VAT managers can cancel sync state rows.'))

    def _cancel_sync_states(self, states, reason_suffix=''):
        """Move rows to ``cancel`` (permanent pipeline exit; populate will not revive)."""
        cancellable = states.filtered(
            lambda row: row.status not in ('sent_ok', 'cancel'),
        )
        skipped = states - cancellable
        if not cancellable:
            return cancellable, skipped
        user_name = self.env.user.display_name
        detail = _(
            'Cancelled from VAT sync pipeline (excluded from drain, populate '
            'revive, and retest reset). By %s.'
        ) % user_name
        if reason_suffix:
            detail = '%s %s' % (detail, reason_suffix)
        cancellable.sudo().write({
            'status': 'cancel',
            'hold_code': False,
            'hold_detail': detail[:4000],
            'last_attempt_at': fields.Datetime.now(),
        })
        return cancellable, skipped

    def action_cancel_selected(self):
        """Cancel selected rows (not ``sent_ok`` / already ``cancel``)."""
        self._check_cancel_access()
        cancelled, skipped = self._cancel_sync_states(self)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Sync state cancelled'),
                'message': _(
                    '%s row(s) cancelled. %s row(s) skipped '
                    '(already cancelled or sent_ok).'
                ) % (len(cancelled), len(skipped)),
                'type': 'success',
                'sticky': False,
            },
        }

    def action_cancel_all_non_sent_for_targets(self):
        """Cancel every non-``sent_ok`` row for target(s) of the selection."""
        self._check_cancel_access()
        if not self:
            raise UserError(_('Select at least one sync state row to choose target(s).'))
        targets = list(set(self.mapped('target')))
        State = self.env['vat.sync.state'].sudo()
        to_cancel = State.search([
            ('target', 'in', targets),
            ('status', '!=', 'sent_ok'),
            ('status', '!=', 'cancel'),
        ])
        target_labels = ', '.join(targets)
        cancelled, skipped = State.browse()._cancel_sync_states(
            to_cancel,
            reason_suffix=_('Bulk cancel for target(s): %s.') % target_labels,
        )
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Target pipeline cancelled'),
                'message': _(
                    'Cancelled %s row(s) for target(s) %s. '
                    'sent_ok rows were kept.'
                ) % (len(cancelled), target_labels),
                'type': 'warning',
                'sticky': True,
            },
        }

    def mark_held(self, hold_code, detail, dependency_root=None):
        self.ensure_one()
        detail_text = detail or ''
        if dependency_root:
            detail_text = '%s (root: %s)' % (detail_text, dependency_root)
        self.write({
            'status': 'held',
            'hold_code': hold_code,
            'hold_detail': detail_text[:4000],
            'last_attempt_at': fields.Datetime.now(),
        })
        self._propagate_dependency_held()

    def _propagate_dependency_held(self):
        """Mark downstream targets waiting on this record (same business key hint)."""
        self.ensure_one()
        State = self.env['vat.sync.state'].sudo()
        doc = self.doc_key or str(self.res_id)
        dependents = State.search([
            ('id', '!=', self.id),
            ('status', 'in', ('pending', 'changed', 'waiting_dep')),
            ('target', '!=', self.target),
        ])
        for dep in dependents:
            if self.target not in SYNC_UPSTREAM.get(dep.target, ()):
                continue
            dep.write({
                'status': 'held',
                'hold_code': 'DEPENDENCY_HELD',
                'hold_detail': _('Blocked because %s %s is held (%s).') % (
                    self.target, doc, self.hold_code,
                )[:4000],
                'last_attempt_at': fields.Datetime.now(),
            })

    @api.model
    def _sent_snapshot_qty_key(self, target):
        if target == 'purchase':
            return 'RECEIVE_QTY'
        if target == 'sale':
            return 'PRODUCT_QTY'
        return None

    @api.model
    def _sent_snapshot_vals_from_row(self, target, row):
        """Extract stored price/qty fields from a sale or purchase POST row dict."""
        if not row:
            return {}
        qty_key = self._sent_snapshot_qty_key(target)
        if not qty_key:
            return {}
        unit_price = float(row.get('UNIT_PRICE') or 0.0)
        product_qty = float(row.get(qty_key) or 0.0)
        return {
            'sent_unit_price': float_round(unit_price, precision_digits=2),
            'sent_product_qty': float_round(product_qty, precision_digits=2),
            'sent_line_amount': float_round(
                unit_price * product_qty,
                precision_digits=2,
            ),
            'sent_price_snapshot': True,
        }

    @api.model
    def _sale_sent_snapshot_vals_from_row(self, row):
        return self._sent_snapshot_vals_from_row('sale', row)

    def write_sent_snapshot_from_row(self, row, only_if_missing=False):
        """Persist sent unit/qty/amount from the row that was (or would be) POSTed."""
        for state in self.filtered(lambda item: item.target in ('sale', 'purchase')):
            if only_if_missing and state.sent_price_snapshot:
                continue
            snapshot = self._sent_snapshot_vals_from_row(state.target, row)
            if snapshot:
                state.write(snapshot)

    def write_sale_sent_snapshot_from_row(self, row, only_if_missing=False):
        """Backward-compatible alias; only updates sale target rows."""
        self.filtered(lambda item: item.target == 'sale').write_sent_snapshot_from_row(
            row, only_if_missing=only_if_missing,
        )

    @api.model
    def _transaction_sent_state_by_line_ids(self, target, line_ids):
        """Map ``stock.move.line`` id → latest ``sent_ok`` state for target."""
        if not line_ids or target not in ('sale', 'purchase'):
            return {}
        states = self.sudo().search([
            ('target', '=', target),
            ('res_model', '=', 'stock.move.line'),
            ('res_id', 'in', list(line_ids)),
            ('status', '=', 'sent_ok'),
        ])
        by_line = {}
        for state in states:
            previous = by_line.get(state.res_id)
            if not previous or (
                state.sent_at
                and (not previous.sent_at or state.sent_at > previous.sent_at)
            ):
                by_line[state.res_id] = state
        return by_line

    @api.model
    def _sale_sent_state_by_line_ids(self, line_ids):
        return self._transaction_sent_state_by_line_ids('sale', line_ids)

    @api.model
    def _purchase_sent_state_by_line_ids(self, line_ids):
        return self._transaction_sent_state_by_line_ids('purchase', line_ids)

    @api.model
    def _backfill_sent_snapshots_for_target(self, target):
        if target not in ('sale', 'purchase'):
            return 0
        states = self.sudo().search([
            ('target', '=', target),
            ('res_model', '=', 'stock.move.line'),
            ('status', '=', 'sent_ok'),
            ('sent_price_snapshot', '=', False),
        ])
        wizard = self.env['vat.data.send.wizard'].sudo().new({'target_model': target})
        updated = 0
        prepare = (
            wizard._prepare_sale_row
            if target == 'sale'
            else wizard._prepare_purchase_row
        )
        for state in states:
            line = self.env['stock.move.line'].sudo().browse(state.res_id).exists()
            if not line:
                continue
            try:
                row = prepare(line)
            except UserError:
                continue
            state.write_sent_snapshot_from_row(row)
            updated += 1
        return updated

    @api.model
    def action_backfill_sale_sent_prices(self):
        """Fill sale/purchase snapshots on sent_ok rows that predate storage (best effort)."""
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can backfill VAT sync flags.'))
        sale_updated = self._backfill_sent_snapshots_for_target('sale')
        purchase_updated = self._backfill_sent_snapshots_for_target('purchase')
        updated = sale_updated + purchase_updated
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('VAT sent price backfill'),
                'message': _(
                    'Stored sent unit price/qty on %(total)s sync state row(s) '
                    '(%(sale)s sale, %(purchase)s purchase; from current mapper — '
                    'may differ from original POST if master/PO prices changed).'
                ) % {
                    'total': updated,
                    'sale': sale_updated,
                    'purchase': purchase_updated,
                },
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }

    def _grain_sync_ok_lines(self, row):
        """Move lines to mark sale_sync_ok / purchase_sync_ok after HTTP success."""
        self.ensure_one()
        MoveLine = self.env['stock.move.line'].sudo()
        Grain = self.env['vat.transaction.grain']
        wizard = self.env['vat.data.send.wizard'].sudo().new({
            'target_model': self.target,
        })
        lines = MoveLine.browse()
        if self.res_model == 'stock.move.line' and self.res_id:
            line = MoveLine.browse(self.res_id).exists()
            if line:
                if self.target == 'sale':
                    lines = wizard._vat_sale_move_lines_same_row(
                        line.picking_id.move_line_ids, product=line.product_id,
                    )
                else:
                    lines = wizard._vat_purchase_move_lines_same_row(
                        line.picking_id.move_line_ids, product=line.product_id,
                    )
                if Grain.grain_complete_qty():
                    lines = Grain.full_send_lines_for_grain(
                        self.target, line.picking_id, line.product_id, wizard,
                    )
                if not lines:
                    lines = line
        elif self.res_model == 'stock.picking' and self.res_id and self.sub_key:
            picking = self.env['stock.picking'].browse(self.res_id).exists()
            product = Grain._product_for_code_on_picking(picking, self.sub_key)
            lines = Grain.full_send_lines_for_grain(
                self.target, picking, product, wizard,
            )
        if (
            lines
            and Grain.sync_ok_requires_qty_match()
            and not Grain.posted_qty_matches_grain(self.target, row, lines)
        ):
            return MoveLine.browse()
        return lines

    def mark_sent_ok(self, row, request_id=None, api_code=None):
        self.ensure_one()
        current_hash = payload_hash(row)
        vals = {
            'status': 'sent_ok',
            'payload_hash': current_hash,
            'last_sent_hash': current_hash,
            'hold_code': False,
            'hold_detail': False,
            'sent_at': fields.Datetime.now(),
            'last_attempt_at': fields.Datetime.now(),
            'last_request_id': request_id or False,
            'last_api_code': api_code or False,
            'attempts': 0,
        }
        if self.target in ('sale', 'purchase'):
            vals.update(self._sent_snapshot_vals_from_row(self.target, row))
        self.write(vals)
        self.env['vat.api.sent.code'].sudo().mark_codes(self.target, [row_key(self.target, row)])
        if self.target in ('customer', 'supplier'):
            partners = self.env['res.partner']
            if self.res_model == 'res.partner' and self.res_id:
                partners = partners.browse(self.res_id).exists()
            if partners:
                partners._vat_set_sync_ok_partners(self.target, partners)
            else:
                partners._vat_set_sync_ok_by_codes(
                    self.target, [row_key(self.target, row)],
                )
        elif self.target == 'sale':
            MoveLine = self.env['stock.move.line']
            lines = self._grain_sync_ok_lines(row)
            Grain = self.env['vat.transaction.grain']
            if lines:
                MoveLine._vat_set_sale_sync_ok_lines(lines)
            elif not Grain.sync_ok_requires_qty_match():
                MoveLine._vat_set_sale_sync_ok_by_codes([row_key(self.target, row)])
        elif self.target == 'purchase':
            MoveLine = self.env['stock.move.line']
            lines = self._grain_sync_ok_lines(row)
            Grain = self.env['vat.transaction.grain']
            if lines:
                MoveLine._vat_set_purchase_sync_ok_lines(lines)
            elif not Grain.sync_ok_requires_qty_match():
                MoveLine._vat_set_purchase_sync_ok_by_codes([row_key(self.target, row)])
        elif self.target == 'unit':
            Uom = self.env['uom.uom']
            uoms = Uom.browse()
            if self.res_model == 'uom.uom' and self.res_id:
                uoms = Uom.browse(self.res_id).exists()
            if uoms:
                Uom._vat_set_unit_sync_ok_uoms(uoms)
            else:
                Uom._vat_set_unit_sync_ok_by_codes([row_key(self.target, row)])
        elif self.target == 'branch':
            Location = self.env['stock.location']
            locations = Location.browse()
            if self.res_model == 'stock.location' and self.res_id:
                locations = Location.browse(self.res_id).exists()
            if locations:
                Location._vat_set_branch_sync_ok_locations(locations)
            else:
                Location._vat_set_branch_sync_ok_by_codes([row_key(self.target, row)])
        elif self.target in ('product', 'raw_material'):
            Product = self.env['product.product']
            products = Product.browse()
            if self.res_model == 'product.product' and self.res_id:
                products = Product.browse(self.res_id).exists()
            if products:
                Product._vat_set_sync_ok_products(self.target, products)
            else:
                Product._vat_set_sync_ok_by_codes(
                    self.target, [row_key(self.target, row)],
                )

    def mark_unknown(self, detail, request_id=None):
        self.ensure_one()
        self.write({
            'status': 'unknown',
            'hold_detail': (detail or '')[:4000],
            'last_attempt_at': fields.Datetime.now(),
            'last_request_id': request_id or False,
            'attempts': self.attempts + 1,
        })

    def mark_pending_again(self):
        blocked = self.filtered(lambda row: row.status in STATE_CANCEL)
        if blocked:
            raise UserError(_('Cancelled sync state cannot be set pending again.'))
        self.write({'status': 'pending', 'hold_code': False, 'hold_detail': False})

    def reset_for_retest(self):
        """Testing: queue rows for another Phase 2 drain POST (not for production)."""
        blocked = self.filtered(lambda row: row.status in STATE_CANCEL)
        if blocked:
            raise UserError(_('Cancelled sync state cannot be reset for retest.'))
        self.write({
            'status': 'pending',
            'hold_code': False,
            'hold_detail': False,
            'last_sent_hash': False,
            'last_api_code': False,
            'last_request_id': False,
            'attempts': 0,
            'sent_unit_price': 0.0,
            'sent_product_qty': 0.0,
            'sent_line_amount': 0.0,
            'sent_price_snapshot': False,
        })

    @api.model
    def reset_target_for_retest(self, target):
        """Reset all sync state rows for one VAT target (testing)."""
        states = self.search([
            ('target', '=', target),
            ('status', '!=', 'cancel'),
        ])
        states.reset_for_retest()
        return len(states)

    @api.model
    def init(self):
        """Migrate legacy manual retire rows to ``cancel``."""
        self.env.cr.execute(
            """
            UPDATE vat_sync_state
               SET status = 'cancel',
                   hold_code = NULL
             WHERE status = 'held'
               AND hold_code = 'H-RETIRE'
            """
        )

    @api.model
    def reset_all_targets_for_retest(self):
        """Reset sync state for every VAT target (testing)."""
        total = 0
        for target, _label in TARGET_MODELS:
            total += self.reset_target_for_retest(target)
        return total

    @api.model
    def _retire_obsolete_grain_states(self, target):
        """Hold open state rows whose res_model no longer matches the target grain."""
        expected = self._res_model_for_target(target)
        obsolete = self.search([
            ('target', '=', target),
            ('res_model', '!=', expected),
            ('status', 'in', list(STATE_OPEN)),
        ])
        if obsolete:
            obsolete.write({
                'status': 'held',
                'hold_code': 'H-GRAIN',
                'hold_detail': _(
                    'Retired: %s grain moved to %s; this row was %s.'
                ) % (target, expected, obsolete[0].res_model),
                'last_attempt_at': fields.Datetime.now(),
            })
        return obsolete

    @api.model
    def _retire_states_outside_send_domain(self, target):
        """Hold open sync rows whose source record is outside wizard send eligibility.

        Sale/purchase wizard fields default to the current calendar month. Retire
        must clear those dates so prior-month open states are not falsely marked
        H-DOMAIN (which aborted Phase 2 continuation drains after the first
        batch_limit chunk).
        """
        wizard_vals = {
            'target_model': target,
            'sale_date_from': False,
            'sale_date_to': False,
        }
        wizard = self.env['vat.data.send.wizard'].sudo().new(wizard_vals)
        expected = self._res_model_for_target(target)
        model_name, domain = wizard._eligibility_search_domain(exclude_synced=False)
        if model_name != expected and not (
            expected == 'stock.picking' and model_name == 'stock.move.line'
            and target in ('sale', 'purchase')
        ):
            return self.browse()
        allowed_records = wizard._source_record_env(model_name).search(domain)
        if expected == 'stock.picking' and model_name == 'stock.move.line':
            allowed = set(allowed_records.mapped('picking_id').ids)
        else:
            allowed = set(allowed_records.ids)
        outside = self.search([
            ('target', '=', target),
            ('res_model', '=', expected),
            ('status', 'in', list(STATE_OPEN)),
        ]).filtered(lambda row: row.res_id not in allowed)
        if outside:
            outside.write({
                'status': 'held',
                'hold_code': 'H-DOMAIN',
                'hold_detail': _(
                    'Outside VAT send domain for %s (e.g. missing finished-goods tag).'
                ) % target,
                'last_attempt_at': fields.Datetime.now(),
            })
        return outside

    @api.model
    def _reconcile_branch_sync_ok_from_sent_states(self, target):
        if target != 'branch':
            return self.env['stock.location'].browse()
        Location = self.env['stock.location'].sudo()
        states = self.search([
            ('target', '=', 'branch'),
            ('status', '=', 'sent_ok'),
            ('res_model', '=', 'stock.location'),
        ])
        locations = Location.browse(states.mapped('res_id')).exists()
        return Location._vat_set_branch_sync_ok_locations(locations)

    def _reconcile_partner_sync_ok_from_sent_states(self, target):
        """Set customer/supplier sync_ok when Phase 2 state is already sent_ok."""
        if target not in ('customer', 'supplier'):
            return self.env['res.partner'].browse()
        Partner = self.env['res.partner'].sudo()
        states = self.search([
            ('target', '=', target),
            ('status', '=', 'sent_ok'),
            ('res_model', '=', 'res.partner'),
        ])
        partners = Partner.browse(states.mapped('res_id')).exists()
        return Partner._vat_set_sync_ok_partners(target, partners)

    @api.model
    def populate_from_wizard_domain(
        self, target, limit=0, sale_date_from=False, sale_date_to=False,
    ):
        """INSERT-style populate for a drain run (stable id order)."""
        self._retire_obsolete_grain_states(target)
        self._retire_states_outside_send_domain(target)
        self._reconcile_partner_sync_ok_from_sent_states(target)
        self._reconcile_branch_sync_ok_from_sent_states(target)
        wizard_vals = {'target_model': target}
        if sale_date_from and sale_date_to:
            wizard_vals['sale_date_from'] = sale_date_from
            wizard_vals['sale_date_to'] = sale_date_to
        wizard = self.env['vat.data.send.wizard'].sudo().new(wizard_vals)
        model_name, domain = wizard._source_search_domain()
        records = wizard._source_record_env(model_name).search(
            domain, order='id', limit=limit or None,
        )
        Grain = self.env['vat.transaction.grain']
        if Grain.uses_grain_states(target):
            code_fn = (
                wizard._vat_sale_product_code_key
                if target == 'sale'
                else wizard._vat_purchase_product_code_key
            )
            grains = {}
            for line in records:
                if line.qty_done <= 0 or not line.product_id:
                    continue
                code = code_fn(line)
                if not code:
                    continue
                key = (line.picking_id.id, code)
                grains[key] = True
            result = self.browse()
            for picking_id, code in sorted(grains.keys()):
                result |= self.upsert_scoped_records(
                    target, 'stock.picking', [picking_id], sub_key=code,
                )
            return result
        return self.upsert_from_records(target, records.ids)
