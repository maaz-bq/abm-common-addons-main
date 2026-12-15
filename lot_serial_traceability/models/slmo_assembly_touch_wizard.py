# -*- coding: utf-8 -*-
# Touch-friendly assembly flow: select conversion standard → enter serials → Done.
# Persistent models for session/assembly tracking (future design).

from collections import defaultdict

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class SlmoAssemblyTouchWizard(models.Model):
    _name = 'slmo.assembly.touch.wizard'
    _description = 'Assembly (Touch)'

    std_head_id = fields.Many2one(
        'single.line.mo2.std.head', 'Conversion Standard',
        ondelete='set null')
    state = fields.Selection([
        ('select_std', 'Select Standard'),
        ('enter_serials', 'Enter Serials'),
    ], default='select_std', required=True)
    serial_input = fields.Char('Serial / Lot', help='Type or scan serial then Add')
    line_ids = fields.One2many(
        'slmo.assembly.touch.wizard.line', 'wizard_id', 'Serials')

    def action_create_new(self):
        """Move to serial entry screen."""
        self.ensure_one()
        if not self.std_head_id:
            raise UserError(_('Please select a Conversion Standard first.'))
        self.state = 'enter_serials'

    def action_add_serial(self):
        """If serial_input matches a lot/serial, add to list; otherwise raise UserError."""
        self.ensure_one()
        name = (self.serial_input or '').strip()
        if not name:
            return False
        lot = self.env['stock.production.lot'].search([
            ('name', '=', name),
        ], limit=1)
        if not lot:
            self.serial_input = ''
            raise UserError(_('Serial/Lot "%s" does not exist.') % name)
        if self.line_ids.filtered(lambda l: l.lot_id == lot):
            raise UserError(_('Serial/Lot "%s" already added.') % name)
        self.env['slmo.assembly.touch.wizard.line'].create({
            'wizard_id': self.id,
            'lot_id': lot.id,
            'product_id': lot.product_id.id,
        })
        self.serial_input = ''
        return False

    def _get_body_lot_id(self):
        """Body lot from line matching body_part_rm_line_id, else first line."""
        self.ensure_one()
        if not self.line_ids:
            return False
        if self.std_head_id and getattr(self.std_head_id, 'body_part_rm_line_id', None) and self.std_head_id.body_part_rm_line_id:
            body_product = self.std_head_id.body_part_rm_line_id.product_id
            match = self.line_ids.filtered(lambda l: l.product_id == body_product)
            if match:
                return match[:1].lot_id.id
        return self.line_ids[:1].lot_id.id

    def _validate_track_in_assembly_serials(self):
        """Validate only for raw materials with track_in_assembly: product in std, count matches qty.
        Raises UserError if validation fails.
        """
        self.ensure_one()
        if not self.std_head_id:
            return
        expected = {}
        for rm in self.std_head_id.rm_line_ids:
            if getattr(rm, 'track_in_assembly', False):
                expected[rm.product_id.id] = int(rm.qty)
        std_product_ids = self.std_head_id.rm_line_ids.mapped('product_id').ids
        for line in self.line_ids:
            if line.product_id.id not in std_product_ids:
                raise UserError(_(
                    'Product "%s" is not in the conversion standard raw materials.'
                ) % line.product_id.display_name)
        if not expected:
            return
        entered = defaultdict(int)
        for line in self.line_ids:
            if line.lot_id and line.product_id:
                entered[line.product_id.id] += 1
        for product_id, qty in expected.items():
            if product_id not in entered:
                product = self.env['product.product'].browse(product_id)
                raise UserError(_(
                    'Product "%s" is required (tracked in assembly) but no serial was added.'
                ) % product.display_name)
            if entered[product_id] != qty:
                product = self.env['product.product'].browse(product_id)
                raise UserError(_(
                    'Product "%s": expected %s serial(s) from conversion standard, got %s.'
                ) % (product.display_name, qty, entered[product_id]))

    def _create_assembly_from_wizard(self, state='assembled'):
        """Create single.line.mo2.assembly from current wizard lines."""
        self.ensure_one()
        raw_vals = [
            (0, 0, {'product_id': line.product_id.id, 'lot_id': line.lot_id.id})
            for line in self.line_ids if line.lot_id and line.product_id
        ]
        return self.env['single.line.mo2.assembly'].create({
            'std_head_id': self.std_head_id.id,
            'body_lot_id': self._get_body_lot_id(),
            'raw_serial_line_ids': raw_vals,
            'state': state,
        })

    def action_done(self):
        """Validate track_in_assembly serials; if pass create assembly (assembled) and start next."""
        self.ensure_one()
        if not self.std_head_id:
            raise UserError(_('Conversion Standard is required.'))
        self._validate_track_in_assembly_serials()
        self._create_assembly_from_wizard(state='assembled')
        new_wizard = self.env['slmo.assembly.touch.wizard'].create({
            'std_head_id': self.std_head_id.id,
            'state': 'enter_serials',
        })
        return {
            'type': 'ir.actions.act_window',
            'name': _('Enter Serials'),
            'res_model': 'slmo.assembly.touch.wizard',
            'res_id': new_wizard.id,
            'view_mode': 'form',
            'view_id': self.env.ref('lot_serial_traceability.slmo_assembly_touch_wizard_form').id,
            'target': 'current',
            'context': dict(self.env.context, default_std_head_id=self.std_head_id.id),
        }

    def action_end_session(self):
        """If serials in list, create assembly in draft; then return to Create Assembly wizard."""
        self.ensure_one()
        if self.line_ids:
            if not self.std_head_id:
                raise UserError(_('Conversion Standard is required.'))
            self._create_assembly_from_wizard(state='draft')
        return {
            'type': 'ir.actions.act_window',
            'name': _('Create Assembly'),
            'res_model': 'slmo.assembly.create.wizard',
            'view_mode': 'form',
            'view_id': self.env.ref('lot_serial_traceability.slmo_assembly_create_wizard_form').id,
            'target': 'current',
            'context': dict(self.env.context, default_std_head_id=self.std_head_id.id) if self.std_head_id else self.env.context,
        }


class SlmoAssemblyTouchWizardLine(models.Model):
    _name = 'slmo.assembly.touch.wizard.line'
    _description = 'Assembly Touch Wizard Line'

    wizard_id = fields.Many2one('slmo.assembly.touch.wizard', required=True, ondelete='cascade')
    lot_id = fields.Many2one('stock.production.lot', 'Serial/Lot', required=True)
    product_id = fields.Many2one('product.product', 'Product', required=True)

    def action_remove(self):
        """Remove this line and keep the serial form open."""
        self.ensure_one()
        wizard = self.wizard_id
        self.unlink()
        return False
