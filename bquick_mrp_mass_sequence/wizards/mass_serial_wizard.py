# -*- coding: utf-8 -*-
from re import findall as regex_findall, split as regex_split
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError




class MassSerialWizard(models.TransientModel):
    _name = 'bquick.mass.serial.wizard'
    _description = 'Mass Serial Number Assignment Wizard'

    production_id = fields.Many2one('mrp.production', 'Production Order', required=True)
    product_id = fields.Many2one('product.product', 'Product', required=True)
    move_id = fields.Many2one('stock.move', 'Finished Move', required=True)
    qty_to_produce = fields.Integer('Total Quantity', required=True)
    existing_count = fields.Integer('Existing Serial Numbers', required=True)
    remaining_count = fields.Integer('Remaining to Assign', required=True)
    
    # Serial number generation options
    serial_generation_method = fields.Selection([
        ('manual', 'Manual Entry'),
        ('sequence', 'From Sequence Generator'),
    ], string='Generation Method', default='sequence', required=True)
    
    # Manual entry
    first_serial_number = fields.Char('First Serial Number')
    
    # Generated serial numbers
    serial_line_ids = fields.One2many(
        'bquick.mass.serial.wizard.line',
        'wizard_id',
        'Serial Numbers',
        required=True
    )

    @api.onchange('serial_generation_method', 'product_id')
    def _onchange_serial_generation_method(self):
        """Reset first serial number when method changes"""
        if self.serial_generation_method == 'sequence':
            # Check if product has a lot_sequence_id
            if not self.product_id.lot_sequence_id:
                raise UserError(_('The product "%s" does not have a lot sequence configured. Please configure it in the product form or use manual entry.') % self.product_id.name)
            self.first_serial_number = False
        else:
            self.first_serial_number = False

    def action_generate_serial_numbers(self):
        """Generate serial numbers based on first serial or sequence"""
        self.ensure_one()
        
        # Calculate actual remaining quantity to produce
        # Check finished move to see how many are already produced
        finished_move = self.move_id
        if finished_move:
            # Count move lines with qty_done > 0 (already produced)
            produced_lines = finished_move.move_line_ids.filtered(
                lambda ml: ml.qty_done > 0 and ml.lot_id
            )
            already_produced = len(produced_lines)
            # Also check quantity_done on the move itself
            move_qty_done = sum(finished_move.move_line_ids.mapped('qty_done'))
            already_produced = max(already_produced, int(move_qty_done))
        else:
            already_produced = 0
        
        # Calculate remaining quantity
        actual_remaining = self.qty_to_produce - already_produced
        
        if actual_remaining <= 0:
            raise UserError(_('All products have already been produced. No serial numbers to generate.'))
        
        if not self.serial_line_ids:
            # First time generation - generate for remaining quantity only
            if self.serial_generation_method == 'manual':
                if not self.first_serial_number:
                    raise UserError(_('Please enter the first serial number.'))
                first_serial = self.first_serial_number
                
                # Validate first serial contains at least one digit
                caught_initial_number = regex_findall(r"\d+", first_serial)
                if not caught_initial_number:
                    raise UserError(_('The serial number must contain at least one digit.'))
                
                # Generate serial numbers for remaining quantity only
                serial_numbers = self._generate_serial_sequence(first_serial, actual_remaining)
            else:
                # From product's lot_sequence_id - preview only (no consumption)
                if not self.product_id.lot_sequence_id:
                    raise UserError(_('The product "%s" does not have a lot sequence configured. Please configure it in the product form or use manual entry.') % self.product_id.name)
                
                serial_numbers = self._generate_sequence_preview(
                    self.product_id.lot_sequence_id, actual_remaining, offset=0
                )
            
            # Check for duplicates in system
            duplicates = self._check_duplicates(serial_numbers)
            if duplicates:
                raise UserError(_('The following serial numbers already exist in the system:\n%s') % 
                            '\n'.join(duplicates))
            
            # Create wizard lines
            lines = []
            for serial in serial_numbers:
                lines.append((0, 0, {
                    'serial_number': serial,
                }))
            self.write({'serial_line_ids': lines})
        else:
            # Generate remaining serial numbers
            existing_serials = self.serial_line_ids.mapped('serial_number')
            existing_serials = [s for s in existing_serials if s]  # Filter empty
            if not existing_serials:
                raise UserError(_('No existing serial numbers found. Please generate first.'))
            
            # Calculate how many more we need based on actual remaining
            # Subtract already generated serials from actual remaining
            remaining_to_generate = actual_remaining - len(existing_serials)
            
            if remaining_to_generate > 0:
                if self.serial_generation_method == 'sequence':
                    if not self.product_id.lot_sequence_id:
                        raise UserError(_('The product "%s" does not have a lot sequence configured.') % self.product_id.name)
                    next_serials = self._generate_sequence_preview(
                        self.product_id.lot_sequence_id,
                        remaining_to_generate,
                        offset=len(existing_serials),
                    )
                else:
                    # Generate based on last serial number pattern
                    last_serial = existing_serials[-1]
                    next_serials = self._generate_next_serials(last_serial, remaining_to_generate)
                
                # Check for duplicates
                duplicates = self._check_duplicates(next_serials)
                if duplicates:
                    raise UserError(_('The following serial numbers already exist in the system:\n%s') % 
                                '\n'.join(duplicates))
                
                # Add new lines
                lines = []
                for serial in next_serials:
                    lines.append((0, 0, {
                        'serial_number': serial,
                    }))
                self.write({'serial_line_ids': [(0, 0, line[2]) for line in lines]})
            elif remaining_to_generate == 0:
                # All serials already generated
                pass
            else:
                # More serials generated than needed
                raise UserError(_('More serial numbers have been generated than required. Please remove excess serial numbers.'))
        
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def _generate_serial_sequence(self, first_serial, count):
        """Generate a sequence of serial numbers from the first one"""
        caught_initial_number = regex_findall(r"\d+", first_serial)
        if not caught_initial_number:
            raise UserError(_('The serial number must contain at least one digit.'))
        
        initial_number = caught_initial_number[-1]
        padding = len(initial_number)
        splitted = regex_split(initial_number, first_serial)
        prefix = initial_number.join(splitted[:-1])
        suffix = splitted[-1]
        initial_number = int(initial_number)
        
        serial_numbers = []
        for i in range(count):
            serial_numbers.append('%s%s%s' % (
                prefix,
                str(initial_number + i).zfill(padding),
                suffix
            ))
        return serial_numbers

    def _generate_next_serials(self, last_serial, count):
        """Generate next serial numbers after the last one"""
        caught_initial_number = regex_findall(r"\d+", last_serial)
        if not caught_initial_number:
            raise UserError(_('The last serial number must contain at least one digit.'))
        
        initial_number = caught_initial_number[-1]
        padding = len(initial_number)
        splitted = regex_split(initial_number, last_serial)
        prefix = initial_number.join(splitted[:-1])
        suffix = splitted[-1]
        initial_number = int(initial_number) + 1  # Start from next number
        
        serial_numbers = []
        for i in range(count):
            serial_numbers.append('%s%s%s' % (
                prefix,
                str(initial_number + i).zfill(padding),
                suffix
            ))
        return serial_numbers

    def _check_duplicates(self, serial_numbers):
        """Check if serial numbers already exist in the system"""
        existing_lots = self.env['stock.production.lot'].search([
            ('name', 'in', serial_numbers),
            ('product_id', '=', self.product_id.id),
        ])
        if existing_lots:
            return existing_lots.mapped('name')
        return []

    def _generate_sequence_preview(self, sequence, count, offset=0):
        """Generate preview serial numbers without consuming the sequence.

        Reads number_next_actual and formats numbers using the sequence's
        prefix, padding, and suffix. Does not call next_by_id().

        :param sequence: ir.sequence record (product lot_sequence_id)
        :param count: number of preview numbers to generate
        :param offset: number of previews already generated (for "generate remaining")
        :return: list of formatted serial number strings
        """
        if not sequence or count <= 0:
            return []
        seq = sequence._get_current_sequence()
        start = seq.number_next_actual
        incr = getattr(seq, 'number_increment', None) or getattr(
            sequence, 'number_increment', 1
        ) or 1
        # get_next_char is on the main sequence (handles date_range via sequence_id)
        main = sequence if sequence._name == 'ir.sequence' else sequence.sequence_id
        result = []
        for i in range(count):
            n = start + (offset + i) * incr
            formatted = main.get_next_char(n)
            if not formatted:
                raise UserError(_(
                    'Could not generate serial number from sequence. '
                    'Please check the sequence configuration.'
                ))
            result.append(formatted)
        return result

    def action_confirm(self):
        """Assign serial numbers to finished products"""
        self.ensure_one()

        
        
        if not self.serial_line_ids:
            raise UserError(_('No serial numbers to assign.'))
        
        # Get all serial numbers (previews when method is sequence)
        serial_numbers = self.serial_line_ids.mapped('serial_number')
        serial_numbers = [s for s in serial_numbers if s]  # Filter empty

        # Consume sequences on confirm (only for sequence-based generation)
        if self.serial_generation_method == 'sequence' and self.product_id.lot_sequence_id:
            seq = self.product_id.lot_sequence_id
            consumed = []
            for _ in serial_numbers:
                n = seq.next_by_id()
                if not n:
                    raise UserError(_(
                        'Could not generate serial number from sequence. '
                        'Please check the sequence configuration.'
                    ))
                consumed.append(n)
            if consumed != serial_numbers:
                raise UserError(_(
                    'Sequence has changed since preview. Expected serials like "%s" but got "%s". '
                    'Please close the wizard, click "Assign Serial Numbers" again, and confirm.'
                ) % (serial_numbers[0] if serial_numbers else '', consumed[0] if consumed else ''))
        
        # Calculate actual remaining quantity to produce
        finished_move = self.move_id
        if finished_move:
            produced_lines = finished_move.move_line_ids.filtered(
                lambda ml: ml.qty_done > 0 and ml.lot_id
            )
            already_produced = len(produced_lines)
            move_qty_done = sum(finished_move.move_line_ids.mapped('qty_done'))
            already_produced = max(already_produced, int(move_qty_done))
        else:
            already_produced = 0
        
        actual_remaining = self.qty_to_produce - already_produced
        
        if len(serial_numbers) > actual_remaining:
            raise UserError(_('Number of serial numbers (%d) is greater than the remaining quantity to produce (%d).') % 
                        (len(serial_numbers), actual_remaining))
        
        # Final duplicate check
        duplicates = self._check_duplicates(serial_numbers)
        if duplicates:
            raise UserError(_('The following serial numbers already exist in the system:\n%s') % 
                        '\n'.join(duplicates))
        
        # Check for duplicates within the list
        if len(serial_numbers) != len(set(serial_numbers)):
            seen = set()
            duplicates_in_list = []
            for serial in serial_numbers:
                if serial in seen:
                    duplicates_in_list.append(serial)
                seen.add(serial)
            raise UserError(_('Duplicate serial numbers found in the list:\n%s') % 
                        '\n'.join(duplicates_in_list))
        
        production = self.production_id

        # `check_stock_availability()` is not a base Odoo 13 method; it's custom in some DBs.
        # Call it only when present so this module works on base manufacturing too.
        if hasattr(production, 'check_stock_availability'):
            production.check_stock_availability()
        # Create all lots first
        lots = {}
        for serial in serial_numbers:
            lot = self.env['stock.production.lot'].search([
                ('name', '=', serial),
                ('product_id', '=', self.product_id.id),
                ('company_id', '=', production.company_id.id),
            ], limit=1)
            
            if not lot:
                lot = self.env['stock.production.lot'].create({
                    'name': serial,
                    'product_id': self.product_id.id,
                    'company_id': production.company_id.id,
                })
            lots[serial] = lot
        
        # Get tracked by-product moves (for serial number generation)
        byproduct_moves = production.move_finished_ids.filtered(
            lambda m: m.product_id != self.product_id and 
            m.product_id.tracking in ('serial', 'lot') and
            m.state not in ('done', 'cancel')
        )

        # Track accumulated by-product quantities across iterations
        byproduct_accumulated = {move.id: 0.0 for move in byproduct_moves}
        
        # Track consumed lots for serial-tracked raw materials across all iterations
        consumed_raw_lots = {}  # {product_id: set of lot_ids}
        
        # Track accumulated raw material quantities for serial-tracked components
        # (to handle fractional consumption like 0.5 per serial)
        raw_material_accumulated = {}  # {move_id: accumulated_qty}
        
        # Process each serial number through produce wizard
        # This follows the 1 Odoo workflow exactly
        for serial in serial_numbers:
            lot = lots[serial]
            
            # Create produce wizard instance
            produce_wizard = self.env['mrp.product.produce'].create({
                'serial': True,
                'production_id': production.id,
                'product_id': self.product_id.id,
                'product_uom_id': self.product_id.uom_id.id,
                'qty_producing': 1.0,
                'finished_lot_id': lot.id,
                'consumption': production.bom_id.consumption if production.bom_id else 'flexible',
            })


            
            # Get all moves that need workorder lines:
            # 1. Raw materials (components)
            move_raw_ids = produce_wizard.move_raw_ids.filtered(lambda m: m.state not in ('done', 'cancel'))
            # 2. By-products (finished products that are not the main product)
            move_finished_ids = produce_wizard.move_finished_ids.filtered(
                lambda m: m.product_id != self.product_id and m.state not in ('done', 'cancel')
            )
            
            # Process raw materials (components)
            for raw_move in move_raw_ids:
                # Get the quantity to consume for this raw material
                qty_to_consume = produce_wizard._prepare_component_quantity(raw_move, produce_wizard.qty_producing)
                qty_to_consume = produce_wizard.product_uom_id._compute_quantity(
                    qty_to_consume,
                    produce_wizard.production_id.product_uom_id,
                    round=False
                )
                
                # For serial-tracked raw materials, accumulate quantity and only create line when >= 1.0
                if raw_move.product_id.tracking == 'serial':
                    # Initialize accumulated quantity for this move if not exists
                    if raw_move.id not in raw_material_accumulated:
                        raw_material_accumulated[raw_move.id] = 0.0
                    
                    # Accumulate the quantity
                    raw_material_accumulated[raw_move.id] += qty_to_consume
                    
                    # Only create workorder line when accumulated >= 1.0
                    if raw_material_accumulated[raw_move.id] >= 1.0:
                        # Generate line values for 1.0 (serial-tracked must be 1.0)
                        line_values_list = produce_wizard._generate_lines_values(raw_move, 1.0)
                        # Reset accumulated quantity after creating the line
                        raw_material_accumulated[raw_move.id] -= 1.0
                    else:
                        # Not enough accumulated yet, skip creating line for this iteration
                        line_values_list = []
                else:
                    # Non-serial tracked: create lines normally
                    line_values_list = produce_wizard._generate_lines_values(raw_move, qty_to_consume)
                
                # Create the workorder lines for raw materials
                for line_vals in line_values_list:
                    # Set the inverse field (raw_product_produce_id)
                    line_vals['raw_product_produce_id'] = produce_wizard.id
                    
                    # For serial-tracked raw materials without lot_id, find available lots with stock
                    if raw_move.product_id.tracking == 'serial' and not line_vals.get('lot_id'):
                        raw_product = raw_move.product_id
                        source_location = raw_move.location_id
                        
                        # Initialize consumed lots set for this product if not exists
                        if raw_product.id not in consumed_raw_lots:
                            consumed_raw_lots[raw_product.id] = set()
                        
                        # Find available lots (lots with stock in the source location that haven't been consumed)
                        # Get quants with available stock
                        available_quants = self.env['stock.quant'].search([
                            ('product_id', '=', raw_product.id),
                            ('location_id', '=', source_location.id),
                            ('quantity', '>', 0),
                            ('lot_id', '!=', False),
                        ])
                        
                        # Find a lot with stock that hasn't been consumed yet in this batch
                        available_lot = False
                        for quant in available_quants:
                            if quant.lot_id and quant.lot_id.id not in consumed_raw_lots[raw_product.id]:
                                available_lot = quant.lot_id
                                consumed_raw_lots[raw_product.id].add(quant.lot_id.id)
                                break
                        
                        if available_lot:
                            line_vals['lot_id'] = available_lot.id
                        else:
                            # No available stock - raise error to inform user
                            raise UserError(_(
                                'No available stock found for serial-tracked component %s in location %s. '
                                'Please ensure stock is available before proceeding.'
                            ) % (raw_product.display_name, source_location.display_name))
                    
                    workorder_line = self.env['mrp.product.produce.line'].create(line_vals)

                
            
            # For tracked by-products, assign serial numbers before _record_production
            
            # Process by-products
            for finished_move in move_finished_ids:
                # Get the quantity to produce for this by-product
                qty_to_consume = produce_wizard._prepare_component_quantity(finished_move, produce_wizard.qty_producing)
                qty_to_consume = produce_wizard.product_uom_id._compute_quantity(
                    qty_to_consume,
                    produce_wizard.production_id.product_uom_id,
                    round=False
                )
                
               # Accumulate the quantity
                byproduct_accumulated[finished_move.id] += qty_to_consume
                
                # For serial-tracked by-products, only create line when accumulated >= 1.0
                if finished_move.product_id.tracking == 'serial':
                    if byproduct_accumulated[finished_move.id] >= 1.0:
                        # Create line for 1 unit
                        line_values_list = produce_wizard._generate_lines_values(finished_move, 1.0)
                        
                        # Create the workorder lines for by-products
                        for line_vals in line_values_list:
                            # Set the inverse field (finished_product_produce_id)
                            line_vals['finished_product_produce_id'] = produce_wizard.id
                            byproduct_line = self.env['mrp.product.produce.line'].create(line_vals)
                            
                            # Assign serial numbers for tracked by-products BEFORE _record_production
                            # Generate serial for by-product
                            if getattr(byproduct_line.product_id, 'lot_sequence_id', False):
                                bp_serial = byproduct_line.product_id.lot_sequence_id.next_by_id()
                            else:
                                bp_serial = self.env['ir.sequence'].next_by_code('stock.lot.serial')
                            
                            if not bp_serial:
                                raise UserError(_("Could not generate by-product serial for %s.") % byproduct_line.product_id.display_name)
                            
                            # Check duplicate
                            if self.env['stock.production.lot'].search_count([
                                ('name', '=', bp_serial),
                                ('product_id', '=', byproduct_line.product_id.id),
                                ('company_id', '=', production.company_id.id),
                            ]):
                                raise UserError(_("By-product serial already exists: %s") % bp_serial)
                            
                            # Create lot and assign to line
                            bp_lot = self.env['stock.production.lot'].create({
                                'name': bp_serial,
                                'product_id': byproduct_line.product_id.id,
                                'company_id': production.company_id.id,
                            })
                            byproduct_line.lot_id = bp_lot
                            byproduct_line.qty_done = 1.0
                            
                            # Reset accumulated quantity after creating the line
                            byproduct_accumulated[finished_move.id] -= 1.0
                else:
                    # For lot-tracked or non-tracked by-products, create lines normally
                    # Generate line values
                    line_values_list = produce_wizard._generate_lines_values(finished_move, qty_to_consume)
                    
                    # Create the workorder lines for by-products
                    for line_vals in line_values_list:
                        # Set the inverse field (finished_product_produce_id)
                        line_vals['finished_product_produce_id'] = produce_wizard.id
                        byproduct_line = self.env['mrp.product.produce.line'].create(line_vals)
                        
                        # For lot-tracked, create a lot if not already assigned
                        if byproduct_line.product_id.tracking == 'lot' and not byproduct_line.lot_id:
                            bp_lot = self.env['stock.production.lot'].create({
                                'product_id': byproduct_line.product_id.id,
                                'company_id': production.company_id.id,
                            })
                            byproduct_line.lot_id = bp_lot

            
            # Now call _record_production which will:
            # 1. Update finished move with the lot (via _update_finished_move)
            # 2. Update raw material moves with quantity_done (via _update_moves)
            # 3. Update by-product moves with quantity_done (via _update_moves)
            produce_wizard._record_production()
        
        return {'type': 'ir.actions.act_window_close'}

class MassSerialWizardLine(models.TransientModel):
    _name = 'bquick.mass.serial.wizard.line'
    _description = 'Mass Serial Number Wizard Line'

    wizard_id = fields.Many2one('bquick.mass.serial.wizard', 'Wizard', required=True, ondelete='cascade')
    serial_number = fields.Char('Serial Number', required=True)
    sequence = fields.Integer('Sequence', default=10)