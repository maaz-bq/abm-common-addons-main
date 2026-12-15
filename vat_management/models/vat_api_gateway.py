# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

import logging
import time
import uuid
from datetime import datetime, timedelta

import odoo
import requests
from odoo import api, fields, models, _

from odoo.addons.vat_management.models.vat_api_http import (
    dumps_rows,
    generate_totp,
    response_payload,
    retry_after_seconds,
    row_key,
    split_rows,
    totp_secret_from_env,
)

_logger = logging.getLogger(__name__)

SUCCESS_STATUS = (200, 201)


class VatApiGateway(models.AbstractModel):
    _name = 'vat.api.gateway'
    _description = 'VAT API Gateway'

    def schedule(self, target_model, record_ids):
        """Queue a push for after this transaction commits. No-op in tests and when skipped."""
        ids = [record_id for record_id in record_ids if isinstance(record_id, int)]
        if not ids or self.env.context.get('vat_api_skip_sync'):
            return
        config = self.env['vat.api.config'].sudo().search([('active', '=', True)], limit=1)
        if config and config.sync_phase2_enabled:
            self.env['vat.sync.state'].sudo().upsert_from_records(target_model, ids)
            if config.auto_sync_enabled and config.auto_sync_enabled_for(target_model):
                self._schedule_phase2_drain(target_model)
            return
        outbox = self.env['vat.sync.outbox'].sudo()
        if outbox.entity_enabled(target_model):
            outbox.enqueue_records(target_model, ids)
            return
        if type(self.env.cr).__name__ == 'TestCursor':
            return
        cursor = self.env.cr
        bucket = getattr(cursor, '_vat_api_scheduled', None)
        if bucket is None:
            bucket = {}
            cursor._vat_api_scheduled = bucket
            dbname = cursor.dbname
            uid = self.env.uid
            context = dict(self.env.context, vat_api_skip_sync=True)

            def _flush():
                self._flush_scheduled(dbname, uid, context, bucket)

            cursor.after('commit', _flush)
        bucket.setdefault(target_model, set()).update(ids)

    def _schedule_phase2_drain(self, target_model):
        if type(self.env.cr).__name__ == 'TestCursor':
            return
        dbname = self.env.cr.dbname
        uid = self.env.uid

        def _enqueue():
            try:
                registry = odoo.registry(dbname)
                with api.Environment.manage():
                    with registry.cursor() as cr:
                        env = api.Environment(cr, uid, {})
                        # Scheduled ids were just upserted; do not re-scan the
                        # full send domain (expensive for sale).
                        env['vat.sync.drain.run'].enqueue_drain(
                            target_model, populate_limit=-1,
                        )
                        cr.commit()
            except Exception:
                _logger.exception('VAT Phase 2 drain enqueue failed')

        self.env.cr.after('commit', _enqueue)

    def _flush_scheduled(self, dbname, uid, context, bucket):
        try:
            registry = odoo.registry(dbname)
            with api.Environment.manage():
                with registry.cursor() as cursor:
                    env = api.Environment(cursor, uid, context)
                    env['vat.api.gateway'].sudo().push_scheduled(bucket)
                    cursor.commit()
        except Exception:
            _logger.exception('VAT API push after commit failed')

    def push_scheduled(self, bucket):
        wizard = self.env['vat.data.send.wizard']
        for target_model, ids in bucket.items():
            probe = wizard.new({'target_model': target_model})
            model_name, domain = probe._source_search_domain()
            records = probe._source_record_env(model_name).search(
                [('id', 'in', list(ids))] + domain,
            )
            if not records:
                continue
            method = getattr(probe, '_prepare_%s_row' % target_model)
            rows = [method(record) for record in records]
            self.send_rows(target_model, rows, wait=False)

    def send_rows(self, target_model, rows, wait=True):
        """POST rows. wait=True sleeps once on 429/503. wait=False stores one later retry."""
        total = len(rows)
        ready, skipped_dup, skipped_missing = self._partition_rows(target_model, rows)
        sent = succeeded = failed = queued = 0
        halt_reason = ''
        config = self.env['vat.api.config'].sudo().search([('active', '=', True)], limit=1)
        secret = totp_secret_from_env()
        if not config or not secret:
            message = _(
                'No active VAT API configuration or TOTP_SECRET. Nothing was sent.'
            )
            if rows:
                self._log_batch(target_model, '', rows[:1], 0, False, '', message)
            return self._counts(
                total, skipped_dup, skipped_missing, sent, succeeded, failed, queued, message,
            )

        endpoint = config._get_endpoint_for(target_model)
        base_url = (config.base_url or '').rstrip('/')
        url = '%s%s' % (base_url, endpoint)
        timeout = config.timeout or 30
        verify_ssl = config.verify_ssl

        batch_size = config.effective_http_batch_size()
        max_bytes = config.effective_http_max_body_bytes()
        for batch_info in split_rows(ready, batch_size, max_bytes=max_bytes):
            batch = batch_info['rows']
            if batch_info['oversize']:
                failed += len(batch)
                sent += len(batch)
                self._log_batch(
                    target_model, endpoint, batch, 0, False, '',
                    _('This record is larger than 100 KB and was not sent.'),
                )
                continue
            body = dumps_rows(batch)
            idempotency_key = str(uuid.uuid4())
            try:
                response, outcome = self._post_batch(
                    url, body, secret, timeout, verify_ssl, idempotency_key, wait,
                    target_model, endpoint, batch,
                )
            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError, requests.exceptions.SSLError) as exc:
                failed += len(batch)
                sent += len(batch)
                self._log_batch(target_model, endpoint, batch, 0, False, '', str(exc))
                continue
            except Exception as exc:
                failed += len(batch)
                sent += len(batch)
                self._log_batch(target_model, endpoint, batch, 0, False, '', str(exc))
                continue

            if outcome == 'queued':
                queued += len(batch)
                sent += len(batch)
                continue

            http_status = response.status_code if response is not None else 0
            payload = response_payload(response) if response is not None else {}
            response_text = (response.text or '')[:2000] if response is not None else ''
            message = payload.get('message') or payload.get('error') or ''
            success = http_status in SUCCESS_STATUS
            error_message = '' if success else message
            if outcome == 'unauthorized':
                error_message = _('Unauthorized after one new code. Check TOTP_SECRET and the server clock.')
                halt_reason = _('Stopped after an unauthorized response. Fix the server secret or clock before sending again.')
            if success:
                succeeded += len(batch)
                self._mark_sent(target_model, batch)
            else:
                failed += len(batch)
            sent += len(batch)
            self._log_batch(
                target_model, endpoint, batch, http_status, success, response_text, error_message,
            )
            if outcome == 'unauthorized':
                break
            if outcome == 'limited':
                halt_reason = _('Stopped after one wait because the VAT API was busy or limiting failed codes.')
                break

        return self._counts(
            total, skipped_dup, skipped_missing, sent, succeeded, failed, queued, halt_reason,
        )

    def send_rows_phase2(self, target_model, rows, wait=True):
        """Single HTTP POST for Phase 2 drain (one chunk). Returns outcome dict for gate/state."""
        result = {
            'success': False,
            'http_status': 0,
            'api_code': '',
            'request_id': '',
            'message': '',
            'block_gate': False,
            'block_reason': '',
            'mark_unknown': False,
            'missing': [],
            'missing_truncated': False,
        }
        if not rows:
            result['success'] = True
            return result
        config = self.env['vat.api.config'].sudo().search([('active', '=', True)], limit=1)
        secret = totp_secret_from_env()
        if not config or not secret:
            result['message'] = _('No VAT API config or TOTP_SECRET.')
            result['block_gate'] = True
            result['block_reason'] = 'AUTH_OR_CLOCK'
            return result
        ready, _skipped_dup, skipped_missing = self._partition_rows(target_model, rows)
        if skipped_missing or not ready:
            result['message'] = _('Chunk has rows missing business keys.')
            result['block_gate'] = True
            result['block_reason'] = 'PRE_SEND_HOLD'
            result['api_code'] = 'VALIDATION'
            return result
        endpoint = config._get_endpoint_for(target_model)
        url = '%s%s' % ((config.base_url or '').rstrip('/'), endpoint)
        body = dumps_rows(ready)
        idempotency_key = str(uuid.uuid4())
        try:
            response, outcome = self._post_batch(
                url, body, secret, config.timeout or 30, config.verify_ssl,
                idempotency_key, wait, target_model, endpoint, ready,
            )
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
            result['message'] = str(exc)
            result['mark_unknown'] = True
            result['block_reason'] = 'UNKNOWN_OUTCOME'
            return result
        except Exception as exc:
            result['message'] = str(exc)
            result['block_gate'] = True
            result['block_reason'] = 'API_SAVE_FAILED'
            return result

        http_status = response.status_code if response is not None else 0
        payload = response_payload(response) if response is not None else {}
        result['http_status'] = http_status
        result['api_code'] = payload.get('code') or ''
        result['request_id'] = payload.get('requestId') or ''
        result['message'] = payload.get('error') or payload.get('message') or ''
        missing = payload.get('missing')
        result['missing'] = missing if isinstance(missing, list) else []
        result['missing_truncated'] = bool(payload.get('truncated'))

        if http_status in SUCCESS_STATUS:
            result['success'] = True
            self._mark_sent(target_model, ready)
            self._log_batch(
                target_model, endpoint, ready, http_status, True,
                (response.text or '')[:2000], '',
            )
            return result

        self._log_batch(
            target_model, endpoint, ready, http_status, False,
            (response.text or '')[:2000], result['message'],
        )
        if outcome == 'unauthorized' or http_status == 401:
            result['block_gate'] = True
            result['block_reason'] = 'AUTH_OR_CLOCK'
            return result
        if http_status in (429, 503) and outcome == 'limited':
            result['block_gate'] = True
            result['block_reason'] = 'TRANSIENT_EXHAUSTED'
            return result
        if http_status == 409 and result['api_code'] == 'AMBIGUOUS_KEY':
            result['block_gate'] = True
            result['block_reason'] = 'API_STORED_DATA_AMBIGUOUS'
            return result
        if http_status == 409 and result['api_code'] == 'DUPLICATE_IN_REQUEST':
            result['block_gate'] = True
            result['block_reason'] = 'DUPLICATE_IN_REQUEST'
            return result
        if http_status == 413 or result['api_code'] == 'PAYLOAD_TOO_LARGE':
            result['block_gate'] = True
            result['block_reason'] = 'PAYLOAD_TOO_LARGE'
            return result
        if http_status == 400 and result['api_code'] == 'LIMIT':
            result['block_gate'] = True
            result['block_reason'] = 'API_ROW_LIMIT'
            return result
        if result['api_code'] == 'INCONSISTENT_HEADER':
            result['block_gate'] = True
            result['block_reason'] = 'INCONSISTENT_HEADER'
            return result
        if http_status == 422 or result['api_code'] == 'MISSING_REFERENCE':
            result['block_gate'] = True
            result['block_reason'] = 'MISSING_REFERENCE_UNRESOLVED'
            return result
        if http_status == 400 and result['api_code'] == 'VALIDATION':
            result['block_gate'] = True
            result['block_reason'] = 'API_VALIDATION'
            return result
        if http_status >= 500:
            result['block_gate'] = True
            result['block_reason'] = 'API_SAVE_FAILED'
            return result
        result['block_gate'] = True
        result['block_reason'] = result['api_code'] or 'API_ERROR'
        return result

    def retry_pending(self, pending):
        """POST one stored body a single time. Does not wait on 429 or 503 again."""
        pending.ensure_one()
        config = self.env['vat.api.config'].sudo().search([('active', '=', True)], limit=1)
        secret = totp_secret_from_env()
        if not config or not secret:
            pending.write({'state': 'failed'})
            self._log_batch(
                pending.target_model, pending.endpoint, [], 0, False, '',
                _('Pending retry skipped because the VAT API config or TOTP_SECRET is missing.'),
            )
            return
        url = '%s%s' % ((config.base_url or '').rstrip('/'), pending.endpoint)
        try:
            response = self._post_once(
                url, pending.body, secret, config.timeout or 30, config.verify_ssl, pending.idempotency_key,
            )
            if response.status_code == 401:
                response = self._post_once(
                    url, pending.body, secret, config.timeout or 30, config.verify_ssl, pending.idempotency_key,
                )
        except Exception as exc:
            pending.write({'state': 'failed'})
            self._log_batch(pending.target_model, pending.endpoint, [], 0, False, '', str(exc))
            return
        payload = response_payload(response)
        success = response.status_code in SUCCESS_STATUS
        pending.write({'state': 'done' if success else 'failed'})
        message = '' if success else (payload.get('message') or payload.get('error') or '')
        self._log_batch(
            pending.target_model, pending.endpoint, [], response.status_code, success,
            (response.text or '')[:2000], message,
        )
        if success:
            import json
            try:
                rows = json.loads(pending.body)
            except ValueError:
                rows = []
            if isinstance(rows, dict):
                rows = [rows]
            if isinstance(rows, list):
                self._mark_sent(pending.target_model, rows)

    def _post_once(self, url, body, secret, timeout, verify_ssl, idempotency_key):
        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'X-TOTP-Code': generate_totp(secret),
            'Idempotency-Key': idempotency_key,
        }
        return requests.post(
            url,
            data=body,
            headers=headers,
            timeout=timeout,
            verify=verify_ssl,
        )

    def _post_batch(self, url, body, secret, timeout, verify_ssl, idempotency_key, wait,
                    target_model, endpoint, batch):
        response = self._post_once(url, body, secret, timeout, verify_ssl, idempotency_key)
        if response.status_code == 401:
            response = self._post_once(url, body, secret, timeout, verify_ssl, idempotency_key)
            if response.status_code == 401:
                return response, 'unauthorized'
        if response.status_code in (429, 503):
            payload = response_payload(response)
            delay = retry_after_seconds(payload, response.status_code)
            if not wait:
                self._enqueue(target_model, endpoint, body, idempotency_key, delay, len(batch))
                self._log_batch(
                    target_model, endpoint, batch, response.status_code, False,
                    (response.text or '')[:2000],
                    _('Queued one retry after %s seconds.') % delay,
                )
                return response, 'queued'
            time.sleep(delay)
            response = self._post_once(url, body, secret, timeout, verify_ssl, idempotency_key)
            if response.status_code == 401:
                response = self._post_once(url, body, secret, timeout, verify_ssl, idempotency_key)
            if response.status_code in (429, 503):
                return response, 'limited'
        return response, 'ok'

    def _enqueue(self, target_model, endpoint, body, idempotency_key, delay, record_count):
        retry_at = fields.Datetime.to_string(datetime.utcnow() + timedelta(seconds=delay))
        self.env['vat.api.pending'].sudo().create({
            'target_model': target_model,
            'endpoint': endpoint,
            'body': body,
            'idempotency_key': idempotency_key,
            'retry_at': retry_at,
            'record_count': record_count,
        })

    def _partition_rows(self, target_model, rows):
        ready = []
        skipped_dup = 0
        skipped_missing = 0
        seen = set()
        for row in rows:
            code = row_key(target_model, row)
            if not code:
                skipped_missing += 1
                continue
            if code in seen:
                skipped_dup += 1
                continue
            seen.add(code)
            ready.append(row)
        return ready, skipped_dup, skipped_missing

    def _mark_sent(self, target_model, rows):
        codes = [row_key(target_model, row) for row in rows]
        self.env['vat.api.sent.code'].sudo().mark_codes(target_model, codes)
        if target_model == 'branch':
            self.env['stock.location']._vat_set_branch_sync_ok_by_codes(codes)
        elif target_model in ('customer', 'supplier'):
            self.env['res.partner']._vat_set_sync_ok_by_codes(target_model, codes)
        elif target_model == 'sale':
            self.env['stock.move.line']._vat_set_sale_sync_ok_by_codes(codes)
        elif target_model == 'purchase':
            self.env['stock.move.line']._vat_set_purchase_sync_ok_by_codes(codes)
        elif target_model == 'unit':
            self.env['uom.uom']._vat_set_unit_sync_ok_by_codes(codes)
        elif target_model in ('product', 'raw_material'):
            self.env['product.product']._vat_set_sync_ok_by_codes(target_model, codes)

    def _log_batch(self, target_model, endpoint, batch, http_status, success, response_text, error_message,
                   sync_operation_id=None):
        preview = dumps_rows(batch) if batch else ''
        self.env['vat.api.log'].sudo().create({
            'sync_operation_id': sync_operation_id or False,
            'user_id': self.env.user.id,
            'target_model': target_model,
            'endpoint': endpoint,
            'record_count': len(batch),
            'http_status': http_status,
            'success': success,
            'response_text': (response_text or '')[:2000],
            'error_message': error_message or '',
            'request_preview': preview[:2000],
        })

    def _counts(self, total, skipped_dup, skipped_missing, sent, succeeded, failed, queued, halt_reason):
        return {
            'total': total,
            'skipped_dup': skipped_dup,
            'skipped_missing': skipped_missing,
            'sent': sent,
            'succeeded': succeeded,
            'failed': failed,
            'queued': queued,
            'halt_reason': halt_reason or '',
        }
