# -*- coding: utf-8 -*-
"""Shared fixtures for the ``sales_designation`` test suite.

The base class spins up a complete sales-zone hierarchy

    Country -> Cluster -> Division -> Region -> Area -> Territory

together with one ``hr.job`` per sales designation (GM, AGM, DSM, RSM,
ASM, SO) and one ``hr.employee`` holding each of those jobs. An extra
"intern" employee with no sales designation is also created so that
ValidationError tests have a clean negative case to push at the zone
records.

A unique random suffix is appended to every name so the suite is safe
to run on databases that already contain demo data with overlapping
labels (the upstream ``sales_zone`` module enforces a per-parent
unique-name constraint via ``helper.validator.check_duplicate_value``).
"""
import uuid

from odoo.tests.common import SavepointCase


class SalesDesignationCommon(SavepointCase):
    """Build a self-contained sales hierarchy plus designated employees.

    Subclasses get the following attributes in ``cls``:

    * Models       : ``Job``, ``Employee``, ``Country``, ``Cluster``,
                     ``Division``, ``Region``, ``Area``, ``Territory``,
                     ``Assignment``
    * Country      : ``cls.country``
    * Jobs         : ``cls.job_gm``, ``cls.job_agm``, ``cls.job_dsm``,
                     ``cls.job_rsm``, ``cls.job_asm``, ``cls.job_so``,
                     ``cls.job_other``
    * Employees    : ``cls.emp_gm``, ``cls.emp_agm``, ``cls.emp_dsm``,
                     ``cls.emp_rsm``, ``cls.emp_asm``, ``cls.emp_so``,
                     ``cls.emp_other``
    * Zones        : ``cls.cluster``, ``cls.division``, ``cls.region``,
                     ``cls.area``, ``cls.territory``
    """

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
        cls.Assignment = cls.env["sales.designation.assignment"]

        cls.suffix = uuid.uuid4().hex[:8].upper()

        cls.country = cls._pick_country()

        cls.job_gm = cls._make_job("GM", "gm")
        cls.job_agm = cls._make_job("AGM", "agm")
        cls.job_dsm = cls._make_job("DSM", "dsm")
        cls.job_rsm = cls._make_job("RSM", "rsm")
        cls.job_asm = cls._make_job("ASM", "asm")
        cls.job_so = cls._make_job("SO", "so")
        cls.job_other = cls.Job.create({
            "name": "Intern %s" % cls.suffix,
        })

        cls.emp_gm = cls._make_employee("GM", cls.job_gm)
        cls.emp_agm = cls._make_employee("AGM", cls.job_agm)
        cls.emp_dsm = cls._make_employee("DSM", cls.job_dsm)
        cls.emp_rsm = cls._make_employee("RSM", cls.job_rsm)
        cls.emp_asm = cls._make_employee("ASM", cls.job_asm)
        cls.emp_so = cls._make_employee("SO", cls.job_so)
        cls.emp_other = cls._make_employee("OTH", cls.job_other)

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
        cls.territory = cls.Territory.create({
            "name": "Territory %s" % cls.suffix,
            "country_id": cls.country.id,
            "sale_cluster_id": cls.cluster.id,
            "sale_division_id": cls.division.id,
            "sale_region_id": cls.region.id,
            "sale_area_id": cls.area.id,
        })

    @classmethod
    def _pick_country(cls):
        """Return a country we can safely write a GM onto.

        We avoid ``base.us`` / other heavily customised demo countries
        and look for a country with no GM yet; otherwise we just take
        the first one. The country itself is *not* mutated here -
        individual tests will set / clear ``gm_employee_id`` as
        needed and rely on the ``SavepointCase`` rollback for cleanup.
        """
        country = cls.env["res.country"].search(
            [("gm_employee_id", "=", False)], limit=1,
        )
        if not country:
            country = cls.env["res.country"].search([], limit=1)
        return country

    @classmethod
    def _make_job(cls, role_label, role_key):
        return cls.Job.create({
            "name": "%s %s" % (role_label, cls.suffix),
        })

    @classmethod
    def _make_employee(cls, role_label, job):
        return cls.Employee.create({
            "name": "%s Employee %s" % (role_label, cls.suffix),
            "job_id": job.id,
        })

    def _open_assignments(self, zone):
        """Return all currently-open assignment rows for ``zone``."""
        return self.Assignment.sudo().search([
            ("zone_model", "=", zone._name),
            ("zone_res_id", "=", zone.id),
            ("date_to", "=", False),
        ])

    def _all_assignments(self, zone):
        return self.Assignment.sudo().search([
            ("zone_model", "=", zone._name),
            ("zone_res_id", "=", zone.id),
        ])
