# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

import logging

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)

VAT_ELIGIBILITY_CHANNEL = 'vat_eligibility'


class StockPicking(models.Model):
    _inherit = 'stock.picking'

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
        help='True when every tracked FG move line on this picking was accepted by the VAT API.',
    )

    def _vat_is_outgoing_delivery(self):
        self.ensure_one()
        return self.picking_type_id.code == 'outgoing'

    def _vat_is_incoming_receipt(self):
        self.ensure_one()
        if self.picking_type_id.code != 'incoming' or not self.purchase_id:
            return False
        if self.move_lines.filtered('origin_returned_move_id'):
            return False
        return True

    def _vat_management_eligible_kind_maps(self):
        """Batch classify outgoing deliveries / incoming PO receipts (no N+1)."""
        if not self:
            return set(), set()
        self.mapped('picking_type_id.code')
        self.mapped('purchase_id')
        self.env['stock.move'].flush(['picking_id', 'origin_returned_move_id'])
        self.env.cr.execute(
            """
            SELECT DISTINCT picking_id
            FROM stock_move
            WHERE picking_id IN %s
              AND origin_returned_move_id IS NOT NULL
            """,
            (tuple(self.ids),),
        )
        return_ids = {row[0] for row in self.env.cr.fetchall()}
        outgoing_ids = set()
        incoming_ids = set()
        for picking in self:
            code = picking.picking_type_id.code
            if code == 'outgoing':
                outgoing_ids.add(picking.id)
            elif (
                code == 'incoming'
                and picking.purchase_id
                and picking.id not in return_ids
            ):
                incoming_ids.add(picking.id)
        return outgoing_ids, incoming_ids

    def _vat_management_check_eligible_write(self, vals):
        if self.env.context.get('vat_eligibility_engine'):
            return
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can edit VAT API Eligible.'))

        Evaluator = self.env['vat.eligibility.evaluator']
        outgoing_ids, incoming_ids = self._vat_management_eligible_kind_maps()

        sale_synced_ids = set()
        purchase_synced_ids = set()
        if self.ids:
            self.env['stock.move.line'].flush([
                'picking_id', 'qty_done', 'sale_sync_ok', 'purchase_sync_ok',
            ])
            self.env.cr.execute(
                """
                SELECT DISTINCT picking_id
                FROM stock_move_line
                WHERE picking_id IN %s
                  AND qty_done > 0
                  AND sale_sync_ok
                """,
                (tuple(self.ids),),
            )
            sale_synced_ids = {row[0] for row in self.env.cr.fetchall()}
            self.env.cr.execute(
                """
                SELECT DISTINCT picking_id
                FROM stock_move_line
                WHERE picking_id IN %s
                  AND purchase_sync_ok
                """,
                (tuple(self.ids),),
            )
            purchase_synced_ids = {row[0] for row in self.env.cr.fetchall()}

        for picking in self:
            if picking.vat_api_sent:
                raise UserError(_(
                    'Cannot change VAT API Eligible on %(name)s: the picking '
                    'has already been sent to the VAT API.'
                ) % {'name': picking.name})
            if picking.id in outgoing_ids and (
                picking.vat_api_sent or picking.id in sale_synced_ids
            ):
                raise UserError(_(
                    'Cannot change VAT API Eligible on %(name)s: one or more '
                    'move lines are already sale sync OK.'
                ) % {'name': picking.name})
            if picking.id in incoming_ids and picking.id in purchase_synced_ids:
                raise UserError(_(
                    'Cannot change VAT API Eligible on %(name)s: one or more '
                    'move lines are already purchase sync OK.'
                ) % {'name': picking.name})

        if vals.get('vat_api_eligible'):
            synced_by_company = {}
            self.mapped('date_done')
            self.mapped('company_id')
            for picking in self:
                if picking.state != 'done':
                    raise UserError(_(
                        'Only done pickings can be marked as VAT API Eligible.'
                    ))
                if picking.id in outgoing_ids:
                    company = picking.company_id
                    if company.id not in synced_by_company:
                        synced_by_company[company.id] = (
                            Evaluator._company_synced_datetimes(company)
                        )
                    if Evaluator.later_sale_synced_blocks(
                        picking,
                        synced_datetimes=synced_by_company[company.id],
                    ):
                        raise UserError(_(
                            'Cannot mark %(name)s eligible: a later FG delivery '
                            '(by date done) is already sent to VAT.'
                        ) % {'name': picking.name})
                elif picking.id in incoming_ids:
                    pass
                else:
                    raise UserError(_(
                        'Only outgoing customer deliveries or incoming purchase '
                        'receipts can be marked as VAT API Eligible.'
                    ))

    def _vat_sale_move_lines(self):
        """Move lines on these pickings that are sent as SALESINFO (DEC-087)."""
        return self.env['stock.move.line'].sudo().search(
            self.env['vat.sale.delivery'].sale_move_line_domain(picking_ids=self.ids),
            order='picking_id, id',
        )

    def _vat_tracked_sale_move_lines(self):
        """FG qty lines on eligible done deliveries (includes sale_sync_ok)."""
        return self.env['stock.move.line'].sudo().search(
            self.env['vat.sale.delivery'].sale_tracked_move_line_domain(
                picking_ids=self.ids,
            ),
            order='picking_id, id',
        )

    def _vat_purchase_move_lines(self):
        """Move lines on these receipts that are sent as PURCHASEINFO."""
        return self.env['stock.move.line'].sudo().search(
            self.env['vat.purchase.receipt'].purchase_move_line_domain(picking_ids=self.ids),
            order='picking_id, id',
        )

    def _vat_tracked_purchase_move_lines(self):
        """FG qty lines on eligible done receipts (includes purchase_sync_ok)."""
        return self.env['stock.move.line'].sudo().search(
            self.env['vat.purchase.receipt'].purchase_tracked_move_line_domain(
                picking_ids=self.ids,
            ),
            order='picking_id, id',
        )

    @api.constrains('vat_api_sent', 'vat_api_eligible')
    def _check_vat_api_sent_requires_eligible(self):
        for picking in self:
            if picking.vat_api_sent and not picking.vat_api_eligible:
                raise ValidationError(_(
                    'VAT API Sent can only be set when the delivery is VAT API Eligible.'
                ))

    def _vat_management_check_sent_write(self, vals):
        if self.env.context.get('vat_api_skip_sent_check'):
            return
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can edit VAT API Sent.'))

        if vals.get('vat_api_sent') is False and any(picking.vat_api_sent for picking in self):
            if not self.env.context.get('vat_allow_clear_vat_api_sent'):
                raise UserError(_(
                    'VAT API Sent cannot be unset once it has been marked as sent. '
                    'Use the testing reset under VAT Management configuration.'
                ))

        if vals.get('vat_api_sent'):
            for picking in self:
                eligible = vals.get('vat_api_eligible', picking.vat_api_eligible)
                if not eligible:
                    raise UserError(_(
                        'VAT API Sent can only be set when the delivery is VAT API Eligible.'
                    ))

    def _vat_recompute_vat_api_sent(self):
        """Set ``vat_api_sent`` when all tracked FG lines on the picking are sync OK."""
        SaleDelivery = self.env['vat.sale.delivery']
        PurchaseReceipt = self.env['vat.purchase.receipt']
        for picking in self:
            new_value = False
            if (
                picking.vat_api_eligible
                and picking.state == 'done'
                and picking._vat_is_outgoing_delivery()
            ):
                lines = self.env['stock.move.line'].sudo().search(
                    SaleDelivery.sale_tracked_move_line_domain(picking_ids=picking.ids),
                )
                new_value = bool(lines) and all(line.sale_sync_ok for line in lines)
            elif (
                picking.vat_api_eligible
                and picking.state == 'done'
                and picking._vat_is_incoming_receipt()
            ):
                lines = self.env['stock.move.line'].sudo().search(
                    PurchaseReceipt.purchase_tracked_move_line_domain(
                        picking_ids=picking.ids,
                    ),
                )
                new_value = bool(lines) and all(line.purchase_sync_ok for line in lines)
            if picking.vat_api_sent != new_value:
                picking.with_context(vat_api_skip_sent_check=True).write({
                    'vat_api_sent': new_value,
                })

    def _vat_sale_invoice_lines(self):
        """Posted invoice lines for credit-note auto sync (unchanged path)."""
        lines = self.env['account.move.line']
        for picking in self.filtered('vat_api_eligible'):
            sale_lines = picking.move_lines.filtered(
                lambda move: move.state == 'done' and move.sale_line_id,
            ).mapped('sale_line_id')
            if not sale_lines:
                continue
            lines |= sale_lines.mapped('invoice_lines').filtered(
                lambda aml: aml.move_id.state == 'posted'
                and aml.move_id.type == 'out_refund'
                and aml.product_id
                and not aml.exclude_from_invoice_tab
            )
        return lines

    def write(self, vals):
        propagate = 'vat_api_eligible' in vals
        if propagate:
            self._vat_management_check_eligible_write(vals)
        if 'vat_api_sent' in vals:
            self._vat_management_check_sent_write(vals)
        becoming_done = vals.get('state') == 'done'
        result = super(StockPicking, self).write(vals)
        if propagate and vals.get('vat_api_eligible') is False:
            self.with_context(vat_api_skip_sent_check=True).write({'vat_api_sent': False})
        if becoming_done:
            self.filtered(
                lambda picking: picking.state == 'done' and picking._vat_is_outgoing_delivery()
            )._vat_schedule_eligibility_job()
        if (propagate or becoming_done) and not self.env.context.get('vat_eligibility_engine'):
            self._vat_schedule_sale_credit()
            self._vat_schedule_purchase_receipt()
        return result

    @api.model
    def create(self, vals):
        picking = super(StockPicking, self).create(vals)
        if picking.state == 'done' and picking._vat_is_outgoing_delivery():
            picking._vat_schedule_eligibility_job()
        picking._vat_schedule_sale_credit()
        picking._vat_schedule_purchase_receipt()
        return picking

    def action_done(self):
        result = super(StockPicking, self).action_done()
        self.filtered(
            lambda picking: picking.state == 'done' and picking._vat_is_outgoing_delivery()
        )._vat_schedule_eligibility_job()
        return result

    def _vat_schedule_eligibility_job(self):
        """Enqueue eligibility on a dedicated channel so validate stays fast."""
        if not self.env['vat.eligibility.evaluator'].auto_eligibility_enabled():
            return
        for picking in self:
            # delayable import kept local so missing queue_job does not break import.
            picking.with_delay(
                channel=VAT_ELIGIBILITY_CHANNEL,
                description='VAT eligibility: %s' % (picking.name or picking.id),
                identity_key='vat-eligibility-picking-%s' % picking.id,
            )._vat_job_evaluate_eligibility()

    def _vat_job_evaluate_eligibility(self):
        self.ensure_one()
        self.env['vat.eligibility.evaluator'].evaluate_picking(self)
        return True

    @api.model
    def _vat_job_evaluate_scoped(self, company_id, date_start, date_end):
        """Background scoped re-evaluate (caps wizard / manual re-evaluate)."""
        company = self.env['res.company'].browse(company_id)
        if not company.exists():
            return True
        start = fields.Date.from_string(date_start)
        end = fields.Date.from_string(date_end)
        return self.env['vat.eligibility.evaluator'].with_context(
            vat_eligibility_force_eval=True,
        ).evaluate_scoped(company, start, end)

    @api.model
    def cron_vat_evaluate_eligibility(self):
        """Nightly entry point (03:00 Asia/Dhaka when cron is enabled)."""
        return self.env['vat.eligibility.evaluator'].cron_evaluate_all_companies()

    def _vat_schedule_sale_credit(self):
        gateway = self.env['vat.api.gateway']
        pickings = self.filtered(
            lambda picking: (
                picking.state == 'done'
                and picking._vat_is_outgoing_delivery()
                and picking.vat_api_eligible
            )
        )
        sale_move_lines = pickings._vat_sale_move_lines()
        if sale_move_lines:
            try:
                gateway.schedule('sale', sale_move_lines.ids)
            except UserError as exc:
                # Eligibility / mark must not roll back when a line is not yet
                # ready to POST (e.g. blank PRODUCT_CODE). Send Data / drain
                # will surface those rows later.
                _logger.warning(
                    'VAT sale schedule skipped after eligibility on %s: %s',
                    pickings.mapped('name'),
                    exc,
                )
        credit_lines = pickings._vat_sale_invoice_lines()
        if credit_lines:
            try:
                gateway.schedule('credit_note', credit_lines.ids)
            except UserError as exc:
                _logger.warning(
                    'VAT credit schedule skipped after eligibility on %s: %s',
                    pickings.mapped('name'),
                    exc,
                )

    def _vat_schedule_purchase_receipt(self):
        gateway = self.env['vat.api.gateway']
        pickings = self.filtered(
            lambda picking: (
                picking.state == 'done'
                and picking._vat_is_incoming_receipt()
                and picking.vat_api_eligible
            )
        )
        purchase_move_lines = pickings._vat_purchase_move_lines()
        if purchase_move_lines:
            try:
                gateway.schedule('purchase', purchase_move_lines.ids)
            except UserError as exc:
                _logger.warning(
                    'VAT purchase schedule skipped after eligibility on %s: %s',
                    pickings.mapped('name'),
                    exc,
                )

    def action_toggle_vat_api_eligible(self):
        self.ensure_one()
        new_value = not self.vat_api_eligible
        self._vat_management_check_eligible_write({'vat_api_eligible': new_value})
        self.write({'vat_api_eligible': new_value})

    def action_set_vat_api_eligible(self):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can edit VAT API Eligible.'))

        marked = self.env['stock.picking']
        skipped_eligible = self.env['stock.picking']
        skipped_not_done = self.env['stock.picking']
        skipped_not_vat_kind = self.env['stock.picking']

        outgoing_ids, incoming_ids = self._vat_management_eligible_kind_maps()
        vat_kind_ids = outgoing_ids | incoming_ids

        for picking in self:
            if picking.id not in vat_kind_ids:
                skipped_not_vat_kind |= picking
            elif picking.state != 'done':
                skipped_not_done |= picking
            elif picking.vat_api_eligible:
                skipped_eligible |= picking
            else:
                marked |= picking

        if marked:
            marked.write({'vat_api_eligible': True})

        message_parts = []
        if marked:
            message_parts.append(_('%d marked') % len(marked))
        if skipped_eligible:
            message_parts.append(_('%d skipped (already eligible)') % len(skipped_eligible))
        if skipped_not_done:
            message_parts.append(_('%d skipped (not done)') % len(skipped_not_done))
        if skipped_not_vat_kind:
            message_parts.append(_(
                '%d skipped (not outgoing delivery or incoming purchase receipt)'
            ) % len(skipped_not_vat_kind))

        if not message_parts:
            message = _('No deliveries were updated.')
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

        unmarked = self.env['stock.picking']
        skipped_not_eligible = self.env['stock.picking']

        for picking in self:
            if not picking.vat_api_eligible:
                skipped_not_eligible |= picking
            else:
                unmarked |= picking

        if unmarked:
            unmarked.write({'vat_api_eligible': False})

        message_parts = []
        if unmarked:
            message_parts.append(_('%d unmarked') % len(unmarked))
        if skipped_not_eligible:
            message_parts.append(_('%d skipped (not eligible)') % len(skipped_not_eligible))

        if not message_parts:
            message = _('No deliveries were updated.')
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

    def action_open_vat_reset_picking_sent(self):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can reset VAT sync flags.'))
        if not self:
            raise UserError(_('Select at least one delivery.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Reset VAT API Sent (testing)'),
            'res_model': 'vat.picking.sent.reset.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_picking_ids': [(6, 0, self.ids)],
            },
        }

    def action_open_vat_reset_sale_sync_ok(self):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can reset VAT sync flags.'))
        if not self:
            raise UserError(_('Select at least one delivery.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Reset VAT sale sync'),
            'res_model': 'vat.sale.sync.reset.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_picking_ids': [(6, 0, self.ids)],
            },
        }

    @api.model
    def action_vat_backfill_picking_vat_api_sent(self):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can backfill VAT sync flags.'))
        pickings = self.env['stock.picking'].sudo().search([
            ('vat_api_eligible', '=', True),
            ('state', '=', 'done'),
            '|',
            ('picking_type_id.code', '=', 'outgoing'),
            '&',
            ('picking_type_id.code', '=', 'incoming'),
            ('purchase_id', '!=', False),
        ])
        before = len(pickings.filtered('vat_api_sent'))
        pickings._vat_recompute_vat_api_sent()
        after = len(pickings.filtered('vat_api_sent'))
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('VAT picking sent backfill'),
                'message': _(
                    'Recomputed VAT API Sent on %s picking(s) '
                    '(%s marked sent, was %s).'
                ) % (len(pickings), after, before),
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }

    @api.model
    def action_vat_backfill_sale_sync_ok(self):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can backfill VAT sync flags.'))
        MoveLine = self.env['stock.move.line']
        codes = self.env['vat.api.sent.code'].sudo().search([
            ('target_model', '=', 'sale'),
        ]).mapped('code')
        marked = MoveLine._vat_set_sale_sync_ok_by_codes(codes)
        states = self.env['vat.sync.state'].sudo().search([
            ('target', '=', 'sale'),
            ('status', '=', 'sent_ok'),
            ('res_model', '=', 'stock.move.line'),
        ])
        from_state = MoveLine.browse(states.mapped('res_id')).exists()
        from_state = MoveLine._vat_set_sale_sync_ok_lines(from_state)
        pickings = (marked | from_state).mapped('picking_id')
        pickings._vat_recompute_vat_api_sent()
        total = len(marked | from_state)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('VAT sync backfill'),
                'message': _(
                    'Set sale_sync_ok on %s delivery move line(s) from sent sale codes.'
                ) % total,
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }

    def action_open_vat_reset_purchase_sync_ok(self):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can reset VAT sync flags.'))
        if not self:
            raise UserError(_('Select at least one receipt.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Reset VAT purchase sync'),
            'res_model': 'vat.purchase.sync.reset.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_picking_ids': [(6, 0, self.ids)],
            },
        }

    @api.model
    def action_vat_backfill_purchase_sync_ok(self):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can backfill VAT sync flags.'))
        MoveLine = self.env['stock.move.line']
        codes = self.env['vat.api.sent.code'].sudo().search([
            ('target_model', '=', 'purchase'),
        ]).mapped('code')
        marked = MoveLine._vat_set_purchase_sync_ok_by_codes(codes)
        states = self.env['vat.sync.state'].sudo().search([
            ('target', '=', 'purchase'),
            ('status', '=', 'sent_ok'),
            ('res_model', '=', 'stock.move.line'),
        ])
        from_state = MoveLine.browse(states.mapped('res_id')).exists()
        from_state = MoveLine._vat_set_purchase_sync_ok_lines(from_state)
        pickings = (marked | from_state).mapped('picking_id')
        pickings._vat_recompute_vat_api_sent()
        total = len(marked | from_state)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('VAT purchase sync backfill'),
                'message': _(
                    'Set purchase_sync_ok on %s receipt move line(s) from sent codes.'
                ) % total,
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
