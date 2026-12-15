# -*- coding: utf-8 -*-
from re import findall as regex_findall
from re import split as regex_split

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_compare, float_is_zero


class StockSnRetrofitWizard(models.TransientModel):
    _name = "stock.sn.retrofit.wizard"
    _description = "Retrofit Serial Numbers on Existing Stock"

    product_id = fields.Many2one(
        "product.product",
        string="Product",
        required=True,
        domain="[('tracking', '=', 'serial'), ('type', '=', 'product')]",
    )
    location_id = fields.Many2one(
        "stock.location",
        string="Location",
        required=True,
        domain="[('usage', 'in', ['internal', 'transit'])]",
        help="Internal location (parent allowed). Untracked quants in this "
             "location and all its children will be retrofitted.",
    )
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
    )
    untracked_qty = fields.Float(
        string="Untracked On-Hand Qty",
        compute="_compute_untracked_qty",
        digits="Product Unit of Measure",
        help="Total quantity of the selected product with no lot/serial in "
             "the chosen location (and its children).",
    )
    untracked_quant_count = fields.Integer(
        string="Untracked Quant Count",
        compute="_compute_untracked_qty",
    )

    generation_method = fields.Selection(
        [
            ("first_sn", "First SN + count"),
            ("sequence", "From product lot sequence"),
        ],
        string="Generation Method",
        default="first_sn",
        required=True,
    )
    first_serial_number = fields.Char(string="First Serial Number")
    count_to_assign = fields.Integer(string="Count to Assign", default=0)

    # ------------------------------------------------------------------
    # Compute / onchange
    # ------------------------------------------------------------------
    @api.depends("product_id", "location_id")
    def _compute_untracked_qty(self):
        for wiz in self:
            qty = 0.0
            count = 0
            if wiz.product_id and wiz.location_id:
                quants = wiz._get_untracked_quants()
                qty = sum(quants.mapped("quantity"))
                count = len(quants)
            wiz.untracked_qty = qty
            wiz.untracked_quant_count = count

    @api.onchange("product_id", "location_id")
    def _onchange_refresh_count(self):
        for wiz in self:
            if wiz.untracked_qty and not wiz.count_to_assign:
                wiz.count_to_assign = int(wiz.untracked_qty)

    @api.onchange("generation_method")
    def _onchange_generation_method(self):
        if self.generation_method == "sequence" and self.product_id:
            tmpl = self.product_id.product_tmpl_id
            if not hasattr(tmpl, "lot_sequence_id") or not tmpl.lot_sequence_id:
                raise UserError(_(
                    "Product '%s' has no lot sequence configured. Install/set "
                    "up the Product Lot Sequence module or use another method."
                ) % self.product_id.display_name)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _get_untracked_quants(self):
        """Return quants of self.product_id with no lot in self.location_id (+children), qty > 0."""
        self.ensure_one()
        Location = self.env["stock.location"]
        locations = Location.search([("id", "child_of", self.location_id.id)])
        domain = [
            ("product_id", "=", self.product_id.id),
            ("location_id", "in", locations.ids),
            ("lot_id", "=", False),
            ("quantity", ">", 0),
            ("company_id", "=", self.company_id.id),
        ]
        return self.env["stock.quant"].search(domain)

    @staticmethod
    def _increment_serial(name):
        """Increment the numeric tail of a serial, preserving prefix & zero-padding.

        Mirrors odoo/addons/stock/models/stock_move.py::_generate_serial_numbers.
        """
        caught_initial_number = regex_findall(r"\d+", name)
        if not caught_initial_number:
            raise UserError(_(
                "The first serial number '%s' must contain at least one digit."
            ) % name)
        initial_number = caught_initial_number[-1]
        padding = len(initial_number)
        # split the string in pieces around the trailing number
        splitted = regex_split(r"(\d+)(?!.*\d)", name)
        # splitted = [prefix, number, suffix]
        prefix = splitted[0]
        suffix = splitted[2] if len(splitted) > 2 else ""
        next_number = str(int(initial_number) + 1).zfill(padding)
        return "%s%s%s" % (prefix, next_number, suffix)

    def _collect_serials(self):
        """Produce the list of serial-number strings, validated."""
        self.ensure_one()
        if self.generation_method == "first_sn":
            if not self.first_serial_number:
                raise UserError(_("Enter the first serial number."))
            if self.count_to_assign < 1:
                raise UserError(_("Count to assign must be at least 1."))
            serials = [self.first_serial_number]
            current = self.first_serial_number
            for _i in range(self.count_to_assign - 1):
                current = self._increment_serial(current)
                serials.append(current)
        elif self.generation_method == "sequence":
            tmpl = self.product_id.product_tmpl_id
            seq = getattr(tmpl, "lot_sequence_id", False)
            if not seq:
                raise UserError(_(
                    "Product '%s' has no lot sequence configured."
                ) % self.product_id.display_name)
            if self.count_to_assign < 1:
                raise UserError(_("Count to assign must be at least 1."))
            serials = [seq.next_by_id() for _i in range(self.count_to_assign)]
        else:
            raise UserError(_("Unknown generation method."))

        # dedupe & validate
        if len(set(serials)) != len(serials):
            raise UserError(_("Duplicate serial numbers in the input list."))

        existing = self.env["stock.production.lot"].search([
            ("product_id", "=", self.product_id.id),
            ("name", "in", serials),
            ("company_id", "=", self.company_id.id),
        ])
        if existing:
            raise UserError(_(
                "These serial numbers already exist for product '%s': %s"
            ) % (self.product_id.display_name, ", ".join(existing.mapped("name"))))
        return serials

    # ------------------------------------------------------------------
    # Field-preservation policy for new SN-tracked quants
    # ------------------------------------------------------------------
    # Every field on the source untracked stock.quant falls into one of
    # three buckets:
    #
    # 1. AUTO-DERIVED (do not copy; they auto-resolve on the new quant)
    #    - Framework:        __last_update, id, display_name,
    #                        create_uid, create_date, write_uid, write_date
    #    - Related fields:   company_id (from location_id),
    #                        currency_id (from company_id),
    #                        product_tmpl_id / product_uom_id / categ_id /
    #                        tracking (from product_id),
    #                        brand_id / item_group_id / item_group_type_id
    #                        (from product_tmpl_id),
    #                        removal_date (from lot_id)
    #    - Computes:         on_hand, inventory_quantity,
    #                        value (from qty * standard_price / avg),
    #                        total_cost_rate (from qty * other_cost_rate),
    #                        net_value (from value + total_cost_rate)
    #
    # 2. INTENTIONALLY DIFFERENT (don't copy)
    #    - lot_id            assigned per SN (the whole point of retrofit)
    #    - quantity          always 1 on each new SN quant
    #    - reserved_quantity always 0 on each new SN quant
    #
    # 3. EXPLICITLY COPIED from the source quant
    #    - location_id, owner_id, package_id, in_date
    #    - other_cost_rate   plain stored Float; without this, the new
    #                        quant's total_cost_rate / net_value would
    #                        recompute to 0 and the product's per-unit
    #                        landed cost contribution would vanish.
    # ------------------------------------------------------------------
    def _plan_sn_allocation(self, quants, serials):
        """Walk quants in deterministic order and allocate serials to each quant.

        Returns a list of dicts with every field needed to reconstruct an
        identical SN-tracked quant (bucket 3 above).
        """
        plan = []
        sn_iter = iter(serials)
        # deterministic order: oldest in_date first (FIFO), then id
        quants_sorted = quants.sorted(key=lambda q: (q.in_date or fields.Datetime.now(), q.id))
        for quant in quants_sorted:
            remaining = int(round(quant.quantity))
            if remaining <= 0:
                continue
            for _ in range(remaining):
                try:
                    sn = next(sn_iter)
                except StopIteration:
                    raise UserError(_(
                        "Not enough serial numbers: need %d, got %d."
                    ) % (int(self.untracked_qty), len(serials)))
                plan.append({
                    "sn": sn,
                    "location_id": quant.location_id.id,
                    "partner_id": quant.owner_id.id or False,
                    "package_id": quant.package_id.id or False,
                    "in_date": quant.in_date,
                    "other_cost_rate": quant.other_cost_rate
                        if "other_cost_rate" in quant._fields else 0.0,
                })
        # any leftovers?
        leftover = list(sn_iter)
        if leftover:
            raise UserError(_(
                "Too many serial numbers provided: %d extra."
            ) % len(leftover))
        return plan

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------
    def _check_inputs(self):
        self.ensure_one()
        if self.product_id.tracking != "serial":
            raise UserError(_(
                "Product '%s' is not tracked by unique serial number."
            ) % self.product_id.display_name)
        rounding = self.product_id.uom_id.rounding
        if float_is_zero(self.untracked_qty, precision_rounding=rounding):
            raise UserError(_(
                "No untracked on-hand quantity found for product '%s' in "
                "location '%s'."
            ) % (self.product_id.display_name, self.location_id.display_name))
        # serial-tracked quantities must be whole numbers
        if float_compare(self.untracked_qty, int(self.untracked_qty),
                         precision_rounding=rounding) != 0:
            raise UserError(_(
                "Untracked quantity (%s) is not a whole number; serial "
                "tracking requires integer units. Adjust manually first."
            ) % self.untracked_qty)
        if self.count_to_assign != int(self.untracked_qty):
            raise UserError(_(
                "Count to assign (%d) does not match untracked on-hand "
                "quantity (%d)."
            ) % (self.count_to_assign, int(self.untracked_qty)))

    # ------------------------------------------------------------------
    # Main action
    # ------------------------------------------------------------------
    #
    # NOTE: this wizard deliberately does NOT go through a stock.inventory
    # adjustment. A retrofit is a *metadata-only* change (the physical units
    # are unchanged; only their identifiers are being set). Creating stock
    # moves would also create stock.valuation.layer records with unit_cost
    # and other_cost set to 0 for Case 5 ("Internal transfers or adjustments")
    # in custom_purchase_order_lc, silently erasing the product's
    # other_cost / net_value contribution for the retrofitted units.
    #
    # Instead we split the untracked stock.quant row(s) into one qty=1 quant
    # per serial number, preserving location, owner, package and in_date.
    # No stock.move, no SVL, no account.move -- valuation stays exactly as it
    # was before the retrofit.
    # ------------------------------------------------------------------
    def action_retrofit(self):
        self.ensure_one()
        self._check_inputs()
        quants = self._get_untracked_quants()
        serials = self._collect_serials()

        if len(serials) != int(self.untracked_qty):
            raise UserError(_(
                "Number of serial numbers (%d) does not match untracked "
                "on-hand quantity (%d)."
            ) % (len(serials), int(self.untracked_qty)))

        # Refuse to touch quants that have reservations -- silently splitting
        # them would break outstanding transfers.
        reserved = quants.filtered(lambda q: q.reserved_quantity > 0)
        if reserved:
            raise UserError(_(
                "Some untracked quants for product '%s' have reserved "
                "quantities. Unreserve or cancel the outstanding transfers, "
                "then run the retrofit again."
            ) % self.product_id.display_name)

        plan = self._plan_sn_allocation(quants, serials)

        Lot = self.env["stock.production.lot"].sudo()
        Quant = self.env["stock.quant"].sudo()

        created_lots = Lot.browse()
        created_quants = Quant.browse()
        has_other_cost_rate = "other_cost_rate" in Quant._fields
        try:
            for entry in plan:
                lot = Lot.create({
                    "product_id": self.product_id.id,
                    "name": entry["sn"],
                    "company_id": self.company_id.id,
                })
                created_lots |= lot
                quant_vals = {
                    "product_id": self.product_id.id,
                    "location_id": entry["location_id"],
                    "lot_id": lot.id,
                    "package_id": entry["package_id"] or False,
                    "owner_id": entry["partner_id"] or False,
                    "quantity": 1.0,
                    "reserved_quantity": 0.0,
                    "in_date": entry["in_date"] or fields.Datetime.now(),
                }
                if has_other_cost_rate:
                    quant_vals["other_cost_rate"] = entry.get("other_cost_rate") or 0.0
                quant = Quant.create(quant_vals)
                created_quants |= quant

            # Zero out the original untracked quants. We keep the rows (qty=0)
            # rather than unlinking: Odoo periodically GCs zero-qty /
            # zero-reserved quants, and leaving the history row intact avoids
            # cascading on any external references.
            quants.sudo().write({"quantity": 0.0})
        except Exception:
            # Best-effort rollback. The outer transaction will also roll back,
            # but being explicit keeps the error path clean when called from a
            # shell / server action.
            if created_quants:
                created_quants.sudo().unlink()
            if created_lots:
                created_lots.sudo().unlink()
            raise

        self._log_retrofit([entry["sn"] for entry in plan])

        return {
            "type": "ir.actions.act_window",
            "res_model": "product.product",
            "res_id": self.product_id.id,
            "view_mode": "form",
            "target": "current",
            "name": _("SN Retrofit Complete"),
        }

    def _log_retrofit(self, serial_names):
        """Write an audit message on the product's chatter.

        We don't create a stock.move, so this chatter entry is the trace of
        the retrofit event (who, when, where, which serial numbers).
        """
        self.ensure_one()
        preview = serial_names[:200]
        more = ""
        if len(serial_names) > len(preview):
            more = _(" (and %d more)") % (len(serial_names) - len(preview))
        body = _(
            "<p><b>Serial number retrofit</b></p>"
            "<ul>"
            "<li>Location: %(loc)s</li>"
            "<li>Units retrofitted: %(count)d</li>"
            "<li>Generation method: %(method)s</li>"
            "<li>Serial numbers: %(sns)s%(more)s</li>"
            "</ul>"
            "<p><i>Metadata-only change: no stock move and no valuation "
            "layer were created.</i></p>"
        ) % {
            "loc": self.location_id.display_name,
            "count": len(serial_names),
            "method": dict(self._fields["generation_method"].selection).get(
                self.generation_method, self.generation_method
            ),
            "sns": ", ".join(preview),
            "more": more,
        }
        self.product_id.message_post(
            body=body,
            subject=_("SN retrofit for %s") % self.product_id.display_name,
        )

    @api.constrains("count_to_assign")
    def _check_count_to_assign(self):
        for wiz in self:
            if wiz.count_to_assign < 0:
                raise ValidationError(_("Count to assign cannot be negative."))
