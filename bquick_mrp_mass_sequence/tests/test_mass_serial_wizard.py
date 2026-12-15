# -*- coding: utf-8 -*-
import json
import os
import traceback
import time
from odoo.tests import Form
from odoo.tests.common import TransactionCase
from odoo.exceptions import UserError, ValidationError

# region agent log
def _agent_log_global(hypothesis_id, location, message, data=None):
    payload = {
        'sessionId': 'debug-session',
        'runId': 'post-fix-6',
        'hypothesisId': hypothesis_id,
        'location': location,
        'message': message,
        'data': data or {},
        'timestamp': int(time.time() * 1000),
    }
    try:
        with open('/odoo/.cursor/debug.log', 'a') as f:
            f.write(json.dumps(payload) + '\n')
    except Exception:
        pass

try:
    st = os.stat('/odoo/.cursor')
    _agent_log_global('H2', 'test_mass_serial_wizard.py:import', 'moduleImported', {
        'euid': os.geteuid() if hasattr(os, 'geteuid') else None,
        'egid': os.getegid() if hasattr(os, 'getegid') else None,
        'dir_mode': oct(st.st_mode),
        'dir_uid': st.st_uid,
        'dir_gid': st.st_gid,
    })
except Exception as e:
    _agent_log_global('H2', 'test_mass_serial_wizard.py:import', 'moduleImportedStatFailed', {
        'err': str(e),
    })
# endregion agent log


class TestMassSerialWizard(TransactionCase):
    """Test cases for mass serial number assignment wizard"""

    def setUp(self):
        super(TestMassSerialWizard, self).setUp()

        # region agent log
        self._agent_run_id = 'post-fix-6'

        def _agent_log(hypothesis_id, location, message, data=None):
            payload = {
                'sessionId': 'debug-session',
                'runId': self._agent_run_id,
                'hypothesisId': hypothesis_id,
                'location': location,
                'message': message,
                'data': data or {},
                'timestamp': int(time.time() * 1000),
            }
            try:
                with open('/odoo/.cursor/debug.log', 'a') as f:
                    f.write(json.dumps(payload) + '\n')
            except Exception:
                pass

        self._agent_log = _agent_log
        # endregion agent log
        
        # Get required models
        self.ProductProduct = self.env['product.product']
        self.ProductTemplate = self.env['product.template']
        self.StockProductionLot = self.env['stock.production.lot']
        self.MrpBom = self.env['mrp.bom']
        self.MrpProduction = self.env['mrp.production']
        self.StockLocation = self.env['stock.location']
        self.StockQuant = self.env['stock.quant']
        self.MassSerialWizard = self.env['bquick.mass.serial.wizard']
        self.MrpProductProduce = self.env['mrp.product.produce']
        
        # Get company
        self.company = self.env.company
        
        # Create stock locations
        self.stock_location = self.env.ref('stock.stock_location_stock')
        self.wh = self.env.ref('stock.warehouse0')
        # Production location (Odoo 13 safe)
        self.production_location = self.env['stock.location'].search([
            ('usage', '=', 'production'),
            ('company_id', '=', self.company.id),
        ], limit=1)
        if not self.production_location:
            self.production_location = self.env['stock.location'].search([
                ('usage', '=', 'production'),
            ], limit=1)
        
        # Create UOM
        self.uom_unit = self.env.ref('uom.product_uom_unit')

        # In this DB, product.template.purchase_line_warn is NOT NULL (customization),
        # so tests must set warning fields explicitly on product creation.
        #
        # However, some deployments enforce NOT NULL at DB level while the ORM field
        # is not present (module not installed / field removed). In that case the ORM
        # insert omits the column and PostgreSQL inserts NULL -> crash.
        # Fix for tests: ensure DB-level defaults exist for the columns.
        # region agent log
        try:
            self.env.cr.execute("""
                SELECT
                    is_nullable,
                    column_default
                FROM information_schema.columns
                WHERE table_name='product_template' AND column_name='purchase_line_warn'
            """)
            row = self.env.cr.fetchone()
            self._agent_log('H6', 'test_mass_serial_wizard.py:setUp', 'dbColumnInfoBefore', {
                'column': 'purchase_line_warn',
                'exists': bool(row),
                'is_nullable': row[0] if row else None,
                'column_default': row[1] if row else None,
            })
        except Exception as e:
            self._agent_log('H6', 'test_mass_serial_wizard.py:setUp', 'dbColumnInfoBeforeFailed', {
                'err': repr(e),
            })
        # endregion agent log
        try:
            self.env.cr.execute("ALTER TABLE product_template ALTER COLUMN purchase_line_warn SET DEFAULT 'no-message'")
            self.env.cr.execute("ALTER TABLE product_template ALTER COLUMN sale_line_warn SET DEFAULT 'no-message'")
            self._agent_log('H6', 'test_mass_serial_wizard.py:setUp', 'dbDefaultsEnsured', {
                'purchase_line_warn_default': 'no-message',
                'sale_line_warn_default': 'no-message',
            })
        except Exception as e:
            self._agent_log('H6', 'test_mass_serial_wizard.py:setUp', 'dbDefaultsEnsureFailed', {
                'err': repr(e),
            })
            raise

        # region agent log
        self._agent_log('H5', 'test_mass_serial_wizard.py:setUp', 'warnFieldsPresence', {
            'product_template_has_purchase_line_warn': 'purchase_line_warn' in self.env['product.template']._fields,
            'product_template_has_sale_line_warn': 'sale_line_warn' in self.env['product.template']._fields,
            'product_product_has_purchase_line_warn': 'purchase_line_warn' in self.env['product.product']._fields,
            'product_product_has_sale_line_warn': 'sale_line_warn' in self.env['product.product']._fields,
        })
        # endregion agent log
        self._product_warn_defaults = {}
        if 'purchase_line_warn' in self.env['product.template']._fields:
            self._product_warn_defaults['purchase_line_warn'] = 'no-message'
        if 'sale_line_warn' in self.env['product.template']._fields:
            self._product_warn_defaults['sale_line_warn'] = 'no-message'

        def _create_product_variant(name, tracking, product_type='product'):
            tmpl_vals = {
                'name': name,
                'type': product_type,
                'tracking': tracking,
                'uom_id': self.uom_unit.id,
                'uom_po_id': self.uom_unit.id,
            }
            tmpl_vals.update(self._product_warn_defaults)
            # region agent log
            self._agent_log('H4', 'test_mass_serial_wizard.py:setUp', 'createTemplate', {
                'name': tmpl_vals.get('name'),
                'tracking': tmpl_vals.get('tracking'),
                'purchase_line_warn': tmpl_vals.get('purchase_line_warn'),
                'sale_line_warn': tmpl_vals.get('sale_line_warn'),
            })
            # endregion agent log
            tmpl = self.ProductTemplate.create(tmpl_vals)
            variant = tmpl.product_variant_id
            # region agent log
            self._agent_log('H4', 'test_mass_serial_wizard.py:setUp', 'createdVariant', {
                'tmpl_id': tmpl.id,
                'product_id': variant.id,
                'tmpl_purchase_line_warn': getattr(tmpl, 'purchase_line_warn', None),
                'tmpl_sale_line_warn': getattr(tmpl, 'sale_line_warn', None),
            })
            # endregion agent log
            return variant

        self._create_product_variant = _create_product_variant
        
        # Create finished product (serial-tracked)
        self.finished_product = self._create_product_variant('Test Finished Product', 'serial')
        
        # Create raw material products
        self.raw_material_1 = self._create_product_variant('Raw Material 1', 'none')
        
        # Keep raw materials untracked in tests unless we explicitly test component tracking.
        # Serial-tracked components require per-line lot/serial assignment, otherwise
        # mrp_product_produce._record_production() raises.
        self.raw_material_2 = self._create_product_variant('Raw Material 2', 'none')
        
        # Create by-product products
        self.byproduct_serial = self._create_product_variant('By-Product (Serial)', 'serial')
        
        self.byproduct_lot = self._create_product_variant('By-Product (Lot)', 'lot')

    def _create_bom_basic(self, finished_product, raw_materials):
        """Create a basic BOM without by-products"""
        bom_lines = []
        for raw_mat in raw_materials:
            bom_lines.append((0, 0, {
                'product_id': raw_mat.id,
                'product_qty': 1.0,
                'product_uom_id': self.uom_unit.id,
            }))
        
        bom = self.MrpBom.create({
            'product_tmpl_id': finished_product.product_tmpl_id.id,
            'product_qty': 1.0,
            'product_uom_id': self.uom_unit.id,
            'type': 'normal',
            'bom_line_ids': bom_lines,
        })
        # region agent log
        self._agent_log('H7', 'test_mass_serial_wizard.py:_create_bom_basic', 'bomCreated', {
            'bom_id': bom.id,
            'bom_line_count': len(bom.bom_line_ids),
            'tmpl_id': bom.product_tmpl_id.id,
        })
        # endregion agent log
        return bom

    def _create_bom_with_byproducts(self, finished_product, raw_materials, byproducts):
        """Create a BOM with by-products"""
        bom_lines = []
        for raw_mat in raw_materials:
            bom_lines.append((0, 0, {
                'product_id': raw_mat.id,
                'product_qty': 1.0,
                'product_uom_id': self.uom_unit.id,
            }))
        
        byproduct_lines = []
        for byproduct in byproducts:
            byproduct_lines.append((0, 0, {
                'product_id': byproduct.id,
                'product_qty': 1.0,
                'product_uom_id': self.uom_unit.id,
            }))
        
        bom = self.MrpBom.create({
            'product_tmpl_id': finished_product.product_tmpl_id.id,
            'product_qty': 1.0,
            'product_uom_id': self.uom_unit.id,
            'type': 'normal',
            'bom_line_ids': bom_lines,
            'byproduct_ids': byproduct_lines,
        })
        return bom

    def _ensure_inventory(self, product, location, qty):
        """Ensure product has inventory in location"""
        self.StockQuant.create({
            'product_id': product.id,
            'location_id': location.id,
            'quantity': qty,
        })

    def _create_manufacturing_order(self, product, qty, bom):
        """Create a manufacturing order"""
        # Use Form to ensure onchange logic runs (BOM explosion / component moves)
        mo_form = Form(self.MrpProduction)
        mo_form.product_id = product
        mo_form.product_qty = qty
        mo_form.product_uom_id = self.uom_unit
        mo_form.bom_id = bom
        mo = mo_form.save()
        # region agent log
        self._agent_log('H7', 'test_mass_serial_wizard.py:_create_manufacturing_order', 'moCreated', {
            'mo_id': mo.id,
            'bom_id': mo.bom_id.id,
            'raw_move_count_before_confirm': len(mo.move_raw_ids),
        })
        # endregion agent log
        mo.action_confirm()
        return mo

    def _base_process_assign_serials(self, production, serial_numbers):
        """Simulate base Odoo process: manually assign serials one by one"""
        finished_move = production.move_finished_ids.filtered(
            lambda m: m.product_id == production.product_id and m.state != 'cancel'
        )[0]
        
        # Track by-product accumulated quantities
        byproduct_moves = production.move_finished_ids.filtered(
            lambda m: m.product_id != production.product_id and 
            m.product_id.tracking in ('serial', 'lot') and
            m.state not in ('done', 'cancel')
        )
        byproduct_accumulated = {move.id: 0.0 for move in byproduct_moves}
        
        lots_created = []
        for serial in serial_numbers:
            # Create lot
            lot = self.StockProductionLot.create({
                'name': serial,
                'product_id': production.product_id.id,
                'company_id': production.company_id.id,
            })
            lots_created.append(lot)
            
            # Create produce wizard
            produce_wizard = self.MrpProductProduce.create({
                'serial': True,
                'production_id': production.id,
                'product_id': production.product_id.id,
                'product_uom_id': production.product_id.uom_id.id,
                'qty_producing': 1.0,
                'finished_lot_id': lot.id,
                'consumption': production.bom_id.consumption if production.bom_id else 'flexible',
            })
            
            # Process raw materials
            move_raw_ids = produce_wizard.move_raw_ids.filtered(
                lambda m: m.state not in ('done', 'cancel')
            )
            for raw_move in move_raw_ids:
                qty_to_consume = produce_wizard._prepare_component_quantity(
                    raw_move, produce_wizard.qty_producing
                )
                qty_to_consume = produce_wizard.product_uom_id._compute_quantity(
                    qty_to_consume,
                    produce_wizard.production_id.product_uom_id,
                    round=False
                )
                line_values_list = produce_wizard._generate_lines_values(raw_move, qty_to_consume)
                for line_vals in line_values_list:
                    line_vals['raw_product_produce_id'] = produce_wizard.id
                    self.env['mrp.product.produce.line'].create(line_vals)
            
            # Process by-products
            move_finished_ids = produce_wizard.move_finished_ids.filtered(
                lambda m: m.product_id != production.product_id and 
                m.state not in ('done', 'cancel')
            )
            for finished_move in move_finished_ids:
                qty_to_consume = produce_wizard._prepare_component_quantity(
                    finished_move, produce_wizard.qty_producing
                )
                qty_to_consume = produce_wizard.product_uom_id._compute_quantity(
                    qty_to_consume,
                    produce_wizard.production_id.product_uom_id,
                    round=False
                )
                byproduct_accumulated[finished_move.id] += qty_to_consume
                
                if finished_move.product_id.tracking == 'serial':
                    if byproduct_accumulated[finished_move.id] >= 1.0:
                        line_values_list = produce_wizard._generate_lines_values(finished_move, 1.0)
                        for line_vals in line_values_list:
                            line_vals['finished_product_produce_id'] = produce_wizard.id
                            byproduct_line = self.env['mrp.product.produce.line'].create(line_vals)
                            
                            # Generate serial for by-product
                            if getattr(byproduct_line.product_id, 'lot_sequence_id', False):
                                bp_serial = byproduct_line.product_id.lot_sequence_id.next_by_id()
                            else:
                                bp_serial = self.env['ir.sequence'].next_by_code('stock.lot.serial')
                            
                            if not bp_serial:
                                raise UserError("Could not generate by-product serial")
                            
                            # Check duplicate
                            if self.StockProductionLot.search_count([
                                ('name', '=', bp_serial),
                                ('product_id', '=', byproduct_line.product_id.id),
                                ('company_id', '=', production.company_id.id),
                            ]):
                                raise UserError("By-product serial already exists: %s" % bp_serial)
                            
                            # Create lot and assign
                            bp_lot = self.StockProductionLot.create({
                                'name': bp_serial,
                                'product_id': byproduct_line.product_id.id,
                                'company_id': production.company_id.id,
                            })
                            byproduct_line.lot_id = bp_lot
                            byproduct_line.qty_done = 1.0
                            byproduct_accumulated[finished_move.id] -= 1.0
                else:
                    line_values_list = produce_wizard._generate_lines_values(finished_move, qty_to_consume)
                    for line_vals in line_values_list:
                        line_vals['finished_product_produce_id'] = produce_wizard.id
                        byproduct_line = self.env['mrp.product.produce.line'].create(line_vals)
                        if byproduct_line.product_id.tracking == 'lot' and not byproduct_line.lot_id:
                            bp_lot = self.StockProductionLot.create({
                                'product_id': byproduct_line.product_id.id,
                                'company_id': production.company_id.id,
                            })
                            byproduct_line.lot_id = bp_lot
            
            # Record production
            produce_wizard._record_production()
        
        return lots_created

    def _custom_process_assign_serials(self, production, serial_numbers):
        """Use custom mass serial wizard to assign serials"""
        finished_move = production.move_finished_ids.filtered(
            lambda m: m.product_id == production.product_id and m.state != 'cancel'
        )[0]

        # region agent log
        self._agent_log('H8', 'test_mass_serial_wizard.py:_custom_process_assign_serials', 'finishedMoveState', {
            'mo_id': production.id,
            'move_id': finished_move.id,
            'product_uom_qty': finished_move.product_uom_qty,
            'move_line_count': len(finished_move.move_line_ids),
            'move_line_qty_done_sum': sum(finished_move.move_line_ids.mapped('qty_done')),
            'move_line_with_lot_count': len(finished_move.move_line_ids.filtered(lambda ml: ml.lot_id)),
            'move_line_with_lot_qty_done_sum': sum(finished_move.move_line_ids.filtered(lambda ml: ml.lot_id).mapped('qty_done')),
        })
        # endregion agent log

        # Align with wizard's own remaining computation (it will block if we exceed it).
        produced_lines = finished_move.move_line_ids.filtered(lambda ml: ml.qty_done > 0 and ml.lot_id)
        already_produced = len(produced_lines)
        move_qty_done = sum(finished_move.move_line_ids.mapped('qty_done'))
        already_produced = max(already_produced, int(move_qty_done))
        actual_remaining = int(finished_move.product_uom_qty) - already_produced
        # region agent log
        self._agent_log('H8', 'test_mass_serial_wizard.py:_custom_process_assign_serials', 'remainingComputed', {
            'already_produced': already_produced,
            'actual_remaining': actual_remaining,
            'requested_serial_count': len(serial_numbers),
        })
        # endregion agent log
        if len(serial_numbers) > actual_remaining:
            serial_numbers = serial_numbers[:actual_remaining]
            # region agent log
            self._agent_log('H8', 'test_mass_serial_wizard.py:_custom_process_assign_serials', 'serialsTrimmed', {
                'new_serial_count': len(serial_numbers),
            })
            # endregion agent log
        
        # Create wizard
        wizard = self.MassSerialWizard.create({
            'production_id': production.id,
            'product_id': production.product_id.id,
            'move_id': finished_move.id,
            'qty_to_produce': int(finished_move.product_uom_qty),
            'existing_count': 0,
            'remaining_count': int(finished_move.product_uom_qty),
            'serial_generation_method': 'manual',
            'first_serial_number': serial_numbers[0] if serial_numbers else None,
        })
        
        # Generate serial numbers
        wizard.action_generate_serial_numbers()
        
        # Update wizard lines with all serials
        wizard_lines = []
        for idx, serial in enumerate(serial_numbers):
            wizard_lines.append((0, 0, {
                'serial_number': serial,
                'sequence': (idx + 1) * 10,
            }))
        wizard.write({'serial_line_ids': [(5, 0, 0)] + wizard_lines})
        
        # Confirm wizard
        wizard.action_confirm()
        
        # Get created lots
        lots = self.StockProductionLot.search([
            ('product_id', '=', production.product_id.id),
            ('company_id', '=', production.company_id.id),
            ('name', 'in', serial_numbers),
        ])
        return lots

    def _compare_production_results(self, production_base, production_custom, serial_numbers):
        """Compare results between base and custom processes"""
        # Note: In a single DB, we cannot reuse the same serial names for the same product
        # across two separate MOs because the wizard enforces duplicate protection.
        # So we compare structural/relational outcomes rather than exact lot names.

        # Compare finished move lines
        finished_move_base = production_base.move_finished_ids.filtered(
            lambda m: m.product_id == production_base.product_id
        )[0]
        finished_move_custom = production_custom.move_finished_ids.filtered(
            lambda m: m.product_id == production_custom.product_id
        )[0]
        
        move_lines_base = finished_move_base.move_line_ids.filtered(lambda ml: ml.lot_id)
        move_lines_custom = finished_move_custom.move_line_ids.filtered(lambda ml: ml.lot_id)
        
        self.assertEqual(len(move_lines_base), len(move_lines_custom),
                        "Number of finished move lines should be the same")
        
        # Compare lot assignments structurally (do not compare lot names)
        self.assertEqual(
            move_lines_base.mapped('lot_id.product_id.id'),
            move_lines_custom.mapped('lot_id.product_id.id'),
            "Finished move line lots should be for the same product"
        )
        self.assertTrue(all(ml.qty_done == 1.0 for ml in move_lines_base),
                        "Base finished move lines should all be qty_done=1.0 for serial tracking")
        self.assertTrue(all(ml.qty_done == 1.0 for ml in move_lines_custom),
                        "Custom finished move lines should all be qty_done=1.0 for serial tracking")
        
        # Compare quantity_done on finished moves
        qty_done_base = sum(move_lines_base.mapped('qty_done'))
        qty_done_custom = sum(move_lines_custom.mapped('qty_done'))
        self.assertEqual(qty_done_base, qty_done_custom,
                        "Finished move quantity_done should be the same")
        
        # Compare raw material moves
        raw_moves_base = production_base.move_raw_ids
        raw_moves_custom = production_custom.move_raw_ids
        
        self.assertEqual(len(raw_moves_base), len(raw_moves_custom),
                        "Number of raw material moves should be the same")
        
        for raw_move_base in raw_moves_base:
            raw_move_custom = raw_moves_custom.filtered(
                lambda m: m.product_id == raw_move_base.product_id
            )
            self.assertTrue(raw_move_custom, 
                          "Raw material move should exist in custom process")
            raw_move_custom = raw_move_custom[0]
            
            # Compare quantity_done
            qty_done_base = raw_move_base.quantity_done
            qty_done_custom = raw_move_custom.quantity_done
            self.assertEqual(qty_done_base, qty_done_custom,
                            "Raw material quantity_done should match for %s" % raw_move_base.product_id.name)
            
            # Compare produce lines
            produce_lines_base = self.env['mrp.product.produce.line'].search([
                ('raw_product_produce_id.production_id', '=', production_base.id),
                ('product_id', '=', raw_move_base.product_id.id),
            ])
            produce_lines_custom = self.env['mrp.product.produce.line'].search([
                ('raw_product_produce_id.production_id', '=', production_custom.id),
                ('product_id', '=', raw_move_base.product_id.id),
            ])
            
            total_qty_base = sum(produce_lines_base.mapped('qty_done'))
            total_qty_custom = sum(produce_lines_custom.mapped('qty_done'))
            self.assertEqual(total_qty_base, total_qty_custom,
                            "Total produce line qty_done should match for %s" % raw_move_base.product_id.name)
        
        # Compare production order states
        self.assertEqual(production_base.state, production_custom.state,
                        "Production order states should match")

    def _compare_byproduct_results(self, production_base, production_custom):
        """Compare by-product results between base and custom processes"""
        byproduct_moves_base = production_base.move_finished_ids.filtered(
            lambda m: m.product_id != production_base.product_id
        )
        byproduct_moves_custom = production_custom.move_finished_ids.filtered(
            lambda m: m.product_id != production_custom.product_id
        )
        
        self.assertEqual(len(byproduct_moves_base), len(byproduct_moves_custom),
                        "Number of by-product moves should be the same")
        
        for byproduct_move_base in byproduct_moves_base:
            byproduct_move_custom = byproduct_moves_custom.filtered(
                lambda m: m.product_id == byproduct_move_base.product_id
            )
            self.assertTrue(byproduct_move_custom,
                          "By-product move should exist in custom process")
            byproduct_move_custom = byproduct_move_custom[0]
            
            # Compare quantity_done
            qty_done_base = byproduct_move_base.quantity_done
            qty_done_custom = byproduct_move_custom.quantity_done
            self.assertEqual(qty_done_base, qty_done_custom,
                            "By-product quantity_done should match for %s" % byproduct_move_base.product_id.name)
            
            # Compare lots if tracked
            if byproduct_move_base.product_id.tracking in ('serial', 'lot'):
                move_lines_base = byproduct_move_base.move_line_ids.filtered(lambda ml: ml.lot_id)
                move_lines_custom = byproduct_move_custom.move_line_ids.filtered(lambda ml: ml.lot_id)
                
                self.assertEqual(len(move_lines_base), len(move_lines_custom),
                                "Number of by-product move lines should be the same for %s" % 
                                byproduct_move_base.product_id.name)
                
                # Compare lot names
                if byproduct_move_base.product_id.tracking == 'serial':
                    lots_base = set(move_lines_base.mapped('lot_id.name'))
                    lots_custom = set(move_lines_custom.mapped('lot_id.name'))
                    # Note: Serial numbers might differ if auto-generated, so we just check count
                    self.assertEqual(len(lots_base), len(lots_custom),
                                    "Number of by-product serial lots should be the same")

    def test_mass_serial_vs_base_process_basic(self):
        """Test basic scenario: Compare base process vs custom wizard"""
        # Setup inventory
        self._ensure_inventory(self.raw_material_1, self.stock_location, 10.0)
        self._ensure_inventory(self.raw_material_2, self.stock_location, 10.0)
        
        # Create BOM
        bom = self._create_bom_basic(
            self.finished_product,
            [self.raw_material_1, self.raw_material_2]
        )
        
        # Create two identical manufacturing orders
        qty = 3
        base_serial_numbers = ['SNB001', 'SNB002', 'SNB003']
        custom_serial_numbers = ['SNC001', 'SNC002', 'SNC003']
        
        mo_base = self._create_manufacturing_order(self.finished_product, qty, bom)
        mo_custom = self._create_manufacturing_order(self.finished_product, qty, bom)
        
        # Process using base method
        self._base_process_assign_serials(mo_base, base_serial_numbers)
        
        # Process using custom wizard
        self._custom_process_assign_serials(mo_custom, custom_serial_numbers)
        
        # Compare results
        self._compare_production_results(mo_base, mo_custom, custom_serial_numbers)

    def test_mass_serial_vs_base_process_with_byproducts(self):
        """Test with by-products: Compare base process vs custom wizard"""
        # Setup inventory
        self._ensure_inventory(self.raw_material_1, self.stock_location, 10.0)
        self._ensure_inventory(self.raw_material_2, self.stock_location, 10.0)
        
        # Create BOM with by-products
        bom = self._create_bom_with_byproducts(
            self.finished_product,
            [self.raw_material_1, self.raw_material_2],
            [self.byproduct_serial, self.byproduct_lot]
        )
        
        # Create two identical manufacturing orders
        qty = 3
        base_serial_numbers = ['SNB101', 'SNB102', 'SNB103']
        custom_serial_numbers = ['SNC101', 'SNC102', 'SNC103']
        
        mo_base = self._create_manufacturing_order(self.finished_product, qty, bom)
        mo_custom = self._create_manufacturing_order(self.finished_product, qty, bom)
        
        # Process using base method
        self._base_process_assign_serials(mo_base, base_serial_numbers)
        
        # Process using custom wizard
        self._custom_process_assign_serials(mo_custom, custom_serial_numbers)
        
        # Compare results
        self._compare_production_results(mo_base, mo_custom, custom_serial_numbers)
        self._compare_byproduct_results(mo_base, mo_custom)

    def test_serial_generation_method_manual(self):
        """Test manual serial number generation"""
        # Setup inventory
        self._ensure_inventory(self.raw_material_1, self.stock_location, 10.0)
        
        # Create BOM
        bom = self._create_bom_basic(self.finished_product, [self.raw_material_1])
        
        # Create MO
        mo = self._create_manufacturing_order(self.finished_product, 3, bom)
        finished_move = mo.move_finished_ids.filtered(
            lambda m: m.product_id == mo.product_id
        )[0]
        
        # Create wizard with manual method
        wizard = self.MassSerialWizard.create({
            'production_id': mo.id,
            'product_id': mo.product_id.id,
            'move_id': finished_move.id,
            'qty_to_produce': 3,
            'existing_count': 0,
            'remaining_count': 3,
            'serial_generation_method': 'manual',
            'first_serial_number': 'MANUAL001',
        })
        
        # Generate serials
        wizard.action_generate_serial_numbers()
        
        # Check generated serials
        generated_serials = wizard.serial_line_ids.mapped('serial_number')
        self.assertEqual(len(generated_serials), 3)
        self.assertIn('MANUAL001', generated_serials)
        self.assertIn('MANUAL002', generated_serials)
        self.assertIn('MANUAL003', generated_serials)

    def test_serial_generation_method_sequence(self):
        """Test sequence-based serial number generation"""
        # Create sequence for product
        sequence = self.env['ir.sequence'].create({
            'name': 'Test Lot Sequence',
            'code': 'test.lot.sequence',
            'prefix': 'SEQ',
            'padding': 4,
            'number_increment': 1,
            'number_next_actual': 1,
        })
        self.finished_product.lot_sequence_id = sequence.id
        
        # Setup inventory
        self._ensure_inventory(self.raw_material_1, self.stock_location, 10.0)
        
        # Create BOM
        bom = self._create_bom_basic(self.finished_product, [self.raw_material_1])
        
        # Create MO
        mo = self._create_manufacturing_order(self.finished_product, 3, bom)
        finished_move = mo.move_finished_ids.filtered(
            lambda m: m.product_id == mo.product_id
        )[0]
        
        # Create wizard with sequence method
        wizard = self.MassSerialWizard.create({
            'production_id': mo.id,
            'product_id': mo.product_id.id,
            'move_id': finished_move.id,
            'qty_to_produce': 3,
            'existing_count': 0,
            'remaining_count': 3,
            'serial_generation_method': 'sequence',
        })
        
        # Generate serials
        wizard.action_generate_serial_numbers()
        
        # Check generated serials
        generated_serials = wizard.serial_line_ids.mapped('serial_number')
        self.assertEqual(len(generated_serials), 3)
        # Check format matches sequence
        for serial in generated_serials:
            self.assertTrue(serial.startswith('SEQ'))
            self.assertEqual(len(serial), 7)  # SEQ + 4 digits

    def test_duplicate_serial_detection(self):
        """Test duplicate serial number detection"""
        # Create existing lot
        self.StockProductionLot.create({
            'name': 'EXISTING001',
            'product_id': self.finished_product.id,
            'company_id': self.company.id,
        })
        
        # Setup inventory
        self._ensure_inventory(self.raw_material_1, self.stock_location, 10.0)
        
        # Create BOM
        bom = self._create_bom_basic(self.finished_product, [self.raw_material_1])
        
        # Create MO
        mo = self._create_manufacturing_order(self.finished_product, 2, bom)
        finished_move = mo.move_finished_ids.filtered(
            lambda m: m.product_id == mo.product_id
        )[0]
        
        # Create wizard
        wizard = self.MassSerialWizard.create({
            'production_id': mo.id,
            'product_id': mo.product_id.id,
            'move_id': finished_move.id,
            'qty_to_produce': 2,
            'existing_count': 0,
            'remaining_count': 2,
            'serial_generation_method': 'manual',
            'first_serial_number': 'EXISTING001',
        })
        
        # Try to generate - should raise error
        with self.assertRaises(UserError):
            wizard.action_generate_serial_numbers()

    def test_partial_production(self):
        """Test with partially produced MO"""
        # Setup inventory
        self._ensure_inventory(self.raw_material_1, self.stock_location, 10.0)
        
        # Create BOM
        bom = self._create_bom_basic(self.finished_product, [self.raw_material_1])
        
        # Create MO
        mo = self._create_manufacturing_order(self.finished_product, 5, bom)
        finished_move = mo.move_finished_ids.filtered(
            lambda m: m.product_id == mo.product_id
        )[0]
        
        # Produce 2 units first (base process)
        self._base_process_assign_serials(mo, ['SN001', 'SN002'])
        
        # Now use custom wizard for remaining 3
        wizard = self.MassSerialWizard.create({
            'production_id': mo.id,
            'product_id': mo.product_id.id,
            'move_id': finished_move.id,
            'qty_to_produce': 5,
            'existing_count': 2,
            'remaining_count': 3,
            'serial_generation_method': 'manual',
            'first_serial_number': 'SN003',
        })
        
        # Generate remaining serials
        wizard.action_generate_serial_numbers()
        
        # Check only 3 serials generated
        generated_serials = wizard.serial_line_ids.mapped('serial_number')
        self.assertEqual(len(generated_serials), 3)
        self.assertIn('SN003', generated_serials)
        self.assertIn('SN004', generated_serials)
        self.assertIn('SN005', generated_serials)