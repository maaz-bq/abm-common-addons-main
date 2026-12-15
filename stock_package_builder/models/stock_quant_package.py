# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class QuantPackage(models.Model):
    _name = 'stock.quant.package'
    _inherit = ['stock.quant.package', 'mail.thread', 'barcodes.barcode_events_mixin']

    build_location_id = fields.Many2one(
        'stock.location',
        string='Packing Location',
        domain="[('usage', '=', 'internal')]",
        help='Internal location whose loose serials can be scanned into this package.',
    )
    product_id = fields.Many2one(
        'product.product',
        string='Product',
        index=True,
        help='Only serials of this product may be scanned into the package.',
    )
    content_count = fields.Integer(
        string='Serial Count',
        compute='_compute_content_count',
    )
    manual_scan_barcode = fields.Char(
        string='Serial Barcode',
        help='Type a serial/lot barcode and press Enter or click Add Serial.',
    )

    @api.depends('quant_ids', 'quant_ids.quantity', 'quant_ids.reserved_quantity')
    def _compute_content_count(self):
        for package in self:
            package.content_count = len(package.quant_ids.filtered(
                lambda q: q.quantity > 0 or q.reserved_quantity > 0
            ))

    def _format_log_datetime(self):
        return fields.Datetime.to_string(fields.Datetime.now())

    def _log_product_added(self, product, lot=None):
        self.ensure_one()
        serial_part = _(' (serial/lot: %s)') % lot.name if lot else ''
        body = _(
            'Product <b>%(product)s</b> added to package%(serial)s.<br/>'
            'User: %(user)s<br/>'
            'Date: %(date)s'
        ) % {
            'product': product.display_name,
            'serial': serial_part,
            'user': self.env.user.display_name,
            'date': self._format_log_datetime(),
        }
        self.message_post(body=body, subtype_xmlid='mail.mt_note')

    def _log_product_removed(self, product, lot=None):
        self.ensure_one()
        serial_part = _(' (serial/lot: %s)') % lot.name if lot else ''
        body = _(
            'Product <b>%(product)s</b> removed from package%(serial)s.<br/>'
            'User: %(user)s<br/>'
            'Date: %(date)s'
        ) % {
            'product': product.display_name,
            'serial': serial_part,
            'user': self.env.user.display_name,
            'date': self._format_log_datetime(),
        }
        self.message_post(body=body, subtype_xmlid='mail.mt_note')

    def _log_build_location_changed(self, old_location, new_location):
        self.ensure_one()
        old_name = old_location.display_name if old_location else _('(not set)')
        new_name = new_location.display_name if new_location else _('(not set)')
        body = _(
            'Packing location changed from <b>%(old)s</b> to <b>%(new)s</b>.<br/>'
            'User: %(user)s<br/>'
            'Date: %(date)s'
        ) % {
            'old': old_name,
            'new': new_name,
            'user': self.env.user.display_name,
            'date': self._format_log_datetime(),
        }
        self.message_post(body=body, subtype_xmlid='mail.mt_note')

    @api.model
    def create(self, vals):
        if not vals.get('build_location_id'):
            user = self.env.user
            if getattr(user, 'work_location_id', False) and user.work_location_id.usage == 'internal':
                vals['build_location_id'] = user.work_location_id.id
        packages = super(QuantPackage, self).create(vals)
        for package in packages:
            if package.build_location_id:
                package._log_build_location_changed(
                    self.env['stock.location'],
                    package.build_location_id,
                )
        return packages

    @api.constrains('build_location_id', 'product_id')
    def _check_builder_product_required(self):
        for package in self:
            if package.build_location_id and not package.product_id:
                raise ValidationError(_(
                    'Product is required when a packing location is set.'
                ))

    @api.constrains('product_id', 'quant_ids', 'quant_ids.product_id',
                    'quant_ids.quantity', 'quant_ids.reserved_quantity')
    def _check_quant_products_match_package(self):
        for package in self.filtered('product_id'):
            active_quants = package.quant_ids.filtered(
                lambda q: q.quantity > 0 or q.reserved_quantity > 0
            )
            mismatched = active_quants.filtered(
                lambda q, prod=package.product_id: q.product_id != prod
            )
            if mismatched:
                raise ValidationError(_(
                    'Package %(package)s is for product %(expected)s, but it '
                    'contains %(actual)s.'
                ) % {
                    'package': package.display_name,
                    'expected': package.product_id.display_name,
                    'actual': mismatched[0].product_id.display_name,
                })

    def _package_has_content(self):
        self.ensure_one()
        return bool(self.quant_ids.filtered(
            lambda q: q.quantity > 0 or q.reserved_quantity > 0
        ))

    def write(self, vals):
        if 'product_id' in vals:
            new_product = self.env['product.product'].browse(vals['product_id'])
            for package in self:
                if (
                    package._package_has_content()
                    and package.product_id != new_product
                ):
                    raise UserError(_(
                        'Product cannot be changed while the package contains '
                        'serials. Remove all content first.'
                    ))
        if 'build_location_id' in vals:
            new_location = self.env['stock.location'].browse(vals['build_location_id'])
            for package in self:
                if package.build_location_id != new_location:
                    package._log_build_location_changed(
                        package.build_location_id,
                        new_location,
                    )
        return super(QuantPackage, self).write(vals)

    def unpack(self):
        for package in self:
            for quant in package.quant_ids.filtered(
                lambda q: q.quantity > 0 or q.reserved_quantity > 0
            ):
                package._log_product_removed(quant.product_id, quant.lot_id)
        return super(QuantPackage, self).unpack()

    def _ensure_builder_ready(self):
        self.ensure_one()
        if not self.id:
            raise UserError(_(
                'Save the package (reference and packing location) before scanning serials.'
            ))
        if not self.build_location_id:
            raise UserError(_('Set a packing location before scanning serials.'))
        if not self.product_id:
            raise UserError(_('Set the package product before scanning serials.'))

    def _check_serial_product_matches_package(self, lot):
        self.ensure_one()
        if lot.product_id != self.product_id:
            raise UserError(_(
                'Serial %(serial)s belongs to %(serial_product)s. This package '
                'is for %(package_product)s only.'
            ) % {
                'serial': lot.name,
                'serial_product': lot.product_id.display_name,
                'package_product': self.product_id.display_name,
            })

    def _find_lot_by_barcode(self, barcode):
        lot = self.env['stock.production.lot'].search([
            ('name', '=', barcode),
            ('company_id', 'in', [self.env.company.id, False]),
        ], limit=1)
        if not lot:
            raise UserError(_('No serial/lot found for barcode %s.') % barcode)
        return lot

    def _find_loose_quant_for_lot(self, lot):
        self.ensure_one()
        location = self.build_location_id
        quants = self.env['stock.quant'].search([
            ('lot_id', '=', lot.id),
            ('location_id', 'child_of', location.id),
            ('quantity', '>', 0),
        ])
        if not quants:
            raise UserError(_(
                'Serial %s is not available at %s.'
            ) % (lot.name, location.display_name))

        unreserved = quants.filtered(lambda q: q.quantity > q.reserved_quantity)
        if not unreserved:
            raise UserError(_(
                'Serial %s is fully reserved by another operation.'
            ) % lot.name)

        loose = unreserved.filtered(lambda q: not q.package_id)
        if loose:
            return loose[0]

        other_pack = unreserved[0].package_id
        if other_pack and other_pack != self:
            raise UserError(_(
                'Serial %s is already in package %s.'
            ) % (lot.name, other_pack.name))
        return unreserved[0]

    def _add_serial_by_barcode(self, barcode):
        self.ensure_one()
        self._ensure_builder_ready()
        lot = self._find_lot_by_barcode(barcode)
        self._check_serial_product_matches_package(lot)
        quant = self._find_loose_quant_for_lot(lot)
        if quant.package_id == self:
            raise UserError(_('Serial %s is already in this package.') % lot.name)

        quant.sudo().write({'package_id': self.id})
        self._log_product_added(quant.product_id, lot)
        return lot.name

    def _remove_serial_quant(self, quant):
        self.ensure_one()
        if quant.package_id != self:
            raise UserError(_('This serial is not in the current package.'))
        if quant.reserved_quantity:
            raise UserError(_(
                'Serial %s is reserved and cannot be removed from the package.'
            ) % (quant.lot_id.name or quant.product_id.display_name))
        product = quant.product_id
        lot = quant.lot_id
        quant.sudo().write({'package_id': False})
        self._log_product_removed(product, lot)

    def _normalize_barcode(self, barcode):
        return (barcode or '').strip()

    def _builder_notification(self, title, message, notif_type='warning'):
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': title,
                'message': message,
                'type': notif_type,
                'sticky': False,
            },
        }

    def _builder_user_error_notification(self, error):
        message = error.args[0] if error.args else str(error)
        return self._builder_notification(_('Cannot add serial'), message, 'warning')

    def action_add_serial_barcode(self, barcode):
        """RPC entry point for barcode scans (persists immediately, returns UI feedback)."""
        self.ensure_one()
        barcode = self._normalize_barcode(barcode)
        if not barcode:
            return self._builder_notification(
                _('Scan required'),
                _('Enter or scan a serial barcode first.'),
                'warning',
            )
        try:
            serial_name = self._add_serial_by_barcode(barcode)
        except UserError as err:
            return self._builder_user_error_notification(err)
        self.manual_scan_barcode = False
        return {
            'warning': {
                'title': _('Serial added'),
                'message': _('%s was added to package %s.') % (serial_name, self.name),
            }
        }

    def action_scan_manual_barcode(self):
        """Add serial typed in manual_scan_barcode (works from readonly form)."""
        self.ensure_one()
        barcode = self._normalize_barcode(self.manual_scan_barcode)
        if not barcode:
            return self._builder_notification(
                _('Scan required'),
                _(
                    'Enter or scan a serial barcode in the field below, '
                    'then click Add Serial or press Enter.'
                ),
                'warning',
            )
        try:
            serial_name = self._add_serial_by_barcode(barcode)
        except UserError as err:
            return self._builder_user_error_notification(err)
        self.manual_scan_barcode = False
        return False

    def on_barcode_scanned(self, barcode):
        """Fallback when barcode_handler triggers an onchange instead of RPC."""
        self.ensure_one()
        serial_name = self._add_serial_by_barcode(barcode)
        return {
            'warning': {
                'title': _('Serial added'),
                'message': _(
                    '%s was added. Refresh the form if the content list is not updated yet.'
                ) % serial_name,
            }
        }

    def action_open_builder(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Build Package'),
            'res_model': 'stock.quant.package',
            'res_id': self.id,
            'view_mode': 'form',
            'view_id': self.env.ref('stock_package_builder.view_quant_package_builder_form').id,
            'target': 'current',
        }
