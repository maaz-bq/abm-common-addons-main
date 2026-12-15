# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

from odoo.addons.vat_management.models.vat_api_http import (
    TARGET_MODELS,
    product_vat_code,
    totp_secret_from_env,
    unit_identifier_value,
)
from odoo.addons.vat_management.models.vat_sync_constants import (
    CUSTOMER_MOBILE_TYPES_EXCLUDE,
    credit_note_eligible_picking_domain,
    vat_finished_goods_product_domain,
)

# Odoo always sends 0 (unprocessed). VAT system sets 1 after it ingests the row.
VAT_STTS_FLAG = 0


class VatDataSendWizard(models.TransientModel):
    _name = 'vat.data.send.wizard'
    _description = 'VAT Data Send Wizard'

    target_model = fields.Selection(
        selection=list(TARGET_MODELS),
        string='Target Model',
        required=True,
        default='customer',
    )
    available_count = fields.Integer(
        string='Available Records',
        compute='_compute_available_count',
        readonly=True,
    )
    send_limit = fields.Integer(
        string='Records to Send',
        help='Optional cap on total Odoo records for this click (stable id order). '
             'Defaults to all available; set 0 for no cap. '
             'Records are split into queue jobs of API Settings → Queue Job Batch Limit.',
    )
    result_message = fields.Text(string='Last Result', readonly=True)
    config_batch_size = fields.Integer(
        string='HTTP Batch Size (settings)',
        compute='_compute_config_batch_fields',
        readonly=True,
    )
    config_batch_limit = fields.Integer(
        string='Queue Job Batch Limit (settings)',
        compute='_compute_config_batch_fields',
        readonly=True,
    )
    sale_date_from = fields.Date(
        string='Delivery done from',
        default=lambda self: self._default_sale_date_from(),
        help='Sale and purchase targets: filter by stock.picking.date_done (inclusive).',
    )
    sale_date_to = fields.Date(
        string='Delivery done to',
        default=fields.Date.context_today,
        help='Sale and purchase targets: filter by stock.picking.date_done (inclusive).',
    )

    @api.model
    def _default_sale_date_from(self):
        today = fields.Date.context_today(self)
        if isinstance(today, str):
            today = fields.Date.from_string(today)
        return today.replace(day=1)

    @api.depends()
    def _compute_config_batch_fields(self):
        config = self.env['vat.api.config'].sudo().search([('active', '=', True)], limit=1)
        for wizard in self:
            if config:
                wizard.config_batch_size = config.effective_http_batch_size()
                wizard.config_batch_limit = config.batch_limit or 3000
            else:
                wizard.config_batch_size = 100
                wizard.config_batch_limit = 3000

    @api.model
    def default_get(self, fields_list):
        res = super(VatDataSendWizard, self).default_get(fields_list)
        target = res.get('target_model') or 'customer'
        if target in ('sale', 'purchase'):
            res.setdefault('sale_date_from', self._default_sale_date_from())
            res.setdefault('sale_date_to', fields.Date.context_today(self))
        if 'send_limit' in fields_list or not fields_list:
            res['send_limit'] = self.new(dict(res, target_model=target))._available_record_count()
        return res

    @api.constrains('target_model', 'sale_date_from', 'sale_date_to')
    def _check_sale_date_range(self):
        for wizard in self:
            if wizard.target_model not in ('sale', 'purchase'):
                continue
            if not wizard.sale_date_from or not wizard.sale_date_to:
                raise ValidationError(_(
                    'Delivery done From and To dates are required when sending sales '
                    'or purchases.'
                ))
            if wizard.sale_date_to < wizard.sale_date_from:
                raise ValidationError(_(
                    'Delivery done To must be on or after From.'
                ))

    @api.depends('target_model', 'sale_date_from', 'sale_date_to')
    def _compute_available_count(self):
        for wizard in self:
            wizard.available_count = wizard._available_record_count()

    def _available_record_count(self):
        self.ensure_one()
        model_name, domain = self._source_search_domain()
        return self._source_record_env(model_name).search_count(domain)

    def _source_record_env(self, model_name):
        """Sends use the normal active filter. Archived rows are not included."""
        return self.env[model_name].sudo()

    def _source_search_domain(self):
        self.ensure_one()
        model_name, domain = self._get_source_model_and_domain()
        domain = list(domain)
        if 'active' in self.env[model_name]._fields:
            domain.append(('active', '=', True))
        return model_name, domain

    def _eligibility_search_domain(self, exclude_synced=False):
        """Send eligibility (tag/state/…) without requiring the wizard sync_ok filter."""
        self.ensure_one()
        model_name, domain = self._get_source_model_and_domain(
            exclude_synced=exclude_synced,
        )
        domain = list(domain)
        if 'active' in self.env[model_name]._fields:
            domain.append(('active', '=', True))
        return model_name, domain

    def _record_matches_send_eligibility(self, record, exclude_synced=False):
        """True when ``record`` matches manual-send business rules (FG tag, approve, …)."""
        self.ensure_one()
        if not record:
            return False
        model_name, domain = self._eligibility_search_domain(
            exclude_synced=exclude_synced,
        )
        if record._name != model_name:
            return False
        return bool(
            self._source_record_env(model_name).search_count(
                [('id', '=', record.id)] + domain,
            )
        )

    def _vat_product_is_finished_goods(self, product):
        if not product:
            return False
        return any(product.product_tmpl_id.product_tags_ids.mapped('vat_finished_goods'))

    def _vat_product_is_raw_material(self, product):
        if not product:
            return False
        return any(product.product_tmpl_id.product_tags_ids.mapped('vat_raw_materials'))

    @api.constrains('send_limit')
    def _check_send_limit(self):
        for wizard in self:
            if wizard.send_limit < 0:
                raise UserError(_('Records to send cannot be negative.'))

    @api.onchange('target_model', 'sale_date_from', 'sale_date_to')
    def _onchange_target_model(self):
        self.result_message = False
        if self.target_model in ('sale', 'purchase'):
            if not self.sale_date_from:
                self.sale_date_from = self._default_sale_date_from()
            if not self.sale_date_to:
                self.sale_date_to = fields.Date.context_today(self)
        else:
            self.sale_date_from = False
            self.sale_date_to = False
        self.send_limit = self._available_record_count()

    def _get_source_model_and_domain(self, exclude_synced=True):
        if self.target_model == 'branch':
            domain = [
                ('vat_sale_branch', '=', True),
                ('usage', '=', 'internal'),
                ('state', '=', 'done'),
                ('store_no', '!=', False),
            ]
            if exclude_synced:
                domain.append(('branch_sync_ok', '=', False))
            return 'stock.location', domain
        if self.target_model == 'customer':
            domain = [
                ('parent_id', '=', False),
                ('mobile_customer_type', 'not in', list(CUSTOMER_MOBILE_TYPES_EXCLUDE)),
                ('state', '=', 'approved'),
            ]
            if exclude_synced:
                domain.append(('customer_sync_ok', '=', False))
            return 'res.partner', domain
        if self.target_model == 'supplier':
            domain = [
                ('parent_id', '=', False),
                ('mobile_customer_type', '=', 'vendor'),
                ('state', '=', 'approved'),
            ]
            if exclude_synced:
                domain.append(('supplier_sync_ok', '=', False))
            return 'res.partner', domain
        if self.target_model == 'product':
            domain = [
                ('state', '=', 'approve'),
                ('product_tmpl_id.product_tags_ids.vat_finished_goods', '=', True),
            ]
            if exclude_synced:
                domain.append(('product_sync_ok', '=', False))
            return 'product.product', domain
        if self.target_model == 'unit':
            domain = []
            if exclude_synced:
                domain.append(('unit_sync_ok', '=', False))
            return 'uom.uom', domain
        if self.target_model == 'sale':
            # False/empty wizard dates = no date window (needed for H-DOMAIN retire).
            # Field defaults are 1st-of-month→today; callers that mean "all dates"
            # must pass sale_date_from/sale_date_to=False explicitly on new().
            date_from = self.sale_date_from or None
            date_to = self.sale_date_to or None
            Delivery = self.env['vat.sale.delivery']
            if exclude_synced:
                domain = Delivery.sale_move_line_domain(
                    date_from=date_from, date_to=date_to,
                )
            else:
                domain = Delivery.sale_move_line_domain(
                    date_from=date_from, date_to=date_to,
                )
                domain = [
                    leaf for leaf in domain
                    if not (isinstance(leaf, (list, tuple)) and leaf and leaf[0] == 'sale_sync_ok')
                ]
            return 'stock.move.line', domain
        if self.target_model == 'credit_note':
            return 'account.move.line', [
                ('move_id.type', '=', 'out_refund'),
                ('move_id.state', '=', 'posted'),
            ] + credit_note_eligible_picking_domain() + [
                ('exclude_from_invoice_tab', '=', False),
                ('product_id', '!=', False),
                vat_finished_goods_product_domain('product_id'),
            ]
        if self.target_model == 'purchase':
            date_from = self.sale_date_from or None
            date_to = self.sale_date_to or None
            Receipt = self.env['vat.purchase.receipt']
            if exclude_synced:
                domain = Receipt.purchase_move_line_domain(
                    date_from=date_from, date_to=date_to,
                )
            else:
                domain = Receipt.purchase_move_line_domain(
                    date_from=date_from, date_to=date_to,
                )
                domain = [
                    leaf for leaf in domain
                    if not (
                        isinstance(leaf, (list, tuple))
                        and leaf
                        and leaf[0] == 'purchase_sync_ok'
                    )
                ]
            return 'stock.move.line', domain
        if self.target_model == 'opening_stock':
            return 'stock.inventory.line', [
                ('inventory_id.state', '=', 'done'),
                ('product_id', '!=', False),
                vat_finished_goods_product_domain('product_id'),
            ]
        if self.target_model == 'raw_material':
            domain = [
                ('state', '=', 'approve'),
                ('product_tmpl_id.product_tags_ids.vat_raw_materials', '=', True),
            ]
            if exclude_synced:
                domain.append(('raw_material_sync_ok', '=', False))
            return 'product.product', domain
        if self.target_model == 'wastage':
            return 'stock.scrap', [
                ('state', '=', 'done'),
                ('product_id', '!=', False),
                vat_finished_goods_product_domain('product_id'),
            ]
        return 'uom.uom', []

    def _vat_text(self, value):
        if not value:
            return ''
        return str(value)

    def _vat_company_info_id(self, company=None):
        """Map ``res.company`` to BRGDB ``COMPANYINFOID`` (MSSQL int/bigint).

        See ``custom/13.0/vat-docs/02-mssql-schema.md`` §3: master tables
        (CUSTOMERINFO, SUPPLIERINFO, PRODUCTINFO, RAWMATERIALINFO, …) use
        ``bigint``; some transaction tables use ``int``. The VAT API expects a
        JSON whole number for both (not a string).
        """
        if company and not isinstance(company, models.BaseModel):
            company = self.env['res.company'].browse(company)
        company = company or self.env.company
        company_id = int(company.id)
        if company_id < 0:
            raise UserError(_('Invalid company for VAT COMPANYINFOID.'))
        return company_id

    def _vat_num(self, value):
        try:
            return round(float(value or 0), 4)
        except (TypeError, ValueError):
            return 0.0

    @api.model
    def _unit_identifier_value(self, uom):
        return unit_identifier_value(uom)

    def _product_vat_code(self, product):
        return self._vat_text(product_vat_code(product))

    def _vat_date(self, value):
        if not value:
            return ''
        if isinstance(value, str):
            return value[:10]
        if hasattr(value, 'hour'):
            value = value.date()
        return fields.Date.to_string(value)

    def _compact_row(self, values, required):
        row = {}
        required = set(required)
        for key, value in values.items():
            if key not in required and value in ('', None):
                continue
            row[key] = value
        return row

    def _active_api_config(self):
        return self.env['vat.api.config'].sudo().search([('active', '=', True)], limit=1)

    def _prepare_customer_row(self, partner):
        raise UserError(_('Customer row mapping is not built yet.'))

    def _prepare_supplier_row(self, partner):
        raise UserError(_('Supplier row mapping is not built yet.'))

    def _prepare_product_row(self, product):
        raise UserError(_('Product row mapping is not built yet.'))

    def _prepare_unit_row(self, uom):
        raise UserError(_('Unit row mapping is not built yet.'))

    def _reopen(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'vat.data.send.wizard',
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def _close_with_notification(self, title, message, ntype='success'):
        """Close the wizard and show a toast (do not leave the dialog open).

        Odoo 13 core ignores ``params.next``; vat_management JS honors it.
        """
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': title,
                'message': message,
                'type': ntype,
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }

    def _validate_send_prerequisites(self):
        self.ensure_one()
        config = self._active_api_config()
        if not config:
            raise UserError(_('No active VAT API configuration found.'))
        secret = totp_secret_from_env()
        if not secret:
            raise UserError(_(
                'TOTP_SECRET is not set on the Odoo server. '
                'Set that environment variable before starting Odoo. '
                'Do not store the secret in API Settings.'
            ))
        if self.send_limit < 0:
            raise UserError(_('Records to send cannot be negative.'))
        if config.batch_size <= 0:
            raise UserError(_(
                'HTTP Batch Size must be greater than zero in VAT API Settings.'
            ))
        batch_limit = config.batch_limit or 0
        if batch_limit <= 0:
            raise UserError(_(
                'Queue Job Batch Limit must be greater than zero in VAT API Settings.'
            ))

    def _queue_job_batch_limit(self):
        config = self._active_api_config()
        return config.batch_limit if config else 0

    def _run_bulk_send_core(self, source_ids=None):
        """Load rows and POST via the gateway. Used by queue_job bulk runs only."""
        self.ensure_one()
        self._validate_send_prerequisites()

        model_name, domain = self._source_search_domain()
        record_env = self._source_record_env(model_name)
        available = record_env.search_count(domain)
        if source_ids:
            records = record_env.search(
                [('id', 'in', list(source_ids))] + domain,
                order='id',
            )
        else:
            limit = self.send_limit if self.send_limit > 0 else None
            records = record_env.search(domain, order='id', limit=limit)
        if not records:
            return _('No records found for %s.') % self.target_model

        if self.target_model == 'sale' and model_name == 'stock.move.line':
            rows = self._prepare_sale_rows_from_move_lines(records)
        else:
            method_name = '_prepare_%s_row' % self.target_model
            rows = [getattr(self, method_name)(record) for record in records]
        counts = self.env['vat.api.gateway'].send_rows(self.target_model, rows, wait=True)
        result = _(
            '%d loaded (%d available in Odoo), '
            '%d skipped (duplicate in this send), %d skipped (missing code), '
            '%d sent, %d succeeded, %d failed, %d queued for retry.'
        ) % (
            counts['total'], available, counts['skipped_dup'], counts['skipped_missing'],
            counts['sent'], counts['succeeded'], counts['failed'], counts['queued'],
        )
        if counts['halt_reason']:
            result = '%s %s' % (result, counts['halt_reason'])
        return result

    def action_send_data(self):
        self._validate_send_prerequisites()
        if self.target_model == 'sale':
            self._check_sale_date_range()
        config = self._active_api_config()
        if config and config.sync_phase2_enabled:
            gate = self.env['vat.sync.gate']._gate_for(self.target_model)
            if not gate.is_open():
                raise UserError(_(
                    'Sync gate for %s is BLOCKED (%s). Resume the gate under '
                    'VAT Management → Sync gates before sending.'
                ) % (self.target_model, gate.reason_code or gate.last_error_detail or ''))
            populate = self.send_limit if self.send_limit > 0 else 0
            run_vals = {
                'target': self.target_model,
                'populate_limit': populate,
                'gate_id': gate.id,
            }
            if self.target_model == 'sale':
                run_vals.update({
                    'sale_date_from': self.sale_date_from,
                    'sale_date_to': self.sale_date_to,
                })
            run = self.env['vat.sync.drain.run'].create(run_vals)
            run.with_delay(
                channel='vat_sync_drain',
                description=_('VAT Phase 2 drain: %s (wizard)') % self.target_model,
                identity_key='vat-sync-drain-%s' % self.target_model,
            )._job_drain()
            message = _(
                'Phase 2 drain queued as %s. Track progress under '
                'VAT Management → Sync drain runs.'
            ) % run.name
            self.write({'result_message': message})
            return self._close_with_notification(_('Send queued'), message)

        batch_limit = self._queue_job_batch_limit()
        model_name, domain = self._source_search_domain()
        total_limit = self.send_limit if self.send_limit > 0 else None
        record_ids = self._source_record_env(model_name).search(
            domain, order='id', limit=total_limit,
        ).ids
        if not record_ids:
            message = _('No records found for %s.') % self.target_model
            self.write({'result_message': message})
            return self._close_with_notification(
                _('Nothing to send'), message, ntype='warning',
            )

        chunk_total = (len(record_ids) + batch_limit - 1) // batch_limit
        Run = self.env['vat.data.send.run']
        runs = Run.browse()
        for index in range(chunk_total):
            offset = index * batch_limit
            chunk_ids = record_ids[offset:offset + batch_limit]
            run = Run.create({
                'target_model': self.target_model,
                'send_limit': len(chunk_ids),
                'chunk_index': index + 1,
                'chunk_total': chunk_total,
                'source_record_ids': ','.join(str(record_id) for record_id in chunk_ids),
            })
            run._enqueue_manual_bulk_send()
            runs |= run

        if chunk_total == 1:
            message = _(
                'Bulk send queued as %s (%d records). Track progress under '
                'VAT Management → Bulk send runs (or Queue Jobs).'
            ) % (runs[0].name, len(record_ids))
        else:
            message = _(
                'Bulk send queued as %d jobs (%d records, %d per job). '
                'First: %s. Track under VAT Management → Bulk send runs.'
            ) % (chunk_total, len(record_ids), batch_limit, runs[0].name)
        self.write({'result_message': message})
        return self._close_with_notification(_('Send queued'), message)

    def _prepare_rows_for_scoped(self, target, res_model, record_ids):
        """Build API rows for scoped test sends (explicit model per step)."""
        records = self.env[res_model].sudo().browse(record_ids).exists()
        records = records.sorted(key=lambda record: record.id)
        if target == 'sale' and res_model == 'stock.move.line':
            return self._prepare_sale_rows_from_move_lines(records)
        method_name = '_prepare_%s_row' % target
        prepare = getattr(self, method_name, None)
        if not prepare:
            return []
        return [prepare(record) for record in records]
