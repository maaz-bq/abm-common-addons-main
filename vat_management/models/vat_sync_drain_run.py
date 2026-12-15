# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

import uuid

from odoo import api, fields, models, _
from odoo.exceptions import UserError

from odoo.addons.vat_management.models.vat_api_http import (
    TARGET_MODELS,
    body_size,
    payload_hash,
    row_key,
)
from odoo.addons.vat_management.models.vat_sync_constants import STATE_OPEN

VAT_SYNC_DRAIN_CHANNEL = 'vat_sync_drain'


class VatSyncDrainRun(models.Model):
    _name = 'vat.sync.drain.run'
    _description = 'VAT Phase 2 Drain Run'
    _order = 'id desc'

    name = fields.Char(string='Reference', readonly=True, copy=False, default='/')
    target = fields.Selection(selection=list(TARGET_MODELS), required=True, readonly=True)
    state = fields.Selection(
        [
            ('pending', 'Pending'),
            ('running', 'Running'),
            ('done', 'Done'),
            ('blocked', 'Blocked'),
            ('failed', 'Failed'),
        ],
        default='pending',
        readonly=True,
    )
    populate_limit = fields.Integer(
        string='Populate Limit',
        readonly=True,
        default=0,
        help='How many Odoo rows to upsert into vat.sync.state before draining. '
             '0 = all matching the send domain. '
             '>0 = that many. '
             '<0 = skip populate (continuation drain; states already queued).',
    )
    sale_date_from = fields.Date(
        string='Sale delivery done from',
        readonly=True,
        copy=False,
    )
    sale_date_to = fields.Date(
        string='Sale delivery done to',
        readonly=True,
        copy=False,
    )
    sent_ok_count = fields.Integer(string='Sent OK', readonly=True, default=0)
    held_count = fields.Integer(string='Held', readonly=True, default=0)
    skipped_unchanged = fields.Integer(string='Skipped Unchanged', readonly=True, default=0)
    failure_line_ids = fields.One2many('vat.sync.failure.line', 'drain_run_id', string='Failure Lines')
    failure_csv = fields.Binary(string='Failure CSV', readonly=True, attachment=True)
    failure_csv_name = fields.Char(string='Failure CSV Name', readonly=True)
    result_message = fields.Text(string='Result', readonly=True)
    gate_id = fields.Many2one('vat.sync.gate', string='Gate', readonly=True)

    @api.model
    def create(self, vals):
        record = super(VatSyncDrainRun, self).create(vals)
        record.sudo().write({'name': _('VAT drain %s #%s') % (record.target, record.id)})
        return record

    def _sale_res_id_domain(self):
        """Limit sale drain to move lines whose picking ``date_done`` is in range."""
        self.ensure_one()
        if self.target != 'sale' or not (self.sale_date_from and self.sale_date_to):
            return []
        wizard = self.env['vat.data.send.wizard'].sudo().new({
            'target_model': 'sale',
            'sale_date_from': self.sale_date_from,
            'sale_date_to': self.sale_date_to,
        })
        model_name, domain = wizard._source_search_domain()
        lines = self.env[model_name].sudo().search(domain)
        if not lines:
            return [('res_id', '=', 0)]
        expected = self.env['vat.sync.state']._res_model_for_target('sale')
        if expected == 'stock.picking':
            picking_ids = lines.mapped('picking_id').ids
            return [('res_id', 'in', picking_ids or [0])]
        return [('res_id', 'in', lines.ids)]

    def _open_state_domain(self):
        self.ensure_one()
        State = self.env['vat.sync.state']
        domain = [
            ('target', '=', self.target),
            ('res_model', '=', State._res_model_for_target(self.target)),
            ('status', 'in', list(STATE_OPEN)),
        ]
        domain.extend(self._sale_res_id_domain())
        return domain

    @api.model
    def enqueue_drain(self, target, populate_limit=0, sale_date_from=False, sale_date_to=False):
        """Queue a Phase 2 drain.

        ``populate_limit``: ``0`` = upsert all send-domain rows; ``>0`` = that
        many; ``<0`` = do not populate (states already pending — use for
        auto-continue after a successful batch so sale/customer drains do not
        re-scan tens of thousands of rows every ~100 posts).
        """
        config = self.env['vat.api.config'].sudo().search([('active', '=', True)], limit=1)
        if not config or not config.sync_phase2_enabled:
            return self.browse()
        gate = self.env['vat.sync.gate']._gate_for(target)
        if not gate.is_open():
            return self.browse()
        run_vals = {
            'target': target,
            'populate_limit': populate_limit,
            'gate_id': gate.id,
        }
        if sale_date_from and sale_date_to:
            run_vals['sale_date_from'] = sale_date_from
            run_vals['sale_date_to'] = sale_date_to
        run = self.sudo().create(run_vals)
        run.with_delay(
            channel=VAT_SYNC_DRAIN_CHANNEL,
            description=_('VAT Phase 2 drain: %s') % target,
            identity_key='vat-sync-drain-%s' % target,
        )._job_drain()
        return run

    def _job_drain(self):
        for run in self:
            run._execute_drain()

    def _execute_drain(self):
        self.ensure_one()
        # Odoo 13: sudo is on recordsets, not Environment.
        run = self.sudo()
        env = run.env
        config = env['vat.api.config'].search([('active', '=', True)], limit=1)
        if not config:
            run.write({'state': 'failed', 'result_message': _('No active VAT API config.')})
            return
        gate = env['vat.sync.gate']._gate_for(run.target)
        if not gate.is_open():
            run.write({
                'state': 'blocked',
                'result_message': _('Gate is blocked: %s') % (gate.reason_code or ''),
            })
            return
        run.write({'state': 'running', 'gate_id': gate.id})
        env['vat.sync.state']._retire_states_outside_send_domain(run.target)
        env['vat.sync.state']._reconcile_partner_sync_ok_from_sent_states(run.target)
        env['vat.sync.state']._reconcile_branch_sync_ok_from_sent_states(run.target)
        # Explicit value: 0 means "all"; do not use `or 0` (would turn -1 into 0).
        populate_limit = run.populate_limit
        batch_limit = config.batch_limit or 3000
        http_batch = config.effective_http_batch_size()
        max_bytes = int(config.effective_http_max_body_bytes() * 0.8)
        if populate_limit < 0:
            populated = env['vat.sync.state'].browse()
        elif populate_limit > 0:
            populated = env['vat.sync.state'].populate_from_wizard_domain(
                run.target,
                limit=populate_limit,
                sale_date_from=run.sale_date_from,
                sale_date_to=run.sale_date_to,
            )
        else:
            populated = env['vat.sync.state'].populate_from_wizard_domain(
                run.target,
                sale_date_from=run.sale_date_from,
                sale_date_to=run.sale_date_to,
            )

        sent_ok = held = skipped = 0
        chunk_index = 0
        processed = 0
        Failure = env['vat.sync.failure.line']

        while processed < batch_limit:
            if not gate.is_open():
                break
            expected_model = env['vat.sync.state']._res_model_for_target(run.target)
            states = env['vat.sync.state'].search(
                run._open_state_domain(),
                order='order_date, order_id, id',
                limit=min(http_batch, batch_limit - processed),
            )
            if not states:
                break

            chunk_payloads = []
            # Clear date defaults so sale/purchase prep eligibility is not
            # limited to the current calendar month (drain already scoped states).
            wizard = env['vat.data.send.wizard'].sudo().new({
                'target_model': run.target,
                'sale_date_from': False,
                'sale_date_to': False,
            })
            transaction_aggregate = run.target in ('sale', 'purchase') and expected_model in (
                'stock.move.line', 'stock.picking',
            )
            sale_aggregate = run.target == 'sale' and transaction_aggregate
            purchase_aggregate = run.target == 'purchase' and transaction_aggregate
            Grain = env['vat.transaction.grain']
            Picking = env['stock.picking'].sudo()
            move_lines = env['stock.move.line'].browse()
            if sale_aggregate or purchase_aggregate:
                for state in states:
                    anchor = Grain.resolve_state_anchor(state, wizard)
                    if anchor.get('move_line'):
                        move_lines |= anchor['move_line']
                    elif anchor.get('picking') and anchor.get('product'):
                        move_lines |= Grain.full_send_lines_for_grain(
                            run.target,
                            anchor['picking'],
                            anchor['product'],
                            wizard,
                        )
                move_lines.mapped('picking_id.partner_id.commercial_partner_id')
                move_lines.mapped('picking_id.company_id')
                move_lines.mapped('product_id')
                if sale_aggregate:
                    move_lines.mapped('picking_id.sale_id.currency_id')
                    move_lines.mapped('move_id.sale_line_id')
                    move_lines.mapped('product_id.taxes_id')
                    move_lines.mapped('lot_id')
                if purchase_aggregate:
                    move_lines.mapped('picking_id.purchase_id.partner_id.commercial_partner_id')
                    move_lines.mapped('picking_id.location_dest_id')
                    move_lines.mapped('move_id.purchase_line_id')
                    move_lines.mapped('product_id.supplier_taxes_id')

            def _append_chunk(row, state_group):
                chunk_payloads.append((row, state_group))
                if len(chunk_payloads) >= http_batch:
                    return True
                if body_size([item[0] for item in chunk_payloads]) > max_bytes:
                    chunk_payloads.pop()
                    return True
                return False

            if sale_aggregate or purchase_aggregate:
                MoveLine = env['stock.move.line'].sudo()
                State = env['vat.sync.state']
                groups = {}
                blocked_picking_ids = set()
                pickings = move_lines.mapped('picking_id')
                for picking in pickings:
                    try:
                        if sale_aggregate:
                            wizard._vat_assert_delivery_product_codes(picking.move_line_ids)
                        else:
                            wizard._vat_assert_receipt_prep(
                                picking.move_line_ids.filtered(
                                    lambda line: (
                                        line.qty_done > 0 and line.product_id
                                    )
                                ),
                            )
                    except UserError as exc:
                        blocked_picking_ids.add(picking.id)
                        err = str(exc)
                        for state in states.filtered(
                            lambda st, pid=picking.id, wiz=wizard: (
                                Grain.state_picking_id(st, wiz) == pid
                            )
                        ):
                            processed += 1
                            state.mark_held('H-PREP', err)
                            Failure.log_from_state(
                                state, 'H-PREP', err, drain_run=run, gate=gate,
                            )
                            held += 1
                code_key_fn = (
                    wizard._vat_sale_product_code_key
                    if sale_aggregate
                    else wizard._vat_purchase_product_code_key
                )
                prep_fn = (
                    wizard._prepare_sale_row_for_move_line_group
                    if sale_aggregate
                    else wizard._prepare_purchase_row_for_move_line_group
                )
                label = 'Delivery' if sale_aggregate else 'Receipt'
                code_label = 'PRODUCT_CODE' if sale_aggregate else 'ITEM_CODE'
                for state in states:
                    processed += 1
                    anchor = Grain.resolve_state_anchor(state, wizard)
                    picking = anchor.get('picking')
                    if not picking:
                        err = _('Sync state %s has no resolvable delivery/receipt.') % state.id
                        state.mark_held('H-PREP', err)
                        Failure.log_from_state(
                            state, 'H-PREP', err, drain_run=run, gate=gate,
                        )
                        held += 1
                        continue
                    if picking.id in blocked_picking_ids:
                        err = _(
                            '%s %s failed VAT prep validation (see earlier H-PREP).'
                        ) % (label, picking.name or picking.id)
                        state.mark_held('H-PREP', err)
                        Failure.log_from_state(
                            state, 'H-PREP', err, drain_run=run, gate=gate,
                        )
                        held += 1
                        continue
                    code = anchor.get('product_code')
                    product = anchor.get('product')
                    if not code:
                        err = _(
                            '%s %s cannot be sent to VAT: %s is missing '
                            'or invalid on product %s.'
                        ) % (
                            label,
                            picking.name or picking.id,
                            code_label,
                            product.display_name if product else '',
                        )
                        state.mark_held('H-PREP', err)
                        Failure.log_from_state(
                            state, 'H-PREP', err, drain_run=run, gate=gate,
                        )
                        held += 1
                        continue
                    key = (picking.id, code)
                    if key not in groups:
                        groups[key] = {
                            'states': State.browse(),
                            'lines': MoveLine.browse(),
                        }
                    groups[key]['states'] |= state
                    if anchor.get('move_line'):
                        groups[key]['lines'] |= anchor['move_line']
                for key in sorted(groups.keys(), key=lambda item: (item[0], item[1])):
                    bucket = groups[key]
                    batch_states = bucket['states']
                    group_lines = bucket['lines']
                    picking = Picking.browse(key[0]).exists()
                    product = Grain._product_for_code_on_picking(picking, key[1])
                    if Grain.grain_complete_qty() and picking and product:
                        group_lines = Grain.full_send_lines_for_grain(
                            run.target, picking, product, wizard,
                        )
                    try:
                        row = prep_fn(group_lines)
                    except UserError as exc:
                        err = str(exc)
                        for state in batch_states:
                            state.mark_held('H-PREP', err)
                            Failure.log_from_state(
                                state, 'H-PREP', err, drain_run=run, gate=gate,
                            )
                            held += 1
                        continue
                    doc_key = row_key(run.target, row) or ''
                    group_states = batch_states | Grain.open_states_for_doc_key(
                        run.target, doc_key,
                    )
                    coverage_ok, coverage_err = Grain.grain_coverage_complete(
                        run.target, group_lines, doc_key,
                    )
                    if not coverage_ok:
                        for state in group_states:
                            state.mark_held('H-INCOMPLETE-GRAIN', coverage_err)
                            Failure.log_from_state(
                                state, 'H-INCOMPLETE-GRAIN', coverage_err,
                                drain_run=run, gate=gate,
                                identifier=doc_key,
                            )
                            held += 1
                        continue
                    if (
                        Grain.hold_incomplete_grain()
                        and group_lines
                        and not Grain.posted_qty_matches_grain(
                            run.target, row, group_lines,
                        )
                    ):
                        err = _(
                            'Grain %s POST qty does not match sum(qty_done) on picking.'
                        ) % doc_key
                        for state in group_states:
                            state.mark_held('H-INCOMPLETE-GRAIN', err)
                            Failure.log_from_state(
                                state, 'H-INCOMPLETE-GRAIN', err,
                                drain_run=run, gate=gate,
                                identifier=doc_key,
                            )
                            held += 1
                        continue
                    current_hash = payload_hash(row)
                    group_states.write({'payload_hash': current_hash})
                    hold_code, hold_msg = group_states[0].run_presend_checks(row)
                    if hold_code:
                        for state in group_states:
                            state.mark_held(hold_code, hold_msg)
                            Failure.log_from_state(
                                state, hold_code, hold_msg, drain_run=run, gate=gate,
                                identifier=doc_key,
                            )
                            held += 1
                        continue
                    if all(
                        st.last_sent_hash and current_hash == st.last_sent_hash
                        for st in group_states
                    ):
                        group_states.write({'status': 'sent_ok'})
                        if run.target in ('sale', 'purchase'):
                            group_states.write_sent_snapshot_from_row(
                                row, only_if_missing=True,
                            )
                        skipped += len(group_states)
                        continue
                    trial = [item[0] for item in chunk_payloads] + [row]
                    if not chunk_payloads and body_size(trial) > max_bytes:
                        err = _(
                            'Grain %s row exceeds maximum HTTP payload size.'
                        ) % doc_key
                        for state in group_states:
                            state.mark_held('H-CHUNK', err)
                            Failure.log_from_state(
                                state, 'H-CHUNK', err, drain_run=run, gate=gate,
                                identifier=doc_key,
                            )
                            held += 1
                        continue
                    if _append_chunk(row, group_states):
                        break
            else:
                for state in states:
                    processed += 1
                    row, err = state._prepare_row(wizard=wizard)
                    if err:
                        state.mark_held('H-PREP', err)
                        Failure.log_from_state(
                            state, 'H-PREP', err, drain_run=run, gate=gate,
                        )
                        held += 1
                        continue
                    current_hash = payload_hash(row)
                    state.write({'payload_hash': current_hash})
                    hold_code, hold_msg = state.run_presend_checks(row)
                    if hold_code:
                        state.mark_held(hold_code, hold_msg)
                        Failure.log_from_state(
                            state, hold_code, hold_msg, drain_run=run, gate=gate,
                            identifier=row_key(run.target, row),
                        )
                        held += 1
                        continue
                    if state.last_sent_hash and current_hash == state.last_sent_hash:
                        state.write({'status': 'sent_ok'})
                        if run.target in ('sale', 'purchase'):
                            state.write_sent_snapshot_from_row(
                                row, only_if_missing=True,
                            )
                        skipped += 1
                        continue
                    if _append_chunk(row, state):
                        break

            chunk_rows = [item[0] for item in chunk_payloads]
            if not chunk_rows:
                continue

            chunk_index += 1
            outcome = env['vat.api.gateway'].send_rows_phase2(
                run.target, chunk_rows, wait=True,
            )
            request_id = outcome.get('request_id') or ''
            api_code = outcome.get('api_code') or ''
            if outcome.get('success'):
                for row, state_group in chunk_payloads:
                    for state in state_group:
                        state.mark_sent_ok(
                            row, request_id=request_id, api_code=api_code,
                        )
                sent_ok += sum(len(item[1]) for item in chunk_payloads)
                continue

            reason = outcome.get('message') or _('HTTP %s') % outcome.get('http_status')
            block_code = outcome.get('block_reason') or api_code or 'API_ERROR'
            state_ids = [
                state.id
                for _row, state_group in chunk_payloads
                for state in state_group
            ]
            for idx, (row, state_group) in enumerate(chunk_payloads):
                for state in state_group:
                    if api_code == 'VALIDATION':
                        state.mark_held(api_code, reason)
                        Failure.log_from_state(
                            state, api_code, reason, drain_run=run, gate=gate,
                            chunk_index=chunk_index, row_index=idx,
                            api_request_id=request_id,
                            identifier=row_key(run.target, row),
                        )
                        held += 1
                    elif outcome.get('mark_unknown'):
                        state.mark_unknown(reason, request_id=request_id)
                        Failure.log_from_state(
                            state, 'UNKNOWN', reason, drain_run=run, gate=gate,
                            api_request_id=request_id,
                        )
                    else:
                        state.write({
                            'status': 'pending',
                            'last_api_code': api_code,
                            'last_request_id': request_id,
                            'last_attempt_at': fields.Datetime.now(),
                        })

            if api_code == 'MISSING_REFERENCE':
                flat_states = env['vat.sync.state'].browse(state_ids)
                run._log_missing_references(
                    Failure, flat_states, chunk_rows, outcome,
                    chunk_index, request_id, reason,
                )
                reason = run._format_missing_reference_reason(outcome, reason)
                if outcome.get('missing_truncated'):
                    reason = '%s %s' % (
                        reason,
                        _('The API omitted part of the missing-reference list.'),
                    )

            if outcome.get('block_gate'):
                gate.action_block(
                    block_code, reason, request_id=request_id,
                    state_ids=state_ids, drain_run=run,
                )
                run._attach_failure_csv()
                run.write({
                    'state': 'blocked',
                    'result_message': reason,
                    'sent_ok_count': sent_ok,
                    'held_count': held,
                    'skipped_unchanged': skipped,
                })
                env['vat.alert.mailer'].notify_drain_outcome(run, gate=gate)
                return

        run._attach_failure_csv()
        final_state = 'done' if gate.is_open() else 'blocked'
        run.write({
            'state': final_state,
            'sent_ok_count': sent_ok,
            'held_count': held,
            'skipped_unchanged': skipped,
            'result_message': _(
                'Drain finished: %s sent OK, %s held, %s skipped unchanged.'
            ) % (sent_ok, held, skipped),
        })
        env['vat.alert.mailer'].notify_drain_outcome(run, gate=gate)
        pending_left = env['vat.sync.state'].search_count(run._open_state_domain())
        if sent_ok and pending_left and gate.is_open():
            # Skip re-populate: open states are already on vat.sync.state.
            env['vat.sync.drain.run'].enqueue_drain(
                run.target,
                populate_limit=-1,
                sale_date_from=run.sale_date_from,
                sale_date_to=run.sale_date_to,
            )

    def _format_missing_reference_reason(self, outcome, fallback_reason):
        """Human-readable hold text from API ``missing`` (field, value, master table)."""
        missing = [item for item in (outcome.get('missing') or []) if isinstance(item, dict)]
        if not missing:
            return fallback_reason or _('A referenced record does not exist')
        parts = []
        for item in missing:
            field_name = item.get('field') or ''
            value = '' if item.get('value') is None else str(item.get('value'))
            ref_table = item.get('referencesTable') or ''
            ref_field = item.get('referencesField') or ''
            rule = item.get('rule') or ''
            part = _('%s %s is not in %s.%s') % (field_name, value, ref_table, ref_field)
            if rule:
                part = '%s (%s)' % (part, rule)
            parts.append(part)
        return _(
            '%s. Entire HTTP chunk was not saved (API saved=0); '
            'send the missing master(s) then retry this sale chunk.'
        ) % '; '.join(parts)

    def _log_missing_references(self, failure_model, chunk_states, chunk_rows, outcome,
                                chunk_index, request_id, reason):
        """One failure line per API `missing` entry, so the failure CSV names the code."""
        self.ensure_one()
        missing = [item for item in (outcome.get('missing') or []) if isinstance(item, dict)]
        if not missing:
            if chunk_states:
                failure_model.log_from_state(
                    chunk_states[0], 'MISSING_REFERENCE', reason,
                    drain_run=self, gate=self.gate_id,
                    chunk_index=chunk_index, api_request_id=request_id,
                )
            return
        for item in missing:
            indexes = item.get('rowIndexes') if isinstance(item.get('rowIndexes'), list) else []
            idx = 0
            if indexes:
                try:
                    idx = int(indexes[0])
                except (TypeError, ValueError):
                    idx = 0
            state = chunk_states[idx] if 0 <= idx < len(chunk_states) else chunk_states[:1]
            if not state:
                continue
            invoices = []
            for row_index in indexes:
                try:
                    row_index = int(row_index)
                except (TypeError, ValueError):
                    continue
                if not (0 <= row_index < len(chunk_rows)):
                    continue
                row = chunk_rows[row_index]
                invoice = row.get('INVOICE_NO') or row.get('PURCHASENO') or row.get('NOTE_NO') or ''
                if invoice and invoice not in invoices:
                    invoices.append(str(invoice))
            ref_table = item.get('referencesTable') or ''
            ref_field = item.get('referencesField') or ''
            value = '' if item.get('value') is None else str(item.get('value'))
            field_name = item.get('field') or ''
            detail = _('%s %s is not in %s.%s.') % (field_name, value, ref_table, ref_field)
            dependency = '%s.%s' % (ref_table, ref_field) if ref_table else ''
            if invoices:
                dependency = '%s | %s' % (dependency, ', '.join(invoices))
            failure_model.log_from_state(
                state,
                'MISSING_REFERENCE',
                detail,
                drain_run=self,
                gate=self.gate_id,
                identifier=value,
                identifier_type=field_name,
                rule=item.get('rule') or '',
                field=field_name,
                dependencies=dependency,
                chunk_index=chunk_index,
                row_index=idx,
                api_request_id=request_id,
            )

    def _attach_failure_csv(self):
        self.ensure_one()
        lines = self.failure_line_ids
        if not lines:
            return
        name, content = self.env['vat.sync.failure.line'].export_csv_attachment(lines)
        self.write({'failure_csv': content, 'failure_csv_name': name})

    def action_download_failure_csv(self):
        self.ensure_one()
        if not self.failure_csv:
            raise UserError(_('No failure report CSV on this run.'))
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/?model=vat.sync.drain.run&id=%s&field=failure_csv&download=true&filename=%s' % (
                self.id, self.failure_csv_name or 'failure.csv',
            ),
            'target': 'self',
        }
