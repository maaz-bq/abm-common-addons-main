# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class WarrantyPolicy(models.Model):
    _name = 'warranty.policy'
    _description = 'Warranty Policy'
    _order = 'product_id, id desc'
    _check_company_auto = True

    WARRANTY_ERP_SELECTION = [
        ('ael', 'AEL'),
        ('wbl', 'WBL'),
        ('gdl', 'GDL'),
    ]

    name = fields.Char(
        'Name',
        compute='_compute_name',
        store=True,
        readonly=True,
    )
    product_id = fields.Many2one(
        'product.product',
        string='Product',
        required=True,
        ondelete='restrict',
        domain="[('state', '=', 'approve')]",
    )
    period_unit = fields.Selection(
        selection=[
            ('days', 'Days'),
            ('months', 'Months'),
            ('years', 'Years'),
        ],
        string='Period Unit',
        required=True,
        default='months',
    )
    period_value = fields.Integer(
        string='Period Value',
        required=True,
        default=6,
    )
    std_head_id = fields.Many2one(
        'single.line.mo2.std.head',
        string='Conversion Standard',
        readonly=True,
        copy=False,
        help='Conversion-standard BoM used to populate the component list.',
    )
    component_line_ids = fields.One2many(
        'warranty.policy.component.line',
        'policy_id',
        string='Components',
        copy=True,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        required=True,
    )
    is_warranty_provider = fields.Boolean(
        string='This Company Is Warranty Provider',
        default=False,
        help='When enabled, this ERP company is responsible for warranty on this product. '
             'When disabled, select which ERP (AEL / WBL / GDL) is the warranty provider.',
    )
    warranty_provider_erp = fields.Selection(
        selection=WARRANTY_ERP_SELECTION,
        string='Warranty Provider (ERP)',
        required=True,
        default=lambda self: self._default_warranty_provider_erp(),
        help='ERP company responsible for warranty. Sent to HRMS as warranty_provider and '
             'origin_erp and does not change when the serial is sold again.',
    )
    created_at = fields.Datetime(
        string='Created At',
        readonly=True,
        default=fields.Datetime.now,
        copy=False,
    )
    last_update = fields.Datetime(
        string='Last Update',
        readonly=True,
        copy=False,
    )

    @api.model
    def _default_warranty_provider_erp(self):
        short = (getattr(self.env.company, 'short_code', None) or 'ael').strip().lower()
        if short in dict(self.WARRANTY_ERP_SELECTION):
            return short
        return 'ael'

    _sql_constraints = [
        (
            'warranty_policy_product_company_uniq',
            'unique(product_id, company_id)',
            'A warranty policy already exists for this product in this company.',
        ),
    ]

    @api.depends('product_id', 'period_value', 'period_unit')
    def _compute_name(self):
        unit_labels = dict(self._fields['period_unit'].selection)
        for policy in self:
            if policy.product_id:
                unit_label = unit_labels.get(policy.period_unit, policy.period_unit)
                policy.name = '%s - %s %s' % (
                    policy.product_id.display_name,
                    policy.period_value,
                    unit_label,
                )
            else:
                policy.name = _('New Warranty Policy')

    @api.constrains('period_value')
    def _check_period_value(self):
        for policy in self:
            if policy.period_value <= 0:
                raise ValidationError(_('Period value must be greater than zero.'))

    @api.constrains('is_warranty_provider', 'warranty_provider_erp', 'company_id')
    def _check_warranty_provider_erp(self):
        for policy in self:
            if not policy.warranty_provider_erp:
                raise ValidationError(_('Warranty provider (ERP) is required.'))
            if not policy.is_warranty_provider:
                continue
            short = (getattr(policy.company_id, 'short_code', None) or '').strip().lower()
            if short and policy.warranty_provider_erp != short:
                raise ValidationError(_(
                    'When this company is the warranty provider, warranty provider (ERP) '
                    'must match the company short code (%s).'
                ) % short.upper())

    @api.onchange('is_warranty_provider', 'company_id')
    def _onchange_is_warranty_provider(self):
        if self.is_warranty_provider and self.company_id:
            short = (getattr(self.company_id, 'short_code', None) or '').strip().lower()
            if short in dict(self.WARRANTY_ERP_SELECTION):
                self.warranty_provider_erp = short

    def get_warranty_provider_code(self):
        """Uppercase ERP code sent to HRMS as warranty_provider."""
        self.ensure_one()
        return (self.warranty_provider_erp or '').upper()

    def get_origin_erp_code(self):
        """Origin ERP for HRMS — fixed per policy, not the delivering company."""
        return self.get_warranty_provider_code()

    @api.model
    def _find_conversion_standard(self, product):
        if not product:
            return self.env['single.line.mo2.std.head']
        return self.env['single.line.mo2.std.head'].search([
            ('product_id', '=', product.id),
            ('state', '=', 'done'),
        ], limit=1)

    def _get_tracked_rm_lines(self, std_head):
        """Return conversion-standard RM lines whose product has serial/lot tracking."""
        return std_head.rm_line_ids.filtered(
            lambda line: line.product_id.tracking in ('serial', 'lot')
        )

    def _prepare_component_line_commands(self, std_head):
        self.ensure_one()
        if not std_head:
            return [(5, 0, 0)]

        tracked_rm_lines = self._get_tracked_rm_lines(std_head)
        existing_by_product = {
            line.product_id.id: line for line in self.component_line_ids
        }
        rm_product_ids = tracked_rm_lines.mapped('product_id').ids
        commands = []

        for rm_line in tracked_rm_lines:
            product_id = rm_line.product_id.id
            vals = {
                'product_id': product_id,
                'qty': rm_line.qty,
                'rm_line_id': rm_line.id,
            }
            existing = existing_by_product.get(product_id)
            if existing:
                commands.append((1, existing.id, vals))
            else:
                vals['same_as_product'] = True
                commands.append((0, 0, vals))

        for line in self.component_line_ids:
            if line.product_id.id not in rm_product_ids:
                commands.append((2, line.id))

        return commands

    def _load_components_from_conversion_standard(self):
        for policy in self:
            std_head = policy._find_conversion_standard(policy.product_id)
            policy.std_head_id = std_head
            policy.component_line_ids = policy._prepare_component_line_commands(std_head)

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if not self.product_id:
            self.std_head_id = False
            self.component_line_ids = [(5, 0, 0)]
            return
        std_head = self._find_conversion_standard(self.product_id)
        self.std_head_id = std_head
        if not std_head:
            self.component_line_ids = [(5, 0, 0)]
            return
        self.component_line_ids = self._prepare_component_line_commands(std_head)

    def _sanitize_client_component_commands(self, commands):
        """Drop client O2M creates that omit readonly BoM fields."""
        if not commands:
            return commands
        sanitized = []
        for command in commands:
            if command[0] == 0 and not command[2].get('product_id'):
                continue
            sanitized.append(command)
        return sanitized

    @api.model
    def create(self, vals):
        vals = dict(vals)
        vals.pop('component_line_ids', None)
        policy = super(WarrantyPolicy, self).create(vals)
        if policy.product_id:
            policy._load_components_from_conversion_standard()
        return policy

    def write(self, vals):
        write_vals = dict(vals)
        if 'component_line_ids' in write_vals:
            write_vals['component_line_ids'] = self._sanitize_client_component_commands(
                write_vals['component_line_ids']
            )
        if write_vals.keys() - {'last_update'}:
            write_vals['last_update'] = fields.Datetime.now()
        res = super(WarrantyPolicy, self).write(write_vals)
        if 'product_id' in vals:
            self._load_components_from_conversion_standard()
        return res

    def get_component_period(self, component_line):
        """Return (period_unit, period_value) for a component line."""
        self.ensure_one()
        if component_line.same_as_product:
            return self.period_unit, self.period_value
        component_policy = component_line.component_policy_id
        if component_policy:
            return component_policy.period_unit, component_policy.period_value
        return False, 0

    def build_policy_snapshot(self):
        """Build a serializable snapshot for HRMS delivery push (future use)."""
        self.ensure_one()
        return {
            'policy_id': self.id,
            'product_id': self.product_id.id,
            'product_name': self.product_id.display_name,
            'period_unit': self.period_unit,
            'period_value': self.period_value,
            'is_warranty_provider': self.is_warranty_provider,
            'warranty_provider': self.get_warranty_provider_code(),
            'origin_erp': self.get_origin_erp_code(),
            'components': [
                dict(
                    product_id=line.product_id.id,
                    product_name=line.product_id.display_name,
                    same_as_product=line.same_as_product,
                    period_unit=period_unit,
                    period_value=period_value,
                    component_policy_id=line.component_policy_id.id or False,
                )
                for line in self.component_line_ids
                for period_unit, period_value in [self.get_component_period(line)]
            ],
        }

    @api.model
    def get_policy_for_product(self, product, company=None):
        if not product:
            return self.browse()
        company = company or self.env.company
        return self.search([
            ('company_id', '=', company.id),
            ('product_id', '=', product.id),
        ], limit=1)
