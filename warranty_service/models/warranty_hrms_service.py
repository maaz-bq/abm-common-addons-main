# -*- coding: utf-8 -*-

import json
import logging

from odoo import api, fields, models, _
from odoo.addons.queue_job.exception import RetryableJobError
from odoo.addons.bquick_s2s_peer.models.s2s_errors import S2SPeerError

_logger = logging.getLogger(__name__)

WARRANTY_HRMS_CHANNEL = 'warranty_hrms'


class WarrantyHrmsService(models.AbstractModel):
    _name = 'warranty.hrms.service'
    _description = 'Warranty HRMS Push Service'

    @api.model
    def _warranty_push_identity_key(self, picking, event_type):
        return 'warranty_push:%s:%s' % (event_type, picking.id)

    @api.model
    def _get_config(self):
        icp = self.env['ir.config_parameter'].sudo()
        return {
            'enabled': icp.get_param('warranty_service.hrms_enabled') == 'True',
        }

    @api.model
    def _get_delivering_erp_code(self, company=None):
        """ERP instance that validated this picking (may differ from origin_erp)."""
        company = company or self.env.company
        return (getattr(company, 'short_code', None) or company.name or '').strip().upper()

    @api.model
    def _hrms_serial_has_prior_delivery(self, product_serial, exclude_picking_id=None):
        domain = [
            ('product_serial', '=', product_serial),
            ('event_type', '=', 'delivery'),
            ('state', '=', 'success'),
        ]
        if exclude_picking_id:
            domain.append(('picking_id', '!=', exclude_picking_id))
        return bool(self.env['warranty.push.log'].search(domain, limit=1))

    @api.model
    def _resolve_warranty_partners(self, picking):
        delivered_to = picking.partner_id
        sale = picking.sale_id
        sold_by = sale.partner_id if sale else delivered_to
        return sold_by, delivered_to

    @api.model
    def _partner_sync_block(self, partner):
        block = {'name': partner.display_name if partner else ''}
        if partner and 'mobile_customer_type' in partner._fields:
            block['mobile_customer_type'] = partner.mobile_customer_type or False
        return block

    @api.model
    def _partner_is_intercompany(self, partner):
        if not partner:
            return False
        if partner.is_warranty_intercompany:
            return True
        short_codes = {'WBL', 'AEL', 'GDL'}
        if partner.company_id and getattr(partner.company_id, 'short_code', None):
            return partner.company_id.short_code.upper() in short_codes
        return False

    @api.model
    def _get_component_serials_for_lot(self, lot, policy):
        Assembly = self.env['single.line.mo2.assembly']
        assembly = Assembly.search([
            ('finished_lot_id', '=', lot.id),
        ], limit=1, order='id desc')
        if not assembly or not assembly.std_head_id:
            return []

        policy_product_ids = set(policy.component_line_ids.mapped('product_id').ids)
        tracked_products = assembly.std_head_id.rm_line_ids.filtered(
            lambda line: getattr(line, 'track_in_assembly', False)
        ).mapped('product_id')

        component_serials = []
        for raw_line in assembly.raw_serial_line_ids:
            if raw_line.product_id.id not in policy_product_ids:
                continue
            if raw_line.product_id not in tracked_products:
                continue
            if not raw_line.lot_id:
                continue
            component_serials.append({
                'product_id': raw_line.product_id.id,
                'product_name': raw_line.product_id.display_name,
                'lot_id': raw_line.lot_id.id,
                'serial': raw_line.lot_id.name,
            })
        return component_serials

    @api.model
    def _build_delivery_ref(self, picking):
        delivery_date = False
        if picking.date_done:
            delivery_date = fields.Date.to_string(
                fields.Datetime.from_string(picking.date_done).date()
            )
        return {
            'picking_id': picking.id,
            'picking_name': picking.name,
            'sale_order_id': picking.sale_id.id if picking.sale_id else False,
            'sale_order_name': picking.sale_id.name if picking.sale_id else False,
            'delivery_date': delivery_date,
        }

    @api.model
    def _build_delivery_payload(self, picking, lot, product, policy, sold_by, delivered_to):
        intercompany = self._partner_is_intercompany(delivered_to)
        delivered_block = self._partner_sync_block(delivered_to)
        origin_erp = policy.get_origin_erp_code()
        warranty_provider = policy.get_warranty_provider_code()
        is_serial_redelivery = self._hrms_serial_has_prior_delivery(
            lot.name, exclude_picking_id=picking.id,
        )
        payload = {
            'event': 'delivery',
            'origin_erp': origin_erp,
            'warranty_provider': warranty_provider,
            'delivering_erp': self._get_delivering_erp_code(picking.company_id),
            'company_id': picking.company_id.id,
            'product_serial': lot.name,
            'product_id': product.id,
            'product_name': product.display_name,
            'lot_id': lot.id,
            'policy_snapshot': policy.build_policy_snapshot(),
            'sold_by': self._partner_sync_block(sold_by),
            'delivered_to': delivered_block,
            'customer': {
                'name': delivered_block.get('name') or '',
                'is_intercompany': intercompany,
            },
            'intercompany': intercompany,
            'is_serial_redelivery': is_serial_redelivery,
            'delivery_ref': self._build_delivery_ref(picking),
            'component_serials': self._get_component_serials_for_lot(lot, policy),
        }
        if is_serial_redelivery:
            payload['hrms_merge_rules'] = {
                'preserve_on_update': ['origin_erp', 'warranty_provider'],
            }
        return payload

    @api.model
    def _build_return_payload(self, picking, lot, product, policy, sold_by, delivered_to):
        delivered_block = self._partner_sync_block(delivered_to)
        origin_erp = policy.get_origin_erp_code() if policy else self._get_delivering_erp_code(picking.company_id)
        warranty_provider = policy.get_warranty_provider_code() if policy else origin_erp
        return {
            'event': 'return',
            'origin_erp': origin_erp,
            'warranty_provider': warranty_provider,
            'delivering_erp': self._get_delivering_erp_code(picking.company_id),
            'company_id': picking.company_id.id,
            'product_serial': lot.name,
            'product_id': product.id,
            'product_name': product.display_name,
            'lot_id': lot.id,
            'sold_by': self._partner_sync_block(sold_by),
            'delivered_to': delivered_block,
            'customer': {
                'name': delivered_block.get('name') or '',
            },
            'delivery_ref': self._build_delivery_ref(picking),
        }

    @api.model
    def _find_existing_success_log(self, picking, lot, event_type):
        return self.env['warranty.push.log'].search([
            ('picking_id', '=', picking.id),
            ('lot_id', '=', lot.id),
            ('event_type', '=', event_type),
            ('state', '=', 'success'),
        ], limit=1)

    @api.model
    def _create_log(
        self, event_type, picking, lot, product, sold_by, delivered_to,
        policy=None, intercompany=False,
    ):
        origin_erp = policy.get_origin_erp_code() if policy else self._get_delivering_erp_code(picking.company_id)
        warranty_provider = policy.get_warranty_provider_code() if policy else origin_erp
        return self.env['warranty.push.log'].create({
            'event_type': event_type,
            'picking_id': picking.id,
            'lot_id': lot.id,
            'product_id': product.id,
            'sold_by_id': sold_by.id if sold_by else False,
            'delivered_to_id': delivered_to.id if delivered_to else False,
            'partner_id': delivered_to.id if delivered_to else False,
            'policy_id': policy.id if policy else False,
            'intercompany': intercompany,
            'product_serial': lot.name,
            'origin_erp': origin_erp,
            'warranty_provider': warranty_provider,
            'delivering_erp': self._get_delivering_erp_code(picking.company_id),
            'company_id': picking.company_id.id,
            'state': 'pending',
        })

    @api.model
    def _transport_error_retryable(self, error_message):
        if not error_message:
            return False
        low = str(error_message).lower()
        if 'timeout' in low:
            return True
        if '429' in str(error_message) or 'rate limit' in low:
            return True
        if 'http 5' in low or '502' in str(error_message) or '503' in str(error_message):
            return True
        if '504' in str(error_message):
            return True
        if 'could not reach peer' in low or 'connection' in low:
            return True
        return False

    @api.model
    def _apply_transport_results(self, logs, events, transport_result):
        results = (transport_result or {}).get('results') or []
        if len(results) != len(logs):
            message = _('HRMS returned %(got)s results for %(sent)s warranty events.') % {
                'got': len(results),
                'sent': len(logs),
            }
            logs.write({
                'state': 'failed',
                'error_message': message,
            })
            return message, True

        retryable_error = False
        for log, item in zip(logs, results):
            if not isinstance(item, dict) or not item.get('ok'):
                error = (item or {}).get('error') if isinstance(item, dict) else False
                error = error or _('HRMS rejected the warranty event.')
                log.write({
                    'state': 'failed',
                    'error_message': error,
                    'response': json.dumps(item, indent=2, default=str) if item else False,
                })
                continue
            log.write({
                'state': 'success',
                'error_message': False,
                'response': json.dumps(item, indent=2, default=str),
                'hrms_reference': str(
                    item.get('warranty_record_id')
                    or item.get('reference')
                    or ''
                ) or False,
            })
        return False, False

    @api.model
    def _prepare_delivery_logs(self, picking, force=False):
        logs = self.env['warranty.push.log']
        if not picking._is_warranty_customer_delivery():
            return logs

        sold_by, delivered_to = self._resolve_warranty_partners(picking)
        Policy = self.env['warranty.policy']
        for move_line in picking.move_line_ids:
            if not move_line.lot_id or move_line.qty_done <= 0:
                continue
            product = move_line.product_id
            lot = move_line.lot_id
            if product.tracking == 'none':
                continue
            policy = Policy.get_policy_for_product(product, company=picking.company_id)
            if not policy:
                continue
            if not force and self._find_existing_success_log(picking, lot, 'delivery'):
                continue

            intercompany = self._partner_is_intercompany(delivered_to)
            payload = self._build_delivery_payload(
                picking, lot, product, policy, sold_by, delivered_to,
            )
            log = self._create_log(
                'delivery', picking, lot, product, sold_by, delivered_to,
                policy=policy, intercompany=intercompany,
            )
            log.set_payload_json(payload)
            logs |= log
        return logs

    @api.model
    def _prepare_return_logs(self, picking, force=False):
        logs = self.env['warranty.push.log']
        if not picking._is_warranty_customer_return():
            return logs

        sold_by, delivered_to = self._resolve_warranty_partners(picking)
        Policy = self.env['warranty.policy']
        for move_line in picking.move_line_ids:
            if not move_line.lot_id or move_line.qty_done <= 0:
                continue
            product = move_line.product_id
            lot = move_line.lot_id
            if product.tracking == 'none':
                continue
            if not force and self._find_existing_success_log(picking, lot, 'return'):
                continue

            policy = Policy.get_policy_for_product(product, company=picking.company_id)
            payload = self._build_return_payload(
                picking, lot, product, policy, sold_by, delivered_to,
            )
            log = self._create_log(
                'return', picking, lot, product, sold_by, delivered_to,
                policy=policy,
            )
            log.set_payload_json(payload)
            logs |= log
        return logs

    @api.model
    def _mark_logs_skipped(self, logs, message):
        if not logs:
            return
        logs.write({
            'state': 'skipped',
            'error_message': message,
        })

    @api.model
    def _schedule_picking_push_job(self, picking, event_type):
        identity_key = self._warranty_push_identity_key(picking, event_type)
        picking.with_delay(
            channel=WARRANTY_HRMS_CHANNEL,
            identity_key=identity_key,
            description='Warranty %s push for %s' % (event_type, picking.name),
        )._job_push_warranty_to_hrms(event_type)

    @api.model
    def _enqueue_picking_push(self, picking, event_type):
        if event_type == 'delivery':
            logs = self._prepare_delivery_logs(picking)
        elif event_type == 'return':
            logs = self._prepare_return_logs(picking)
        else:
            return self.env['warranty.push.log']

        if not logs:
            return logs

        config = self._get_config()
        if not config['enabled']:
            self._mark_logs_skipped(
                logs,
                _('HRMS warranty push is disabled (Warranty Service → Configuration → Settings).'),
            )
            return logs

        self._schedule_picking_push_job(picking, event_type)
        return logs

    @api.model
    def _execute_picking_push(self, picking, event_type):
        """Background job: S2S batch push for all pending serial logs on a picking."""
        picking.ensure_one()
        config = self._get_config()

        logs = self.env['warranty.push.log'].search([
            ('picking_id', '=', picking.id),
            ('event_type', '=', event_type),
            ('state', '=', 'pending'),
        ], order='id asc')

        if not logs:
            return

        if not config['enabled']:
            self._mark_logs_skipped(
                logs,
                _('HRMS warranty push is disabled (Warranty Service → Configuration → Settings).'),
            )
            return

        events = []
        log_list = self.env['warranty.push.log']
        for log in logs:
            if not log.payload:
                log.write({
                    'state': 'failed',
                    'error_message': _('Missing request payload.'),
                })
                continue
            try:
                parsed = json.loads(log.payload)
            except ValueError:
                log.write({
                    'state': 'failed',
                    'error_message': _('Invalid request payload JSON.'),
                })
                continue
            events.append(parsed)
            log_list |= log

        if not log_list:
            return

        transport = self.env['warranty.sync.transport']
        log_list = log_list.sorted('id')

        try:
            transport_result = transport.push_events(events)
        except S2SPeerError as exc:
            message = exc.args[0] if exc.args else str(exc)
            if not isinstance(message, str):
                message = str(message)
            log_list.write({
                'state': 'failed',
                'error_message': message,
            })
            if self._transport_error_retryable(message):
                raise RetryableJobError(message, seconds=300)
            return

        error_message, batch_failed = self._apply_transport_results(
            log_list, events, transport_result,
        )
        if batch_failed and error_message:
            if self._transport_error_retryable(error_message):
                raise RetryableJobError(error_message, seconds=300)
            return

        failed = log_list.filtered(lambda log: log.state == 'failed')
        if failed:
            sample = failed[0].error_message or _('HRMS push failed')
            if self._transport_error_retryable(sample):
                raise RetryableJobError(sample, seconds=300)

    @api.model
    def process_delivery_picking(self, picking):
        return self._enqueue_picking_push(picking, 'delivery')

    @api.model
    def process_return_picking(self, picking):
        return self._enqueue_picking_push(picking, 'return')

    @api.model
    def retry_picking_push(self, picking, event_type):
        """Re-queue failed/skipped logs for a picking (manual retry)."""
        logs = self.env['warranty.push.log'].search([
            ('picking_id', '=', picking.id),
            ('event_type', '=', event_type),
            ('state', 'in', ('failed', 'skipped')),
        ])
        if not logs:
            return self.env['warranty.push.log']

        config = self._get_config()
        if not config['enabled']:
            self._mark_logs_skipped(
                logs,
                _('HRMS warranty push is disabled (Warranty Service → Configuration → Settings).'),
            )
            return logs

        logs.write({'state': 'pending', 'error_message': False, 'response': False})
        self._schedule_picking_push_job(picking, event_type)
        return logs
