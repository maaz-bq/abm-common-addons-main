# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError

GEO_SKIP_CTX = "route_management_geolocation_skip_job"

try:
    from odoo.addons.queue_job.exception import RetryableJobError
except ImportError:
    RetryableJobError = None


class RouteScheduleVisit(models.Model):
    _name = "route.schedule.visit"
    _description = "Route Schedule Customer Visit"
    _order = "schedule_date, sequence, id"

    schedule_line_id = fields.Many2one(
        "route.schedule.line",
        string="Schedule Line",
        required=True,
        ondelete="cascade",
        index=True,
    )
    schedule_id = fields.Many2one(
        "route.schedule",
        related="schedule_line_id.schedule_id",
        store=True,
        index=True,
    )
    schedule_date = fields.Date(
        related="schedule_line_id.schedule_date",
        store=True,
        index=True,
    )
    employee_id = fields.Many2one(
        "hr.employee",
        related="schedule_line_id.employee_id",
        store=True,
        index=True,
    )
    route_id = fields.Many2one(
        "route.route",
        related="schedule_line_id.route_id",
        store=True,
        index=True,
    )
    route_point_id = fields.Many2one(
        "route.point",
        string="Route Point",
        ondelete="set null",
        index=True,
    )
    sequence = fields.Integer(string="Sequence", default=10, index=True)
    partner_id = fields.Many2one(
        "res.partner",
        string="Customer",
        required=True,
        ondelete="restrict",
        index=True,
    )
    partner_code = fields.Char(
        related="partner_id.partner_code",
        readonly=True,
    )
    partner_phone = fields.Char(
        related="partner_id.phone",
        readonly=True,
    )
    mobile_customer_type = fields.Selection(
        related="partner_id.mobile_customer_type",
        string="Type",
        readonly=True,
    )
    expected_latitude = fields.Float(
        string="Expected Latitude",
        related="route_point_id.customer_latitude",
        digits=(16, 7),
        readonly=True,
    )
    expected_longitude = fields.Float(
        string="Expected Longitude",
        related="route_point_id.customer_longitude",
        digits=(16, 7),
        readonly=True,
    )
    company_id = fields.Many2one(
        related="schedule_id.company_id",
        store=True,
        readonly=True,
    )
    currency_id = fields.Many2one(
        related="company_id.currency_id",
        readonly=True,
    )
    sale_order_amount = fields.Monetary(
        string="Sale Order Amount",
        currency_field="currency_id",
        default=0.0,
    )
    customer_payment_amount = fields.Monetary(
        string="Customer Payment Amount",
        currency_field="currency_id",
        default=0.0,
    )
    schedule_state = fields.Selection(
        related="schedule_id.state",
        string="Schedule Status",
        readonly=True,
    )
    start_time = fields.Float(
        string="Start Time",
        help="Start time (e.g. 9.5 = 09:30).",
    )
    start_latitude = fields.Float(string="Start Latitude", digits=(16, 7))
    start_longitude = fields.Float(string="Start Longitude", digits=(16, 7))
    end_time = fields.Float(
        string="End Time",
        help="End time (e.g. 17.5 = 17:30).",
    )
    end_latitude = fields.Float(string="End Latitude", digits=(16, 7))
    end_longitude = fields.Float(string="End Longitude", digits=(16, 7))
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("planned", "Planned"),
            ("in_progress", "In Progress"),
            ("completed", "Completed"),
            ("cancelled", "Cancelled"),
            ("rescheduled", "Rescheduled"),
            ("out_of_reach", "Out of Reach"),
            ("no_show", "No Show"),
        ],
        string="Status",
        default="draft",
        required=True,
        index=True,
    )
    notes = fields.Text(string="Notes")
    start_image = fields.Image(string="Start Image")
    end_image = fields.Image(string="End Image")
    start_address = fields.Text(string="Start Address (geocoded)")
    end_address = fields.Text(string="End Address (geocoded)")
    start_geocode_state = fields.Selection(
        [
            ("pending", "Pending"),
            ("success", "Success"),
            ("failed", "Failed"),
        ],
        string="Start Geocode",
    )
    end_geocode_state = fields.Selection(
        [
            ("pending", "Pending"),
            ("success", "Success"),
            ("failed", "Failed"),
        ],
        string="End Geocode",
    )
    start_geocode_error = fields.Text(string="Start Geocode Error")
    end_geocode_error = fields.Text(string="End Geocode Error")
    start_geocode_last_attempt = fields.Datetime(string="Start Geocode Last Attempt")
    end_geocode_last_attempt = fields.Datetime(string="End Geocode Last Attempt")
    is_adhoc_visit = fields.Boolean(
        string="Adhoc Visit",
        default=False,
        index=True,
        readonly=True,
    )
    is_new_customer_visit = fields.Boolean(
        string="New Customer Visit",
        default=False,
        index=True,
        readonly=True,
    )
    is_out_of_route_visit = fields.Boolean(
        string="Out of Route Visit",
        compute="_compute_is_out_of_route_visit",
        store=True,
        readonly=True,
    )

    @api.model_create_multi
    def create(self, vals_list):
        prepared = []
        for vals in vals_list:
            vals = dict(vals)
            if not self.env.context.get(GEO_SKIP_CTX):
                vals = self._geocode_prepare_vals(vals)
            prepared.append(vals)
        records = super().create(prepared)
        if not self.env.context.get(GEO_SKIP_CTX):
            records._enqueue_geocode_jobs()
        return records

    def write(self, vals):
        vals = dict(vals)
        if not self.env.context.get(GEO_SKIP_CTX):
            vals = self._geocode_prepare_vals(vals)
        res = super().write(vals)
        if not self.env.context.get(GEO_SKIP_CTX):
            self._enqueue_geocode_jobs()
        if vals.get("state") == "completed":
            self._route_add_queue_on_complete()
        return res

    @api.depends(
        "is_adhoc_visit",
        "route_id",
        "route_id.point_ids",
        "route_id.point_ids.partner_id",
        "partner_id",
    )
    def _compute_is_out_of_route_visit(self):
        for visit in self:
            if not visit.is_adhoc_visit or not visit.route_id or not visit.partner_id:
                visit.is_out_of_route_visit = False
                continue
            on_route = visit.route_id.point_ids.mapped("partner_id")
            visit.is_out_of_route_visit = visit.partner_id not in on_route

    def _route_add_queue_on_complete(self):
        terminal = {"pending", "skipped", "added"}
        for visit in self.filtered("is_new_customer_visit"):
            partner = visit.partner_id
            if not partner or partner.route_add_state in terminal:
                continue
            if not visit.route_id:
                continue
            partner.write({
                "route_add_state": "pending",
                "route_add_proposed_route_id": visit.route_id.id,
                "route_add_source_visit_id": visit.id,
            })

    def _geocode_prepare_vals(self, vals):
        vals = dict(vals)
        if any(k in vals for k in ("start_latitude", "start_longitude")):
            vals["start_geocode_state"] = "pending"
            vals["start_address"] = False
            vals["start_geocode_error"] = False
        if any(k in vals for k in ("end_latitude", "end_longitude")):
            vals["end_geocode_state"] = "pending"
            vals["end_address"] = False
            vals["end_geocode_error"] = False
        return vals

    def _geocode_has_coords(self, latitude, longitude):
        if latitude is False or latitude is None:
            return False
        if longitude is False or longitude is None:
            return False
        return True

    def _enqueue_geocode_jobs(self):
        if not hasattr(self, "with_delay"):
            return
        for visit in self:
            if (
                visit.start_geocode_state == "pending"
                and visit._geocode_has_coords(
                    visit.start_latitude, visit.start_longitude
                )
            ):
                visit.with_delay(
                    channel="cvl",
                    eta=10,
                    description="Geocode route visit start (visit %s)" % visit.id,
                )._job_geocode_location("start")
            if (
                visit.end_geocode_state == "pending"
                and visit._geocode_has_coords(visit.end_latitude, visit.end_longitude)
            ):
                visit.with_delay(
                    channel="cvl",
                    eta=10,
                    description="Geocode route visit end (visit %s)" % visit.id,
                )._job_geocode_location("end")

    def _job_geocode_location(self, location_type):
        self.ensure_one()
        if location_type not in ("start", "end"):
            return
        if "bquick.geolocation" not in self.env:
            return

        geo = self.env["bquick.geolocation"].sudo()
        company = self.company_id.sudo() or self.env.company.sudo()
        if location_type == "start":
            lat, lon = self.start_latitude, self.start_longitude
            prefix = "start"
        else:
            lat, lon = self.end_latitude, self.end_longitude
            prefix = "end"

        if not self._geocode_has_coords(lat, lon):
            return

        result = geo.reverse_geocode(lat, lon, company=company)
        now = fields.Datetime.now()
        err = result.get("error") or ""
        address_text = (result.get("display_name") or "").strip()

        if address_text:
            vals = {
                "%s_address" % prefix: address_text,
                "%s_geocode_state" % prefix: "success",
                "%s_geocode_error" % prefix: False,
                "%s_geocode_last_attempt" % prefix: now,
            }
            self.sudo().with_context(**{GEO_SKIP_CTX: True}).write(vals)
            return

        if self._geocode_error_should_retry(err):
            if RetryableJobError:
                raise RetryableJobError(
                    err or "Reverse geocoding failed", seconds=300
                )
            return

        vals = {
            "%s_geocode_state" % prefix: "failed",
            "%s_geocode_error" % prefix: err or "Reverse geocoding failed",
            "%s_geocode_last_attempt" % prefix: now,
        }
        self.sudo().with_context(**{GEO_SKIP_CTX: True}).write(vals)

    def _geocode_error_should_retry(self, error_message):
        if not error_message:
            return False
        low = error_message.lower()
        if "timeout" in low:
            return True
        if "429" in error_message or "rate limit" in low:
            return True
        if "http 5" in low or "500" in error_message or "502" in error_message:
            return True
        if "connection" in low or "temporary" in low:
            return True
        return False

    def name_get(self):
        result = []
        for visit in self:
            parts = []
            if visit.schedule_date:
                parts.append(str(visit.schedule_date))
            if visit.partner_id:
                parts.append(visit.partner_id.display_name)
            result.append((visit.id, " - ".join(parts) if parts else _("Visit")))
        return result

    @api.model
    def _next_adhoc_sequence(self, line):
        visits = line.visit_ids.sorted(key=lambda v: (v.sequence, v.id))
        seq = 10
        for v in visits:
            v.sequence = seq
            seq += 10
        
        anchor = visits.filtered(lambda v: v.state in ('in_progress', 'completed'))
        if anchor:
            return anchor[-1].sequence + 5
        return 5

    @api.model
    def create_adhoc_visit(self, line, partner, **vals):
        self.env.cr.execute("SELECT id FROM route_schedule_line WHERE id = %s FOR UPDATE", (line.id,))
        seq = self._next_adhoc_sequence(line)
        is_new = partner._route_management_is_new_mobile_customer()
        visit_vals = {
            "schedule_line_id": line.id,
            "partner_id": partner.id,
            "sequence": seq,
            "state": "planned",
            "is_adhoc_visit": True,
            "is_new_customer_visit": is_new,
        }
        visit_vals.update(vals)
        return self.create(visit_vals)
