# -*- coding: utf-8 -*-

from odoo import api, models


class _StickerFormatReportMixin(models.AbstractModel):
    _name = 'report.lot_serial_traceability._sticker_format_report_mixin'
    _description = 'Sticker format report mixin'

    @api.model
    def _get_sticker_format(self, size_code, output_type):
        sticker_format_id = self.env.context.get('sticker_format_id')
        if sticker_format_id:
            fmt = self.env['dynamic.sticker.format'].browse(sticker_format_id).exists()
            if fmt:
                return fmt

        fmt = self.env['dynamic.sticker.format'].search([
            ('company_id', '=', self.env.company.id),
            ('output_type', '=', output_type),
            ('size_code', '=', size_code),
            ('active', '=', True),
            ('is_default', '=', True),
        ], limit=1)
        if fmt:
            return fmt

        return self.env['dynamic.sticker.format'].search([
            ('company_id', '=', self.env.company.id),
            ('output_type', '=', output_type),
            ('size_code', '=', size_code),
            ('active', '=', True),
        ], limit=1)


class ReportLotZpl2x1(models.AbstractModel):
    _name = 'report.lot_serial_traceability.label_lot_zpl_2x1_view'
    _inherit = 'report.lot_serial_traceability._sticker_format_report_mixin'

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env['stock.production.lot'].browse(docids)
        return {
            'doc_ids': docids,
            'doc_model': 'stock.production.lot',
            'docs': docs,
            'sticker_format': self._get_sticker_format('1x2', 'zpl'),
        }


class ReportLotZpl1_5x1(models.AbstractModel):
    _name = 'report.lot_serial_traceability.label_lot_zpl_1_5x1_view'
    _inherit = 'report.lot_serial_traceability._sticker_format_report_mixin'

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env['stock.production.lot'].browse(docids)
        return {
            'doc_ids': docids,
            'doc_model': 'stock.production.lot',
            'docs': docs,
            'sticker_format': self._get_sticker_format('1_5x1', 'zpl'),
        }


class ReportLotZpl4x3(models.AbstractModel):
    _name = 'report.lot_serial_traceability.label_lot_zpl_4x3_view'
    _inherit = 'report.lot_serial_traceability._sticker_format_report_mixin'

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env['stock.production.lot'].browse(docids)
        return {
            'doc_ids': docids,
            'doc_model': 'stock.production.lot',
            'docs': docs,
            'sticker_format': self._get_sticker_format('4x3', 'zpl'),
        }


class ReportLotPdf1x2(models.AbstractModel):
    _name = 'report.lot_serial_traceability.report_lot_label_pdf_1x2'
    _inherit = 'report.lot_serial_traceability._sticker_format_report_mixin'

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env['stock.production.lot'].browse(docids)
        return {
            'doc_ids': docids,
            'doc_model': 'stock.production.lot',
            'docs': docs,
            'sticker_format': self._get_sticker_format('1x2', 'pdf'),
        }


class ReportLotPdf1_5x1(models.AbstractModel):
    _name = 'report.lot_serial_traceability.report_lot_label_pdf_1_5x1'
    _inherit = 'report.lot_serial_traceability._sticker_format_report_mixin'

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env['stock.production.lot'].browse(docids)
        return {
            'doc_ids': docids,
            'doc_model': 'stock.production.lot',
            'docs': docs,
            'sticker_format': self._get_sticker_format('1_5x1', 'pdf'),
        }


class ReportLotPdf4x3(models.AbstractModel):
    _name = 'report.lot_serial_traceability.report_lot_label_pdf_4x3'
    _inherit = 'report.lot_serial_traceability._sticker_format_report_mixin'

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env['stock.production.lot'].browse(docids)
        return {
            'doc_ids': docids,
            'doc_model': 'stock.production.lot',
            'docs': docs,
            'sticker_format': self._get_sticker_format('4x3', 'pdf'),
        }

