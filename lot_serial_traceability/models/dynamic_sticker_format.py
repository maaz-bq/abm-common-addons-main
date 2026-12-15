# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class DynamicStickerFormat(models.Model):
    _name = 'dynamic.sticker.format'
    _description = 'Dynamic Sticker Format'
    _order = 'company_id, output_type, size_code, name'

    name = fields.Char(required=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        'res.company',
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )

    output_type = fields.Selection(
        [('zpl', 'ZPL'), ('pdf', 'PDF')],
        required=True,
        default='zpl',
        index=True,
    )
    size_code = fields.Selection(
        [('1x2', '1 x 2 in'), ('1_5x1', '1.5 x 1 in'), ('4x3', '4 x 3 in')],
        required=True,
        default='1_5x1',
        index=True,
    )
    is_default = fields.Boolean(
        string='Default',
        help='If enabled, this format is used by default for its company/output/size when printing from the Print menu.',
    )

    # ZPL: label size and core positioning parameters (dots)
    zpl_pw = fields.Integer(string='ZPL ^PW (dots)')
    zpl_ll = fields.Integer(string='ZPL ^LL (dots)')
    zpl_label_shift = fields.Integer(string='ZPL ^LS (dots)', default=0)

    product_x = fields.Integer(string='Product X (dots)', default=4)
    product_y = fields.Integer(string='Product Y (dots)', default=25)
    product_block_width = fields.Integer(string='Product block width (dots)', default=297)
    product_max_lines = fields.Integer(string='Product max lines', default=2)
    product_line_spacing = fields.Integer(string='Product line spacing (dots)', default=4)
    product_alignment = fields.Selection(
        [('0', 'Left'), ('1', 'Center'), ('2', 'Right'), ('J', 'Justified')],
        default='1',
        string='Product alignment',
    )
    product_font_h = fields.Integer(string='Product font height (dots)', default=16)
    product_font_w = fields.Integer(string='Product font width (dots)', default=16)
    product_max_chars = fields.Integer(string='Product max characters', default=34)

    serial_x = fields.Integer(string='Serial X (dots)', default=4)
    serial_y = fields.Integer(string='Serial Y (dots)', default=52)
    serial_block_width = fields.Integer(string='Serial block width (dots)', default=301)
    serial_alignment = fields.Selection(
        [('0', 'Left'), ('1', 'Center'), ('2', 'Right'), ('J', 'Justified')],
        default='1',
        string='Serial alignment',
    )
    serial_font_h = fields.Integer(string='Serial font height (dots)', default=14)
    serial_font_w = fields.Integer(string='Serial font width (dots)', default=14)
    serial_prefix = fields.Char(default='SN:')
    serial_max_chars = fields.Integer(string='Serial max characters', default=26)

    barcode_x = fields.Integer(string='Barcode X (dots)', default=4)
    barcode_y = fields.Integer(string='Barcode Y (dots)', default=78)
    barcode_module_width = fields.Integer(string='^BY module width', default=1)
    barcode_height = fields.Integer(string='Barcode height (dots)', default=34)
    barcode_print_hri = fields.Boolean(string='Print barcode text (HRI)', default=False)

    # PDF: optionally link a paperformat for per-format page sizing
    pdf_width_mm = fields.Float(string='PDF width (mm)')
    pdf_height_mm = fields.Float(string='PDF height (mm)')
    pdf_dpi = fields.Integer(string='PDF DPI', default=96)
    pdf_margin_top = fields.Float(string='PDF margin top (mm)', default=1)
    pdf_margin_bottom = fields.Float(string='PDF margin bottom (mm)', default=1)
    pdf_margin_left = fields.Float(string='PDF margin left (mm)', default=1)
    pdf_margin_right = fields.Float(string='PDF margin right (mm)', default=1)
    paperformat_id = fields.Many2one(
        'report.paperformat',
        string='Paperformat',
        ondelete='set null',
        help='Optional: generated paper format for PDF printing of this format.',
    )

    @api.constrains('is_default', 'company_id', 'output_type', 'size_code', 'active')
    def _check_single_default(self):
        for rec in self.filtered(lambda r: r.is_default and r.active):
            domain = [
                ('id', '!=', rec.id),
                ('active', '=', True),
                ('is_default', '=', True),
                ('company_id', '=', rec.company_id.id),
                ('output_type', '=', rec.output_type),
                ('size_code', '=', rec.size_code),
            ]
            if self.search_count(domain):
                raise ValidationError(_(
                    'Only one default sticker format is allowed per company, output type and size.'
                ))

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._sync_pdf_paperformat()
        return records

    def write(self, vals):
        res = super().write(vals)
        self._sync_pdf_paperformat()
        return res

    def _sync_pdf_paperformat(self):
        """Create/update a per-format paperformat for PDF outputs when dimensions exist."""
        for rec in self:
            if rec.output_type != 'pdf':
                continue
            if not rec.pdf_width_mm or not rec.pdf_height_mm:
                continue

            pf_vals = {
                'name': '%s (%s)' % (rec.name, rec.company_id.display_name),
                'format': 'custom',
                'page_width': int(round(rec.pdf_width_mm)),
                'page_height': int(round(rec.pdf_height_mm)),
                'orientation': 'Portrait',
                'margin_top': rec.pdf_margin_top,
                'margin_bottom': rec.pdf_margin_bottom,
                'margin_left': rec.pdf_margin_left,
                'margin_right': rec.pdf_margin_right,
                'header_line': False,
                'header_spacing': 0,
                'dpi': rec.pdf_dpi or 96,
            }
            if rec.paperformat_id:
                rec.paperformat_id.write(pf_vals)
            else:
                rec.paperformat_id = self.env['report.paperformat'].create(pf_vals).id

