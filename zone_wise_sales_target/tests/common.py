# -*- coding: utf-8 -*-
"""Shared fixtures for the ``zone_wise_sales_target`` test suite.

Builds a self-contained sales-zone hierarchy (Cluster -> Division ->
Region -> Area -> Territory) plus a Sales Officer and a customer
partner attached to one of the territories. Subclasses then exercise
``sales.zone.target`` workflow, ``_recompute_achievement`` SQL, the
parent-zone mixin and the dashboard wizard.

Random suffixes keep the suite safe on databases that already contain
demo data with overlapping labels.
"""
import uuid
from datetime import date, timedelta

from odoo.tests.common import SavepointCase


class ZoneWiseSalesTargetCommon(SavepointCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Job = cls.env["hr.job"]
        cls.Employee = cls.env["hr.employee"]
        cls.Country = cls.env["res.country"]
        cls.Cluster = cls.env["sale.cluster"]
        cls.Division = cls.env["sale.division"]
        cls.Region = cls.env["sale.region"]
        cls.Area = cls.env["sale.area"]
        cls.Territory = cls.env["sale.territory"]
        cls.Partner = cls.env["res.partner"]
        cls.Move = cls.env["account.move"]
        cls.Payment = cls.env["account.payment"]
        cls.Target = cls.env["sales.zone.target"]
        cls.Line = cls.env["sales.zone.target.line"]
        cls.Wizard = cls.env["sales.zone.achievement.dashboard.wizard"]

        cls.suffix = uuid.uuid4().hex[:8].upper()

        cls.country = cls._pick_country()
        cls.job_so = cls.Job.create({"name": "SO %s" % cls.suffix})
        cls.emp_so = cls.Employee.create({
            "name": "SO Employee %s" % cls.suffix,
            "job_id": cls.job_so.id,
        })

        cls.cluster = cls.Cluster.create({
            "name": "Cluster %s" % cls.suffix,
            "country_id": cls.country.id,
        })
        cls.division = cls.Division.create({
            "name": "Division %s" % cls.suffix,
            "country_id": cls.country.id,
            "sale_cluster_id": cls.cluster.id,
        })
        cls.region = cls.Region.create({
            "name": "Region %s" % cls.suffix,
            "country_id": cls.country.id,
            "sale_cluster_id": cls.cluster.id,
            "sale_division_id": cls.division.id,
        })
        cls.area = cls.Area.create({
            "name": "Area %s" % cls.suffix,
            "country_id": cls.country.id,
            "sale_cluster_id": cls.cluster.id,
            "sale_division_id": cls.division.id,
            "sale_region_id": cls.region.id,
        })
        # Two territories, one with an SO assigned and one without.
        cls.territory_a = cls.Territory.create({
            "name": "Territory A %s" % cls.suffix,
            "country_id": cls.country.id,
            "sale_cluster_id": cls.cluster.id,
            "sale_division_id": cls.division.id,
            "sale_region_id": cls.region.id,
            "sale_area_id": cls.area.id,
            "so_employee_id": cls.emp_so.id,
        })
        cls.territory_b = cls.Territory.create({
            "name": "Territory B %s" % cls.suffix,
            "country_id": cls.country.id,
            "sale_cluster_id": cls.cluster.id,
            "sale_division_id": cls.division.id,
            "sale_region_id": cls.region.id,
            "sale_area_id": cls.area.id,
        })

        # ``res.partner.sale_*`` fields are independent Many2one columns in
        # the ``sales_zone`` module, not related/computed off of
        # ``sale_territory_id``. We must populate the whole ancestor chain
        # explicitly so the dashboard SQL (which groups by
        # ``rp.sale_area_id`` etc.) sees these partners at every level.
        cls.partner_a = cls.Partner.create({
            "name": "Customer A %s" % cls.suffix,
            "customer_rank": 1,
            "sale_cluster_id":  cls.cluster.id,
            "sale_division_id": cls.division.id,
            "sale_region_id":   cls.region.id,
            "sale_area_id":     cls.area.id,
            "sale_territory_id": cls.territory_a.id,
        })
        cls.partner_b = cls.Partner.create({
            "name": "Customer B %s" % cls.suffix,
            "customer_rank": 1,
            "sale_cluster_id":  cls.cluster.id,
            "sale_division_id": cls.division.id,
            "sale_region_id":   cls.region.id,
            "sale_area_id":     cls.area.id,
            "sale_territory_id": cls.territory_b.id,
        })

        # Fixed period to avoid "today" drift.
        cls.date_start = date(2026, 5, 1)
        cls.date_end = date(2026, 5, 31)
        cls.in_period = date(2026, 5, 15)
        cls.before_period = date(2026, 4, 30)
        cls.after_period = date(2026, 6, 1)

    # ----- helpers ----------------------------------------------------------

    @classmethod
    def _pick_country(cls):
        return cls.env["res.country"].search([], limit=1)

    @classmethod
    def _make_target(cls, target_type="sales",
                     date_start=None, date_end=None):
        return cls.Target.create({
            "target_type": target_type,
            "date_start": date_start or cls.date_start,
            "date_end":   date_end or cls.date_end,
        })

    @classmethod
    def _make_line(cls, target, territory, amount=10000.0):
        return cls.Line.create({
            "target_id": target.id,
            "leaf_zone_id": territory.id,
            "target_amount": amount,
        })

    @classmethod
    def _make_invoice(cls, partner, amount, invoice_date, post=True,
                      move_type="out_invoice"):
        """Create a minimal posted out_invoice (or out_refund) row for
        ``partner`` with ``amount`` total on ``invoice_date``.

        The achievement SQL only reads ``account_move.amount_total`` /
        ``invoice_date`` / ``state`` / ``type`` / ``partner_id``; it never
        touches ``account_move_line``. We therefore create the move WITHOUT
        any ``invoice_line_ids`` (which on this DB requires UI ``onchange``
        to populate ``account_id`` on lines and trips the
        ``account_move_line_check_accountable_required_fields`` constraint)
        and promote it to ``posted`` plus stamp ``amount_total`` via raw SQL.
        """
        move = cls.Move.create({
            "type": move_type,
            "partner_id": partner.id,
            "invoice_date": invoice_date,
        })
        if post:
            cls.env.cr.execute(
                """
                UPDATE account_move
                   SET state = 'posted',
                       amount_total = %s,
                       amount_total_signed = %s,
                       amount_untaxed = %s,
                       amount_untaxed_signed = %s,
                       amount_residual = %s,
                       amount_residual_signed = %s,
                       date = %s
                 WHERE id = %s
                """,
                (amount, amount, amount, amount, amount, amount,
                 invoice_date, move.id),
            )
            cls.Move.invalidate_cache()
        return move

    @classmethod
    def _make_payment(cls, partner, amount, payment_date, post=True,
                      payment_type="inbound", partner_type="customer"):
        """Create a minimal posted ``account.payment`` row.

        On this DB ``custom_multi_invoice_payment.create()`` invokes
        ``set_journal_account()`` which mandates ``credit_account`` on the
        customer (raising ``UserError`` otherwise). That entire custom block
        is gated by ``if not context.get('active_id'):`` so we pass an
        ``active_id`` in context to bypass it. The achievement SQL only
        reads ``state`` / ``payment_type`` / ``partner_type`` /
        ``payment_date`` / ``amount`` / ``partner_id``, so promoting state
        to ``posted`` via SQL is sufficient.
        """
        journal = cls.env["account.journal"].search([
            ("type", "in", ("cash", "bank")),
        ], limit=1)
        if not journal:
            journal = cls.env["account.journal"].create({
                "name": "ZWST Test Bank %s" % cls.suffix,
                "type": "bank",
                "code": "ZWBT",
            })
        payment_method = cls.env.ref(
            "account.account_payment_method_manual_in"
            if payment_type == "inbound"
            else "account.account_payment_method_manual_out"
        )
        payment = cls.Payment.with_context(active_id=1).create({
            "partner_id": partner.id,
            "partner_type": partner_type,
            "payment_type": payment_type,
            "amount": amount,
            "payment_date": payment_date,
            "journal_id": journal.id,
            "payment_method_id": payment_method.id,
        })
        if post:
            cls.env.cr.execute(
                "UPDATE account_payment SET state = 'posted' WHERE id = %s",
                (payment.id,),
            )
            cls.Payment.invalidate_cache()
        return payment
