# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class LotStickerPrintWizard(models.TransientModel):
    _name = 'lot.sticker.print.wizard'
    _description = 'Lot Sticker Print Wizard'

    output_type = fields.Selection(
        [('zpl', 'ZPL'), ('pdf', 'PDF')],
        required=True,
        default='zpl',
    )
    size_code = fields.Selection(
        [('1x2', '1 x 2 in'), ('1_5x1', '1.5 x 1 in'), ('4x3', '4 x 3 in')],
        required=True,
        default='1_5x1',
    )
    sticker_format_id = fields.Many2one(
        'dynamic.sticker.format',
        string='Sticker Format',
        required=True,
        domain="[('company_id', '=', company_id), ('output_type', '=', output_type), ('size_code', '=', size_code), ('active', '=', True)]",
    )
    company_id = fields.Many2one(
        'res.company',
        required=True,
        default=lambda self: self.env.company,
    )

    @api.onchange('output_type', 'size_code', 'company_id')
    def _onchange_defaults(self):
        for wiz in self:
            fmt = self.env['dynamic.sticker.format'].search([
                ('company_id', '=', wiz.company_id.id),
                ('output_type', '=', wiz.output_type),
                ('size_code', '=', wiz.size_code),
                ('active', '=', True),
                ('is_default', '=', True),
            ], limit=1)
            if not fmt:
                fmt = self.env['dynamic.sticker.format'].search([
                    ('company_id', '=', wiz.company_id.id),
                    ('output_type', '=', wiz.output_type),
                    ('size_code', '=', wiz.size_code),
                    ('active', '=', True),
                ], limit=1)
            wiz.sticker_format_id = fmt

    def action_print(self):
        self.ensure_one()
        if self.env.context.get('active_model') != 'stock.production.lot':
            raise UserError(_('This wizard must be launched from Lots/Serial Numbers.'))

        active_ids = self.env.context.get('active_ids') or []
        if not active_ids:
            raise UserError(_('Please select at least one lot/serial number.'))

        xmlid = self._get_report_xmlid()
        report = self.env.ref(xmlid, raise_if_not_found=False)
        if not report:
            raise UserError(_('Report action not found: %s') % xmlid)

        lots = self.env['stock.production.lot'].browse(active_ids)
        return report.with_context(sticker_format_id=self.sticker_format_id.id).report_action(lots)

    def _get_report_xmlid(self):
        self.ensure_one()
        if self.output_type == 'zpl':
            if self.size_code == '1x2':
                return 'lot_serial_traceability.action_report_lot_serial_zpl_2x1'
            if self.size_code == '1_5x1':
                return 'lot_serial_traceability.action_report_lot_serial_zpl_1_5x1'
            return 'lot_serial_traceability.action_report_lot_serial_zpl_4x3'

        # pdf
        if self.size_code == '1x2':
            return 'lot_serial_traceability.action_report_lot_serial_pdf_1x2'
        if self.size_code == '1_5x1':
            return 'lot_serial_traceability.action_report_lot_serial_pdf_1_5x1'
        return 'lot_serial_traceability.action_report_lot_serial_pdf_4x3'

