# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

import requests

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.vat_management.models.vat_api_http import (
    API_MAX_BODY_BYTES,
    API_MAX_ROWS,
    generate_totp,
    response_payload,
    totp_secret_from_env,
)


class VatApiConfig(models.Model):
    _name = 'vat.api.config'
    _description = 'VAT API Config'
    _order = 'id desc'

    name = fields.Char(string='Name', required=True, default='VAT API')
    base_url = fields.Char(
        string='Base URL',
        required=True,
        default='https://abm-vat-tax.vercel.app',
    )
    endpoint_branch = fields.Char(string='Branch Endpoint', default='/api/branches')
    endpoint_customer = fields.Char(string='Customer Endpoint', default='/api/customers')
    endpoint_supplier = fields.Char(string='Supplier Endpoint', default='/api/suppliers')
    endpoint_product = fields.Char(string='Product Endpoint', default='/api/products')
    endpoint_unit = fields.Char(string='Unit Endpoint', default='/api/units')
    endpoint_sale = fields.Char(string='Sale Endpoint', default='/api/sales')
    endpoint_credit_note = fields.Char(string='Credit Note Endpoint', default='/api/credit-debit-notes')
    endpoint_purchase = fields.Char(string='Purchase Endpoint', default='/api/purchases')
    endpoint_opening_stock = fields.Char(string='Opening Stock Endpoint', default='/api/opening-stock')
    endpoint_raw_material = fields.Char(string='Raw Material Endpoint', default='/api/raw-materials')
    endpoint_wastage = fields.Char(string='Wastage Endpoint', default='/api/wastage')
    timeout = fields.Integer(string='Timeout (seconds)', default=30)
    batch_size = fields.Integer(
        string='HTTP Batch Size',
        default=100,
        help='Maximum rows per HTTP POST to the VAT API (within one queue job).',
    )
    batch_limit = fields.Integer(
        string='Queue Job Batch Limit',
        default=3000,
        help='Maximum Odoo source records per manual bulk queue job or auto-sync sweep slice. '
             'Send Data splits the full selection into multiple queue jobs of this size.',
    )
    http_max_body_bytes = fields.Integer(
        string='Max HTTP Body Bytes',
        default=800000,
        help='Maximum JSON body size per POST when splitting rows (manual send and auto-sync). '
             'Capped at %(max)s (VAT API default; see GET /api/limits).' % {'max': API_MAX_BODY_BYTES},
    )
    auto_sync_batch_http = fields.Boolean(
        string='Batch Auto-Sync HTTP Posts',
        default=True,
        help='When enabled, pending master outbox rows of the same entity are POSTed together '
             'up to HTTP Batch Size. When disabled, each outbox row uses its own HTTP POST.',
    )
    sync_phase2_enabled = fields.Boolean(
        string='Enable Phase 2 Gate/State Sync',
        default=True,
        help='Use sync gates, state rows, and drain jobs for Send Data and auto-sync. '
             'When off, legacy bulk jobs and Phase 1 outbox are used.',
    )
    sync_grain_complete_qty = fields.Boolean(
        string='Grain-complete POST qty (sale/purchase)',
        default=True,
        help='Phase 2 drain sums qty_done for the full picking grain before POST, '
             'not only move lines in the current batch.',
    )
    sync_hold_incomplete_grain = fields.Boolean(
        string='Hold incomplete grains',
        default=True,
        help='Do not POST when open sync states do not cover the full grain '
             '(H-INCOMPLETE-GRAIN).',
    )
    sync_ok_requires_grain_qty_match = fields.Boolean(
        string='Sync OK only when POST qty matches grain',
        default=True,
        help='Set sale_sync_ok / purchase_sync_ok only when posted qty equals '
             'the sum of qty_done on the picking for that product code.',
    )
    sync_phase2_grain_states = fields.Boolean(
        string='Grain-level sync states (sale/purchase)',
        default=False,
        help='One vat.sync.state per picking + product code (stock.picking + sub_key) '
             'instead of one row per move line. Legacy line-level sent_ok rows remain '
             'for reporting until retired.',
    )
    verify_ssl = fields.Boolean(string='Verify SSL', default=True)
    active = fields.Boolean(string='Active', default=True)
    auto_sync_enabled = fields.Boolean(
        string='Enable Auto Sync (Phase 1)',
        default=False,
        help='Master switch. When on, saves of enabled master records go through the '
             'sync outbox (hash check, one POST per record) instead of an immediate push. '
             'The manual Send Data wizard is not affected.',
    )
    auto_sync_unit = fields.Boolean(string='Auto Sync Units', default=True)
    auto_sync_product = fields.Boolean(string='Auto Sync Products', default=True)
    auto_sync_raw_material = fields.Boolean(string='Auto Sync Raw Materials', default=True)
    auto_sync_branch = fields.Boolean(string='Auto Sync Branches', default=True)
    auto_sync_customer = fields.Boolean(string='Auto Sync Customers', default=True)
    auto_sync_supplier = fields.Boolean(string='Auto Sync Suppliers', default=True)
    nightly_master_resync_enabled = fields.Boolean(
        string='Nightly VAT Resync (01:00)',
        default=True,
        help='When enabled, the daily cron (01:00 Asia/Dhaka) enqueues Phase 2 drains '
             'for units, branches, products, raw materials, customers, suppliers, and sales that '
             'are not sync_ok (including masters cleared after a mapped-field edit).',
    )
    auto_eligibility_enabled = fields.Boolean(
        string='Enable automated delivery eligibility',
        compute='_compute_auto_eligibility_enabled',
        inverse='_inverse_auto_eligibility_enabled',
        help='When off (default), validating a done outgoing delivery does not enqueue '
             'cap/sequence eligibility jobs and the nightly eligibility cron no-ops. '
             'VAT Managers can still mark deliveries eligible manually. Stored in system '
             'parameter vat_management.auto_eligibility_enabled.',
    )

    @api.depends()
    def _compute_auto_eligibility_enabled(self):
        enabled = self.env['vat.eligibility.evaluator'].auto_eligibility_enabled()
        for config in self:
            config.auto_eligibility_enabled = enabled

    def _inverse_auto_eligibility_enabled(self):
        Evaluator = self.env['vat.eligibility.evaluator']
        for config in self:
            Evaluator.set_auto_eligibility_enabled(config.auto_eligibility_enabled)
    sync_hold_active = fields.Boolean(string='Sync Paused', readonly=True, copy=False)
    sync_hold_outbox_id = fields.Many2one(
        'vat.sync.outbox',
        string='Blocking Outbox Row',
        readonly=True,
        copy=False,
        ondelete='set null',
    )
    sync_hold_reason = fields.Text(string='Hold Reason', readonly=True, copy=False)
    sync_hold_date = fields.Datetime(string='Hold Since', readonly=True, copy=False)

    @api.constrains('batch_size', 'batch_limit', 'http_max_body_bytes')
    def _check_batch_limits_positive(self):
        for config in self:
            if config.batch_size <= 0:
                raise UserError(_('HTTP Batch Size must be greater than zero.'))
            if config.batch_limit <= 0:
                raise UserError(_('Queue Job Batch Limit must be greater than zero.'))
            if config.http_max_body_bytes <= 0:
                raise UserError(_('Max HTTP Body Bytes must be greater than zero.'))

    def effective_http_batch_size(self):
        """Rows per HTTP POST (manual send and auto-sync batch mode)."""
        self.ensure_one()
        size = max(1, self.batch_size or 100)
        return min(size, API_MAX_ROWS)

    def effective_http_max_body_bytes(self):
        self.ensure_one()
        size = max(1024, self.http_max_body_bytes or 800000)
        return min(size, API_MAX_BODY_BYTES)

    def auto_sync_sweep_limit(self):
        """Open outbox rows picked up per cron sweep (same default as queue job batch limit)."""
        self.ensure_one()
        return max(1, self.batch_limit or 3000)

    def auto_sync_enabled_for(self, entity):
        self.ensure_one()
        field_name = 'auto_sync_%s' % entity
        return bool(self.auto_sync_enabled and field_name in self._fields and self[field_name])

    def hold_blocks(self, outbox):
        """True when the global hold is on and `outbox` is not the blocking row."""
        self.ensure_one()
        return bool(self.sync_hold_active and self.sync_hold_outbox_id != outbox)

    def activate_sync_hold(self, outbox, reason):
        """DEC-071: stop every other Job B until the blocking row succeeds or a manager releases."""
        self.ensure_one()
        if self.sync_hold_active:
            return
        self.sudo().write({
            'sync_hold_active': True,
            'sync_hold_outbox_id': outbox.id,
            'sync_hold_reason': reason or '',
            'sync_hold_date': fields.Datetime.now(),
        })

    def clear_sync_hold(self):
        self.ensure_one()
        self.sudo().write({
            'sync_hold_active': False,
            'sync_hold_outbox_id': False,
            'sync_hold_reason': False,
            'sync_hold_date': False,
        })

    def action_test_connection(self):
        """Reachability check from the Odoo server (not the user's PC or browser)."""
        self.ensure_one()
        base_url = (self.base_url or '').strip().rstrip('/')
        if not base_url:
            raise UserError(_('Enter a base URL first.'))
        timeout = min(self.timeout or 30, 15)
        verify_ssl = self.verify_ssl
        limits_url = '%s/api/limits' % base_url
        probe_path = self.endpoint_unit or '/api/units'
        probe_url = '%s%s' % (base_url, probe_path)
        secret = totp_secret_from_env()
        headers = {'Accept': 'application/json'}
        limits_detail = ''
        if secret:
            headers['X-TOTP-Code'] = generate_totp(secret)
        try:
            limits_response = requests.get(
                limits_url,
                headers=dict(headers),
                timeout=timeout,
                verify=verify_ssl,
            )
            if limits_response.status_code == 200:
                limits_payload = response_payload(limits_response)
                max_rows = limits_payload.get('maxRows')
                max_body = limits_payload.get('maxBodyBytes')
                if max_rows is not None and max_body is not None:
                    limits_detail = _(
                        ' API limits: maxRows=%s, maxBodyBytes=%s.'
                    ) % (max_rows, max_body)
        except requests.exceptions.RequestException:
            limits_detail = ''

        request_kw = {
            'url': probe_url,
            'headers': dict(headers),
            'timeout': timeout,
            'verify': verify_ssl,
        }
        if secret:
            request_kw['params'] = {'UNITCODE': '__odoo_connection_test__'}
        try:
            response = requests.get(**request_kw)
        except requests.exceptions.SSLError as exc:
            raise UserError(_(
                'SSL verification failed for %(url)s: %(err)s. '
                'Turn off Verify SSL only if you trust this host.'
            ) % {'url': base_url, 'err': exc})
        except requests.exceptions.ConnectionError as exc:
            raise UserError(_(
                'Could not connect to %(url)s from this Odoo server: %(err)s. '
                'Ping from your PC is not a reliable check — the queue worker must '
                'reach the host (VPN, firewall, routing).'
            ) % {'url': base_url, 'err': exc})
        except requests.exceptions.Timeout:
            raise UserError(_(
                'Timed out after %(sec)s s connecting to %(url)s from this Odoo server.'
            ) % {'sec': timeout, 'url': base_url})
        except requests.exceptions.RequestException as exc:
            raise UserError(_('Request to %(url)s failed: %(err)s') % {
                'url': base_url, 'err': exc,
            })

        status = response.status_code
        payload = response_payload(response)
        detail = payload.get('message') or payload.get('error') or ''
        if not secret and status == 401:
            message = _(
                'The VAT API at %(url)s answered HTTP %(status)s (auth required). '
                'TOTP_SECRET is not set on the Odoo process — set it before sending data.'
            ) % {'url': base_url, 'status': status}
            notif_type = 'warning'
        elif status == 401:
            message = _(
                'Reachable but unauthorized (HTTP 401). Check TOTP_SECRET matches the VAT API '
                'and that the Odoo server clock is accurate.%s'
            ) % (' %s' % detail if detail else '')
            notif_type = 'danger'
        elif status in (200, 201, 404):
            message = _(
                'Connection OK. HTTP %(status)s from %(url)s.%(detail)s%(limits)s'
            ) % {
                'status': status,
                'url': probe_url,
                'detail': ' %s' % detail if detail else '',
                'limits': limits_detail,
            }
            notif_type = 'success'
        else:
            message = _(
                'Connected to %(url)s but got HTTP %(status)s.%(detail)s '
                'Check base URL and endpoints in API Settings.'
            ) % {
                'url': probe_url,
                'status': status,
                'detail': ' %s' % detail if detail else '',
            }
            notif_type = 'warning'

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('VAT API connection test'),
                'message': message,
                'type': notif_type,
                'sticky': False,
            },
        }

    def action_release_sync_hold(self):
        """VAT Manager releases the hold (audited in API Logs) and re-checks the blocking row."""
        if not (self.env.su or self.env.user.has_group('vat_management.group_vat_manager')):
            raise AccessError(_('Only a VAT Manager can release the sync hold.'))
        for config in self.sudo().filtered('sync_hold_active'):
            blocker = config.sync_hold_outbox_id
            reason = config.sync_hold_reason or ''
            config.clear_sync_hold()
            self.env['vat.api.log'].sudo().create({
                'user_id': self.env.user.id,
                'target_model': blocker.entity if blocker else False,
                'success': True,
                'sync_operation_id': blocker.sync_operation_id if blocker else False,
                'error_message': _('Sync hold released by %s. Previous reason: %s') % (
                    self.env.user.name, reason),
            })
            if blocker:
                blocker.action_retry()
            self.env['vat.sync.outbox'].sudo().cron_sweep()
        return True

    def _get_endpoint_for(self, target_model):
        endpoint_map = {
            'branch': self.endpoint_branch or '/api/branches',
            'customer': self.endpoint_customer or '/api/customers',
            'supplier': self.endpoint_supplier or '/api/suppliers',
            'product': self.endpoint_product or '/api/products',
            'unit': self.endpoint_unit or '/api/units',
            'sale': self.endpoint_sale or '/api/sales',
            'credit_note': self.endpoint_credit_note or '/api/credit-debit-notes',
            'purchase': self.endpoint_purchase or '/api/purchases',
            'opening_stock': self.endpoint_opening_stock or '/api/opening-stock',
            'raw_material': self.endpoint_raw_material or '/api/raw-materials',
            'wastage': self.endpoint_wastage or '/api/wastage',
        }
        return endpoint_map.get(target_model, endpoint_map['customer'])

    @api.model
    def cron_enqueue_unsynced_masters(self):
        """Daily job: Phase 2 drains for unsynced masters and sales.

        Mapped-field edits clear master sync_ok; this cron posts those rows
        overnight, then sales (sale_sync_ok = False / pending delivery lines).
        """
        config = self.sudo().search([('active', '=', True)], limit=1)
        if (
            not config
            or not config.sync_phase2_enabled
            or not config.nightly_master_resync_enabled
        ):
            return True
        Drain = self.env['vat.sync.drain.run'].sudo()
        # Masters before sales so PRODUCTINFO / CUSTOMERINFO exist for R-03/R-04.
        for target in (
            'unit', 'branch', 'product', 'raw_material', 'customer', 'supplier', 'sale',
        ):
            Drain.enqueue_drain(target, populate_limit=0)
        return True
