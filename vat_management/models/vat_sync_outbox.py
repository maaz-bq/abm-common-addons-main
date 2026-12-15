# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

import logging
import uuid

import requests
from odoo import api, fields, models, _
from odoo.exceptions import AccessError

from odoo.addons.queue_job.exception import RetryableJobError
from odoo.addons.queue_job.job import Job
from odoo.addons.vat_management.models.vat_api_http import (
    HASH_ALGORITHM,
    KEY_PARTS,
    dumps_rows,
    normalize_sync_row,
    payload_hash,
    response_payload,
    retry_after_seconds,
    totp_secret_from_env,
    unit_identifier_value,
)

_logger = logging.getLogger(__name__)

SUCCESS_STATUS = (200, 201)

SYNC_ENTITIES = [
    ('unit', 'Unit'),
    ('branch', 'Branch'),
    ('product', 'Product'),
    ('raw_material', 'Raw Material'),
    ('customer', 'Customer'),
    ('supplier', 'Supplier'),
]
ENTITY_MODEL = {
    'unit': 'uom.uom',
    'branch': 'stock.location',
    'product': 'product.product',
    'raw_material': 'product.product',
    'customer': 'res.partner',
    'supplier': 'res.partner',
}
# Doc 21 dependency registry (hard upstream). Phase 1: product and raw material need their unit.
DEPENDENCIES = {
    'product': ('unit',),
    'raw_material': ('unit',),
}
# Business keys sourced from ``product.product.product_code`` (``product_vat_code()``).
VAT_FG_CODE_KEY_BY_ENTITY = {
    'product': 'PRODUCT_CODE',
    'credit_note': 'ITEM_CODE',
    'purchase': 'ITEM_CODE',
    'opening_stock': 'ITEM_CODE',
    'wastage': 'ITEM_CODE',
}

UNIT_ID_FIELDS = {
    'product': 'UNITID',
    'raw_material': 'MAT_UNITID',
}
OPEN_STATES = ('pending', 'blocked_dependency')

JOB_EVALUATE_NAME = 'vat.master.sync.evaluate_hash'
JOB_POST_NAME = 'vat.master.sync.post_row'
JOB_POST_BATCH_NAME = 'vat.master.sync.post_batch'

MAX_POST_ATTEMPTS = 5
HOLD_RETRY_SECONDS = 300
CONFIG_RETRY_SECONDS = 300


class VatSyncOutbox(models.Model):
    _name = 'vat.sync.outbox'
    _description = 'VAT Master Data Sync Outbox'
    _order = 'id desc'

    entity = fields.Selection(SYNC_ENTITIES, string='Entity', required=True, index=True, readonly=True)
    res_id = fields.Integer(string='Record ID', required=True, index=True, readonly=True)
    record_name = fields.Char(string='Record', readonly=True)
    company_id = fields.Many2one('res.company', string='Company', readonly=True)
    state = fields.Selection(
        [
            ('pending', 'Pending'),
            ('synced', 'Synced'),
            ('failed', 'Failed'),
            ('blocked_dependency', 'Blocked (dependency)'),
        ],
        string='Status',
        default='pending',
        required=True,
        index=True,
        readonly=True,
    )
    payload_hash = fields.Char(string='Payload Hash', readonly=True)
    last_synced_hash = fields.Char(string='Last Synced Hash', readonly=True)
    hash_algorithm = fields.Char(string='Hash Algorithm', default=HASH_ALGORITHM, readonly=True)
    last_synced_at = fields.Datetime(string='Last Synced At', readonly=True)
    last_error = fields.Text(string='Last Error', readonly=True)
    blocked_by = fields.Char(string='Blocked By', readonly=True, index=True)
    attempt_count = fields.Integer(string='POST Attempts', readonly=True)
    sync_operation_id = fields.Char(string='Sync Operation ID', readonly=True, copy=False)
    last_job_uuid = fields.Char(string='Last Job B UUID', readonly=True, copy=False)
    queue_job_id = fields.Many2one('queue.job', string='Last Job B', readonly=True, copy=False, ondelete='set null')
    hold_active = fields.Boolean(string='Sync Paused', compute='_compute_hold_active')

    _sql_constraints = [
        ('vat_sync_outbox_entity_res_uniq', 'unique(entity, res_id)',
         'Only one outbox row per entity and record.'),
    ]

    def _compute_hold_active(self):
        config = self._active_config()
        for outbox in self:
            outbox.hold_active = bool(config and config.sync_hold_active)

    def name_get(self):
        return [(outbox.id, '%s: %s' % (outbox.entity, outbox.record_name or outbox.res_id))
                for outbox in self]

    # ------------------------------------------------------------------
    # Settings
    # ------------------------------------------------------------------
    @api.model
    def _active_config(self):
        return self.env['vat.api.config'].sudo().search([('active', '=', True)], limit=1)

    @api.model
    def entity_enabled(self, entity):
        if entity not in ENTITY_MODEL:
            return False
        config = self._active_config()
        return bool(config and config.auto_sync_enabled_for(entity))

    # ------------------------------------------------------------------
    # Mapping, validation, eligibility
    # ------------------------------------------------------------------
    def _get_record(self):
        self.ensure_one()
        return self.env[ENTITY_MODEL[self.entity]].sudo().browse(self.res_id).exists()

    def _is_eligible(self, record):
        """Same source domain as the manual wizard (approved, tagged, active ...)."""
        self.ensure_one()
        wizard = self.env['vat.data.send.wizard'].sudo().new({'target_model': self.entity})
        model_name, domain = wizard._source_search_domain()
        return bool(wizard._source_record_env(model_name).search_count(
            [('id', '=', record.id)] + domain,
        ))

    @api.model
    def _unit_identifier_value(self, uom):
        return unit_identifier_value(uom)

    def _build_row(self, record):
        """Same `_prepare_*_row` as the POST path, then DEC-075 UNITID and DEC-081 normalization."""
        self.ensure_one()
        wizard = self.env['vat.data.send.wizard'].sudo().new({'target_model': self.entity})
        row = getattr(wizard, '_prepare_%s_row' % self.entity)(record)
        unit_field = UNIT_ID_FIELDS.get(self.entity)
        if unit_field:
            row[unit_field] = self._unit_identifier_value(record.uom_id) if record.uom_id else None
        return normalize_sync_row(row)

    @api.model
    def _product_for_vat_fg_code(self, record):
        if not record:
            return self.env['product.product']
        if record._name == 'product.product':
            return record
        product = getattr(record, 'product_id', False)
        return product or self.env['product.product']

    def _validate_row(self, row, record=None):
        """DEC-073: business keys (nullable columns are not mandatory). Returns error text or ''."""
        self.ensure_one()
        if self.entity == 'unit' and record:
            ident = (record.unique_identifier or '').strip()
            if ident and not ident.isdigit():
                return _(
                    'Unit of measure "%s" has unique identifier "%s"; VAT requires digits only.'
                ) % (record.display_name, ident)
        unit_field = UNIT_ID_FIELDS.get(self.entity)
        if unit_field and record and record.uom_id:
            unit_val = row.get(unit_field)
            if unit_val is None or not isinstance(unit_val, int):
                return _(
                    'Product "%s" uses unit "%s" without a numeric unique identifier (VAT %s). '
                    'Set digits-only unique identifier on the unit, then retry sync.'
                ) % (record.display_name, record.uom_id.display_name, unit_field)
        missing = [
            name for name in KEY_PARTS.get(self.entity, ())
            if row.get(name) is None or not str(row.get(name)).strip()
        ]
        if missing:
            vat_key = VAT_FG_CODE_KEY_BY_ENTITY.get(self.entity)
            if vat_key and vat_key in missing:
                product = self._product_for_vat_fg_code(record)
                if product:
                    return _(
                        'Product "%(product)s" has no product code (product_code). '
                        'Set product code before VAT sync.'
                    ) % {'product': product.display_name}
            return _('Missing required value for %s. Fix it on the Odoo record.') % ', '.join(missing)
        return ''

    def _dependencies(self, record):
        """List of (entity, res_id) hard upstream rows for this record (doc 21)."""
        self.ensure_one()
        result = []
        for dep_entity in DEPENDENCIES.get(self.entity, ()):
            if dep_entity == 'unit' and record.uom_id:
                ident = self.env['uom.uom']._parse_numeric_unique_identifier(
                    record.uom_id.unique_identifier,
                )
                if ident:
                    result.append(('unit', record.uom_id.id))
        return result

    # ------------------------------------------------------------------
    # Enqueue
    # ------------------------------------------------------------------
    @api.model
    def enqueue_records(self, entity, res_ids):
        """Upsert outbox rows and enqueue Job A (debounced by identity_key)."""
        res_ids = [res_id for res_id in res_ids if isinstance(res_id, int)]
        outbox = self.sudo()
        if entity not in ENTITY_MODEL or not res_ids:
            return outbox.browse()
        existing = {
            row.res_id: row
            for row in outbox.search([('entity', '=', entity), ('res_id', 'in', res_ids)])
        }
        rows = outbox.browse()
        for record in self.env[ENTITY_MODEL[entity]].sudo().browse(res_ids).exists():
            row = existing.get(record.id)
            if not row:
                company = record.company_id if 'company_id' in record._fields else False
                row = outbox.create({
                    'entity': entity,
                    'res_id': record.id,
                    'record_name': record.display_name,
                    'company_id': (company or self.env.company).id,
                })
            elif row.state == 'synced':
                row.write({'state': 'pending'})
            row._enqueue_evaluate()
            rows |= row
        return rows

    def _enqueue_evaluate(self):
        self.ensure_one()
        return self.sudo().with_delay(
            description='%s %s #%s' % (JOB_EVALUATE_NAME, self.entity, self.res_id),
            identity_key='vat-sync-hash-%s-%s' % (self.entity, self.res_id),
        )._job_evaluate_hash()

    def _enqueue_post(self, sync_operation_id=None, eta=None):
        """Create Job B. A new job gets a new sync_operation_id; a retry reuses it."""
        self.ensure_one()
        config = self._active_config()
        if config and config.auto_sync_batch_http and not sync_operation_id:
            return self._enqueue_entity_batch_post(self.entity, eta=eta)
        outbox = self.sudo()
        operation_id = sync_operation_id or str(uuid.uuid4())
        values = {}
        if outbox.sync_operation_id != operation_id:
            values['sync_operation_id'] = operation_id
        if not sync_operation_id:
            values['attempt_count'] = 0
        if values:
            outbox.write(values)
        job = outbox.with_delay(
            description='%s %s #%s' % (JOB_POST_NAME, self.entity, self.res_id),
            identity_key='vat-sync-post-%s-%s' % (self.entity, self.res_id),
            eta=eta,
        )._job_post_row(operation_id)
        if isinstance(job, Job):
            # identity_key may have returned an already queued job: keep its operation id.
            actual_id = job.args[0] if job.args else operation_id
            values = {'last_job_uuid': job.uuid}
            if actual_id != outbox.sync_operation_id:
                values['sync_operation_id'] = actual_id
            record = job.db_record()
            if record:
                values['queue_job_id'] = record.id
            outbox.write(values)
        return job

    @api.model
    def _enqueue_entity_batch_post(self, entity, eta=None):
        """Debounced batch POST for one entity (uses HTTP Batch Size from API Settings)."""
        delay_kwargs = {}
        if eta:
            delay_kwargs['eta'] = eta
        return self.sudo().with_delay(
            description='%s %s' % (JOB_POST_BATCH_NAME, entity),
            identity_key='vat-sync-batch-post-%s' % entity,
            **delay_kwargs
        )._job_post_entity_batch(entity)

    @api.model
    def _job_post_entity_batch(self, entity):
        posted = self.post_entity_http_batch(entity)
        config = self._active_config()
        if posted and config and not config.sync_hold_active:
            pending = self.search_count([
                ('entity', '=', entity),
                ('state', '=', 'pending'),
            ])
            if pending:
                self._enqueue_entity_batch_post(entity)
        return posted

    @api.model
    def post_entity_http_batch(self, entity):
        """POST up to HTTP Batch Size pending outbox rows for one entity in one send_rows call."""
        config = self._active_config()
        if not config or not config.auto_sync_enabled_for(entity):
            return 0
        if config.sync_hold_active:
            return 0
        limit = config.effective_http_batch_size()
        candidates = self.sudo().search([
            ('entity', '=', entity),
            ('state', '=', 'pending'),
        ], order='id', limit=limit * 3)
        bundles = []
        for outbox in candidates:
            if len(bundles) >= limit:
                break
            if config.hold_blocks(outbox):
                continue
            record = outbox._get_record()
            if not record or not outbox._is_eligible(record):
                continue
            row = outbox._build_row(record)
            current_hash = payload_hash(row)
            error = outbox._validate_row(row, record=record)
            if error:
                outbox._post_failed(config, error, None, [row], 0, '', log=True)
                continue
            if current_hash == outbox.last_synced_hash:
                outbox.write({
                    'state': 'synced',
                    'payload_hash': current_hash,
                    'last_error': False,
                    'blocked_by': False,
                })
                continue
            outbox.write({'payload_hash': current_hash})
            if outbox._gate_dependencies(record):
                continue
            bundles.append((outbox, row, current_hash))
        if not bundles:
            return 0
        operation_id = str(uuid.uuid4())
        rows = [item[1] for item in bundles]
        gateway = self.env['vat.api.gateway'].sudo()
        counts = gateway.send_rows(entity, rows, wait=True)
        if counts['failed'] or counts['succeeded'] != len(rows):
            error = counts['halt_reason'] or _(
                'Batch POST failed (%(ok)s succeeded, %(fail)s failed).'
            ) % {'ok': counts['succeeded'], 'fail': counts['failed']}
            log_first = True
            for outbox, row, _current_hash in bundles:
                outbox._post_failed(
                    config, error, operation_id, [row], 0, '', log=log_first,
                )
                log_first = False
            return len(bundles)
        for outbox, row, current_hash in bundles:
            outbox._post_succeeded(config, gateway, row, current_hash)
        return len(bundles)

    # ------------------------------------------------------------------
    # Job A: vat.master.sync.evaluate_hash
    # ------------------------------------------------------------------
    def _job_evaluate_hash(self):
        results = []
        for outbox in self.sudo().exists():
            results.append(outbox._evaluate_hash())
        return ', '.join(results)

    def _evaluate_hash(self):
        self.ensure_one()
        config = self._active_config()
        if not config or not config.auto_sync_enabled_for(self.entity):
            return 'disabled'
        record = self._get_record()
        if not record or not self._is_eligible(record):
            return 'skipped'
        row = self._build_row(record)
        values = {
            'record_name': record.display_name,
            'payload_hash': payload_hash(row),
        }
        error = self._validate_row(row, record=record)
        if error:
            values.update({'state': 'failed', 'last_error': error, 'blocked_by': False})
            self.write(values)
            return 'failed'
        if values['payload_hash'] == self.last_synced_hash:
            values.update({'state': 'synced', 'last_error': False, 'blocked_by': False})
            self.write(values)
            return 'synced'
        values.update({'state': 'pending', 'last_error': False, 'blocked_by': False})
        self.write(values)
        if not config.hold_blocks(self):
            self._enqueue_post()
        return 'pending'

    # ------------------------------------------------------------------
    # Job B: vat.master.sync.post_row
    # ------------------------------------------------------------------
    def _job_post_row(self, sync_operation_id):
        outbox = self.sudo().exists()
        if not outbox:
            return 'missing'
        outbox.ensure_one()
        return outbox._post_row(sync_operation_id)

    def _post_row(self, sync_operation_id):
        self.ensure_one()
        if self.sync_operation_id != sync_operation_id:
            return 'superseded'
        config = self._active_config()
        if not config or not config.auto_sync_enabled_for(self.entity):
            return 'disabled'
        if config.hold_blocks(self):
            raise RetryableJobError(
                _('VAT sync is on hold. Waiting for the blocking row to succeed or a manager to release.'),
                seconds=HOLD_RETRY_SECONDS,
                ignore_retry=True,
            )
        record = self._get_record()
        if not record or not self._is_eligible(record):
            return 'skipped'

        # Payload is built at execution time, never from a stored snapshot.
        row = self._build_row(record)
        current_hash = payload_hash(row)
        error = self._validate_row(row, record=record)
        if error:
            self.write({'payload_hash': current_hash})
            return self._post_failed(config, error, None, [row], 0, '')
        if current_hash == self.last_synced_hash:
            self.write({
                'state': 'synced', 'payload_hash': current_hash,
                'last_error': False, 'blocked_by': False,
            })
            return 'synced'
        self.write({'payload_hash': current_hash})

        if self._gate_dependencies(record):
            return 'blocked_dependency'

        secret = totp_secret_from_env()
        if not secret:
            raise RetryableJobError(
                _('TOTP_SECRET is not set on the Odoo server. Auto sync cannot POST.'),
                seconds=CONFIG_RETRY_SECONDS,
                ignore_retry=True,
            )
        return self._post_single(config, secret, row, current_hash, sync_operation_id)

    def _gate_dependencies(self, record):
        """Doc 21: hard upstream rows must be synced. Returns True when blocked (no global hold)."""
        self.ensure_one()
        unsatisfied = []
        for dep_entity, dep_id in self._dependencies(record):
            dep = self.search([('entity', '=', dep_entity), ('res_id', '=', dep_id)], limit=1)
            if dep and dep.state == 'synced' and dep.last_synced_hash \
                    and dep.payload_hash == dep.last_synced_hash:
                continue
            unsatisfied.append((dep_entity, dep_id, dep))
        if not unsatisfied:
            return False
        dep_entity, dep_id, dep = unsatisfied[0]
        message = _('Waiting for %s #%s to sync first.') % (dep_entity, dep_id)
        if dep and dep.state == 'failed':
            message = _('Upstream %s #%s failed to sync: %s') % (dep_entity, dep_id, dep.last_error or '')
        # Persist the blocked state first so a finishing upstream job can find and release this row.
        self.write({
            'state': 'blocked_dependency',
            'blocked_by': '%s:%s' % (dep_entity, dep_id),
            'last_error': message,
        })
        for up_entity, up_id, up in unsatisfied:
            if not up:
                self.enqueue_records(up_entity, [up_id])
            elif up.state != 'failed':
                up._enqueue_evaluate()
        return True

    def _post_single(self, config, secret, row, current_hash, operation_id):
        self.ensure_one()
        gateway = self.env['vat.api.gateway'].sudo()
        endpoint = config._get_endpoint_for(self.entity)
        url = '%s%s' % ((config.base_url or '').rstrip('/'), endpoint)
        timeout = config.timeout or 30
        verify_ssl = config.verify_ssl
        body = dumps_rows([row])
        attempts = self.attempt_count + 1
        self.write({'attempt_count': attempts})
        try:
            response = gateway._post_once(url, body, secret, timeout, verify_ssl, operation_id)
            if response.status_code == 401:
                response = gateway._post_once(url, body, secret, timeout, verify_ssl, operation_id)
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
            gateway._log_batch(
                self.entity, endpoint, [row], 0, False, '', str(exc), sync_operation_id=operation_id,
            )
            return self._post_transient(config, str(exc), operation_id, attempts, None, [row])
        except Exception as exc:
            gateway._log_batch(
                self.entity, endpoint, [row], 0, False, '', str(exc), sync_operation_id=operation_id,
            )
            return self._post_failed(config, str(exc), operation_id, [row], 0, '', log=False)

        status = response.status_code
        payload = response_payload(response)
        text = (response.text or '')[:2000]
        message = payload.get('message') or payload.get('error') or ''
        if status in SUCCESS_STATUS:
            gateway._log_batch(
                self.entity, endpoint, [row], status, True, text, '', sync_operation_id=operation_id,
            )
            return self._post_succeeded(config, gateway, row, current_hash)
        if status in (429, 503):
            error = message or _('HTTP %s from VAT API.') % status
            gateway._log_batch(
                self.entity, endpoint, [row], status, False, text, error, sync_operation_id=operation_id,
            )
            return self._post_transient(
                config, error, operation_id, attempts, retry_after_seconds(payload, status), [row],
            )
        if status == 401:
            message = _('Unauthorized after one new code. Check TOTP_SECRET and the server clock.')
        error = message or _('HTTP %s from VAT API.') % status
        gateway._log_batch(
            self.entity, endpoint, [row], status, False, text, error, sync_operation_id=operation_id,
        )
        return self._post_failed(config, error, operation_id, [row], status, text, log=False)

    def _post_succeeded(self, config, gateway, row, current_hash):
        """DEC-072: last_synced_hash moves only here, after HTTP 200/201."""
        self.ensure_one()
        self.write({
            'state': 'synced',
            'payload_hash': current_hash,
            'last_synced_hash': current_hash,
            'last_synced_at': fields.Datetime.now(),
            'last_error': False,
            'blocked_by': False,
            'attempt_count': 0,
        })
        gateway._mark_sent(self.entity, [row])
        if config.sync_hold_active and config.sync_hold_outbox_id == self:
            config.clear_sync_hold()
        self._release_dependents()
        return 'synced'

    def _post_transient(self, config, error, operation_id, attempts, delay, rows):
        """Timeout / 429 / 503: retry the same operation id with backoff; give up after N attempts."""
        self.ensure_one()
        if attempts >= MAX_POST_ATTEMPTS:
            return self._post_failed(config, error, operation_id, rows, 0, '', log=False)
        self.write({'state': 'pending', 'last_error': error})
        backoff = delay if delay is not None else min(30 * attempts, 300)
        self._enqueue_post(sync_operation_id=operation_id, eta=backoff)
        return 'retry'

    def _post_failed(self, config, error, operation_id, rows, status, text, log=True):
        """Fail the row and apply the global hold (DEC-071)."""
        self.ensure_one()
        if log:
            self.env['vat.api.gateway'].sudo()._log_batch(
                self.entity, config._get_endpoint_for(self.entity), rows, status, False, text, error,
                sync_operation_id=operation_id,
            )
        self.write({'state': 'failed', 'last_error': error, 'blocked_by': False})
        config.activate_sync_hold(self, error)
        return 'failed'

    def _release_dependents(self):
        self.ensure_one()
        blocked = self.search([
            ('state', '=', 'blocked_dependency'),
            ('blocked_by', '=', '%s:%s' % (self.entity, self.res_id)),
        ])
        for outbox in blocked:
            outbox._enqueue_post()

    # ------------------------------------------------------------------
    # Operations
    # ------------------------------------------------------------------
    def _check_manager(self):
        if not (self.env.su or self.env.user.has_group('vat_management.group_vat_manager')):
            raise AccessError(_('Only a VAT Manager can do this.'))

    def action_retry(self):
        """Re-evaluate (Job A) and POST again if still needed. Failed validation stays failed."""
        self._check_manager()
        for outbox in self.sudo().filtered(lambda row: row.state != 'synced'):
            outbox.write({'state': 'pending', 'last_error': False, 'attempt_count': 0})
            outbox._enqueue_evaluate()
        return True

    def action_release_hold(self):
        self._check_manager()
        self._active_config().action_release_sync_hold()
        return True

    @api.model
    def cron_sweep(self):
        """Safety net (A3.4): pick up open rows whose jobs were lost. Respects the global hold."""
        config = self._active_config()
        if not config or not config.auto_sync_enabled or config.sync_hold_active:
            return
        entities = [entity for entity, _label in SYNC_ENTITIES if config.auto_sync_enabled_for(entity)]
        if not entities:
            return
        sweep_limit = config.auto_sync_sweep_limit()
        rows = self.sudo().search([
            ('entity', 'in', entities),
            ('state', 'in', OPEN_STATES),
        ], order='id', limit=sweep_limit)
        if config.auto_sync_batch_http:
            touched = set()
            for outbox in rows:
                touched.add(outbox.entity)
                if not outbox.payload_hash:
                    outbox._enqueue_evaluate()
            for entity in touched:
                if self.search_count([
                    ('entity', '=', entity),
                    ('state', '=', 'pending'),
                    ('payload_hash', '!=', False),
                ]):
                    self._enqueue_entity_batch_post(entity)
            return
        for outbox in rows:
            if outbox.payload_hash:
                outbox._enqueue_post()
            else:
                outbox._enqueue_evaluate()
