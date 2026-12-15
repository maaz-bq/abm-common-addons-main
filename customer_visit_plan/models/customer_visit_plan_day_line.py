# Copyright 2025 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

import math

from odoo import api, fields, models
from odoo.addons.queue_job.exception import RetryableJobError

GEO_SKIP_CTX = 'bquick_geolocation_skip_job'


class CustomerVisitPlanDayLine(models.Model):
    _name = 'customer.visit.plan.day.line'
    _description = 'Customer Visit Plan Day Line'
    _order = 'plan_day_id, id'

    plan_day_id = fields.Many2one(
        comodel_name='customer.visit.plan.day',
        string='Plan Day',
        required=True,
        ondelete='cascade',
        index=True,
    )
    plan_id = fields.Many2one(
        comodel_name='customer.visit.plan',
        related='plan_day_id.plan_id',
        store=True,
    )
    company_id = fields.Many2one(
        comodel_name='res.company',
        related='plan_day_id.company_id',
        store=True,
    )
    employee_id = fields.Many2one(
        comodel_name='hr.employee',
        related='plan_day_id.employee_id',
        store=True,
    )
    visit_date = fields.Date(
        related='plan_day_id.visit_date',
        store=True,
    )
    plan_state = fields.Selection(
        related='plan_day_id.plan_state',
        string='Plan Status',
        readonly=True,
    )
    partner_id = fields.Many2one(
        comodel_name='res.partner',
        string='Customer',
        required=True,
        ondelete='restrict',
        index=True,
    )
    # Display fields from partner (for list views)
    partner_name = fields.Char(related='partner_id.name', readonly=True)
    partner_company_type = fields.Selection(related='partner_id.company_type', readonly=True)
    partner_contact_address = fields.Char(related='partner_id.contact_address', readonly=True)
    partner_phone = fields.Char(related='partner_id.phone', readonly=True)
    start_time = fields.Float(
        string='Start Time',
        help='Start time (e.g. 9.5 = 09:30).',
    )
    start_latitude = fields.Float(
        string='Start Latitude',
        digits=(16, 7),
    )
    start_longitude = fields.Float(
        string='Start Longitude',
        digits=(16, 7),
    )
    end_time = fields.Float(
        string='End Time',
        help='End time (e.g. 17.5 = 17:30).',
    )
    end_latitude = fields.Float(
        string='End Latitude',
        digits=(16, 7),
    )
    end_longitude = fields.Float(
        string='End Longitude',
        digits=(16, 7),
    )
    state = fields.Selection(
        [
            ('planned', 'Planned'),
            ('in_progress', 'In Progress'),
            ('completed', 'Completed'),
            ('cancelled', 'Cancelled'),
            ('rescheduled', 'Rescheduled'),
            ('out_of_reach', 'Out of Reach'),
            ('no_show', 'No Show'),
        ],
        string='Status',
        default='planned',
        required=True,
    )
    notes = fields.Text(string='Notes')
    start_image = fields.Image(string='Start Image')
    end_image = fields.Image(string='End Image')

    start_address = fields.Text(string='Start Address (geocoded)')
    end_address = fields.Text(string='End Address (geocoded)')
    start_geocode_state = fields.Selection(
        [
            ('pending', 'Pending'),
            ('success', 'Success'),
            ('failed', 'Failed'),
        ],
        string='Start Geocode',
    )
    end_geocode_state = fields.Selection(
        [
            ('pending', 'Pending'),
            ('success', 'Success'),
            ('failed', 'Failed'),
        ],
        string='End Geocode',
    )
    start_geocode_error = fields.Text(string='Start Geocode Error')
    end_geocode_error = fields.Text(string='End Geocode Error')
    start_geocode_last_attempt = fields.Datetime(string='Start Geocode Last Attempt')
    end_geocode_last_attempt = fields.Datetime(string='End Geocode Last Attempt')

    # NOTE: Execution policy is intentionally permissive for now.
    # Client policy will determine locking/edit rules later.

    @api.model
    def create(self, vals):
        vals = dict(vals)
        if not self.env.context.get(GEO_SKIP_CTX):
            vals = self._geocode_prepare_vals(vals)
        records = super().create(vals)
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
        return res

    def _geocode_prepare_vals(self, vals):
        """Mark geocode as pending when coordinates change; clear stale address."""
        vals = dict(vals)
        if any(k in vals for k in ('start_latitude', 'start_longitude')):
            vals['start_geocode_state'] = 'pending'
            vals['start_address'] = False
            vals['start_geocode_error'] = False
        if any(k in vals for k in ('end_latitude', 'end_longitude')):
            vals['end_geocode_state'] = 'pending'
            vals['end_address'] = False
            vals['end_geocode_error'] = False
        return vals

    def _geocode_has_coords(self, latitude, longitude):
        if latitude is False or latitude is None:
            return False
        if longitude is False or longitude is None:
            return False
        return True

    def _enqueue_geocode_jobs(self):
        for line in self:
            if (
                line.start_geocode_state == 'pending'
                and line._geocode_has_coords(line.start_latitude, line.start_longitude)
            ):
                line.with_delay(
                    channel='cvl',
                    eta=10,
                    description='Geocode visit start (line %s)' % line.id,
                )._job_geocode_location('start')
            if (
                line.end_geocode_state == 'pending'
                and line._geocode_has_coords(line.end_latitude, line.end_longitude)
            ):
                line.with_delay(
                    channel='cvl',
                    eta=10,
                    description='Geocode visit end (line %s)' % line.id,
                )._job_geocode_location('end')

    def name_get(self):
        result = []
        for line in self:
            parts = []
            if line.visit_date:
                parts.append(str(line.visit_date))
            if line.employee_id and line.employee_id.name:
                parts.append(line.employee_id.name)
            if line.partner_id and line.partner_id.name:
                parts.append(line.partner_id.name)
            name = ' - '.join(parts) if parts else 'Visit Line'
            result.append((line.id, name))
        return result

    @api.model
    def get_current_location_map_points(self, visit_date, employee_ids=None):
        """Return latest known (end/start) coordinates per employee for a date.

        Used by the reusable map client action in bquick_geolocation.

        :param visit_date: date string (YYYY-MM-DD) or date
        :param employee_ids: optional list of hr.employee ids to filter
        :return: list of dicts: {lat, lon, title, subtitle, record_id}
        """
        if not visit_date:
            return []

        domain = [('visit_date', '=', visit_date)]
        if employee_ids:
            domain.append(('employee_id', 'in', employee_ids))

        # Only lines with at least one coordinate pair.
        domain.append('|')
        domain.append('&')
        domain.append(('end_latitude', '!=', False))
        domain.append(('end_longitude', '!=', False))
        domain.append('&')
        domain.append(('start_latitude', '!=', False))
        domain.append(('start_longitude', '!=', False))

        lines = self.sudo().search(domain)
        if not lines:
            return []

        # Pick latest per employee based on available time (end_time else start_time).
        best = {}
        for line in lines:
            t = line.end_time or line.start_time or 0.0
            emp_id = line.employee_id.id or 0
            prev = best.get(emp_id)
            if not prev or t >= prev['t']:
                if line.end_latitude and line.end_longitude:
                    lat, lon = line.end_latitude, line.end_longitude
                    side = 'End'
                elif line.start_latitude and line.start_longitude:
                    lat, lon = line.start_latitude, line.start_longitude
                    side = 'Start'
                else:
                    continue
                best[emp_id] = {
                    't': t,
                    'lat': lat,
                    'lon': lon,
                    'line': line,
                    'side': side,
                }

        points = []
        for emp_id, info in best.items():
            line = info['line']
            title = line.employee_id.name or 'Employee'
            location = ''
            if info.get('side') == 'End':
                location = (line.end_address or '').strip() or (line.partner_id.name if line.partner_id else '')
            else:
                location = (line.start_address or '').strip() or (line.partner_id.name if line.partner_id else '')
            subtitle = location or ''
            points.append({
                'lat': info['lat'],
                'lon': info['lon'],
                'title': title,
                'subtitle': subtitle,
                'location': location or '',
                'record_id': line.id,
                'employee_id': line.employee_id.id,
            })

        return points

    @api.model
    def get_employee_day_map_points(self, visit_date, employee_id):
        """Return all known points for a single employee on a date.

        For each visit line, use end coordinates if present else start coordinates.
        Returns one marker per visit line that has coordinates.
        """
        if not visit_date or not employee_id:
            return []

        domain = [
            ('visit_date', '=', visit_date),
            ('employee_id', '=', int(employee_id)),
            '|',
            '&',
            ('end_latitude', '!=', False),
            ('end_longitude', '!=', False),
            '&',
            ('start_latitude', '!=', False),
            ('start_longitude', '!=', False),
        ]
        lines = self.sudo().search(domain, order='end_time asc, start_time asc, id asc')
        def _float_time_to_hhmm(val):
            try:
                v = float(val or 0.0)
            except Exception:
                v = 0.0
            if v <= 0:
                return ''
            hours = int(v)
            minutes = int(round((v - hours) * 60.0))
            if minutes >= 60:
                hours += 1
                minutes -= 60
            return '%02d:%02d' % (hours % 24, minutes)

        points = []
        for line in lines:
            if line.end_latitude and line.end_longitude:
                lat, lon = line.end_latitude, line.end_longitude
                side = 'End'
                t = line.end_time or 0.0
            elif line.start_latitude and line.start_longitude:
                lat, lon = line.start_latitude, line.start_longitude
                side = 'Start'
                t = line.start_time or 0.0
            else:
                continue

            time_text = _float_time_to_hhmm(t)
            location = line.partner_id.name if (line.partner_id and line.partner_id.name) else ''
            subtitle_parts = [p for p in [side, time_text, location] if p]
            subtitle = ' - '.join(subtitle_parts)
            points.append({
                'lat': lat,
                'lon': lon,
                'title': line.employee_id.name or 'Employee',
                'subtitle': subtitle,
                'time': time_text,
                'location': location,
                'record_id': line.id,
                'employee_id': line.employee_id.id,
            })
        # Sequence number (1..n) by time order (already ordered by search)
        for idx, p in enumerate(points, start=1):
            p['seq'] = idx
        return points

    @api.model
    def _haversine_km(self, lat1, lon1, lat2, lon2):
        """Great-circle distance in km."""
        r = 6371.0088  # mean earth radius (km)
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        dphi = math.radians(lat2 - lat1)
        dlambda = math.radians(lon2 - lon1)
        a = (math.sin(dphi / 2.0) ** 2) + math.cos(phi1) * math.cos(phi2) * (math.sin(dlambda / 2.0) ** 2)
        c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
        return r * c

    @api.model
    def get_area_current_location_map_points(
        self,
        visit_date,
        address,
        radius_km=None,
        employee_ids=None,
        center_lat=None,
        center_lon=None,
    ):
        """Return current employee points within radius from an address.

        - Forward-geocodes the address using the company configured provider.
        - Reuses get_current_location_map_points for the selected date.

        :return: dict:
          - center: {lat, lon, title}
          - radius_km: float
          - points: list of point dicts (same as get_current_location_map_points + distance_km)
          - error: str|False
        """
        if not visit_date:
            return {'center': False, 'radius_km': 0.0, 'points': [], 'error': 'visit_date is required.'}

        company = self.env.company.sudo()
        r_km = radius_km
        if r_km is False or r_km is None:
            r_km = company.bquick_default_radius_km or 2.0
        try:
            r_km = float(r_km)
        except (TypeError, ValueError):
            r_km = company.bquick_default_radius_km or 2.0
        if r_km <= 0:
            r_km = company.bquick_default_radius_km or 2.0

        if center_lat is not None and center_lon is not None:
            try:
                center_lat = float(center_lat)
                center_lon = float(center_lon)
            except (TypeError, ValueError):
                return {'center': False, 'radius_km': r_km, 'points': [], 'error': 'Invalid center coordinates.'}
            center_title = address
        else:
            geo = self.env['bquick.geolocation'].sudo()
            geo_res = geo.forward_geocode(address, company=company)
            if geo_res.get('error'):
                return {'center': False, 'radius_km': r_km, 'points': [], 'error': geo_res['error']}

            center_lat = geo_res.get('lat')
            center_lon = geo_res.get('lon')
            if center_lat is False or center_lon is False:
                return {'center': False, 'radius_km': r_km, 'points': [], 'error': 'No coordinates for address.'}
            center_title = geo_res.get('display_name') or address

        points = self.get_current_location_map_points(visit_date, employee_ids=employee_ids)
        in_radius = []
        for p in points:
            try:
                d = self._haversine_km(center_lat, center_lon, float(p['lat']), float(p['lon']))
            except Exception:
                continue
            if d <= r_km:
                p2 = dict(p)
                p2['distance_km'] = d
                in_radius.append(p2)

        in_radius.sort(key=lambda x: x.get('distance_km') or 0.0)
        return {
            'center': {
                'lat': center_lat,
                'lon': center_lon,
                'title': center_title,
            },
            'radius_km': r_km,
            'points': in_radius,
            'error': False,
        }

    def _job_geocode_location(self, location_type):
        """Background job: reverse-geocode start or end coordinates."""
        self.ensure_one()
        if location_type not in ('start', 'end'):
            return

        geo = self.env['bquick.geolocation'].sudo()
        company = self.company_id.sudo() or self.env.company.sudo()
        if location_type == 'start':
            lat, lon = self.start_latitude, self.start_longitude
            prefix = 'start'
        else:
            lat, lon = self.end_latitude, self.end_longitude
            prefix = 'end'

        if not self._geocode_has_coords(lat, lon):
            return

        result = geo.reverse_geocode(lat, lon, company=company)
        now = fields.Datetime.now()
        err = result.get('error') or ''
        address_text = (result.get('display_name') or '').strip()

        if address_text:
            vals = {
                '%s_address' % prefix: address_text,
                '%s_geocode_state' % prefix: 'success',
                '%s_geocode_error' % prefix: False,
                '%s_geocode_last_attempt' % prefix: now,
            }
            self.sudo().with_context(**{GEO_SKIP_CTX: True}).write(vals)
            return

        if self._geocode_error_should_retry(err):
            raise RetryableJobError(err or 'Reverse geocoding failed', seconds=300)

        vals = {
            '%s_geocode_state' % prefix: 'failed',
            '%s_geocode_error' % prefix: err or 'Reverse geocoding failed',
            '%s_geocode_last_attempt' % prefix: now,
        }
        self.sudo().with_context(**{GEO_SKIP_CTX: True}).write(vals)

    def _geocode_error_should_retry(self, error_message):
        if not error_message:
            return False
        low = error_message.lower()
        if 'timeout' in low:
            return True
        if '429' in error_message or 'rate limit' in low:
            return True
        if 'http 5' in low or '500' in error_message or '502' in error_message:
            return True
        if 'connection' in low or 'temporary' in low:
            return True
        return False

    @api.model
    def cron_enqueue_missing_addresses(self):
        """Nightly cron: enqueue reverse-geocoding for missing addresses.

        This cron only enqueues jobs. Actual HTTP calls happen in queue_job
        workers, keeping the cron fast and non-blocking.
        """
        param = self.env['ir.config_parameter'].sudo()
        try:
            batch_limit = int(param.get_param('customer_visit_plan.geocode_cron_batch_limit') or 500)
        except Exception:
            batch_limit = 500
        batch_limit = max(1, min(batch_limit, 5000))

        lines = self.sudo().search(
            [
                '|',
                '&',
                ('start_latitude', '!=', False),
                ('start_longitude', '!=', False),
                '|',
                ('start_address', '=', False),
                ('start_geocode_state', 'in', [False, 'pending', 'failed']),
                '&',
                ('end_latitude', '!=', False),
                ('end_longitude', '!=', False),
                '|',
                ('end_address', '=', False),
                ('end_geocode_state', 'in', [False, 'pending', 'failed']),
            ],
            limit=batch_limit,
            order='id asc',
        )
        if not lines:
            return True

        # Ensure status is pending for missing addresses, then enqueue.
        for line in lines:
            vals = {}
            if (
                line._geocode_has_coords(line.start_latitude, line.start_longitude)
                and not line.start_address
                and line.start_geocode_state != 'pending'
            ):
                vals['start_geocode_state'] = 'pending'
                vals['start_geocode_error'] = False
            if (
                line._geocode_has_coords(line.end_latitude, line.end_longitude)
                and not line.end_address
                and line.end_geocode_state != 'pending'
            ):
                vals['end_geocode_state'] = 'pending'
                vals['end_geocode_error'] = False
            if vals:
                line.sudo().with_context(**{GEO_SKIP_CTX: True}).write(vals)

        lines._enqueue_geocode_jobs()
        return True
