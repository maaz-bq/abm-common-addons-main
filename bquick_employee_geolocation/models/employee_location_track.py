# -*- coding: utf-8 -*-
import logging
from datetime import datetime, time

from haversine import Unit, haversine

from odoo import _, api, fields, models
from odoo.addons.queue_job.exception import FailedJobError, RetryableJobError

_logger = logging.getLogger(__name__)


class BquickEmployeeLocationTrack(models.Model):
    _name = 'bquick.employee.location.track'
    _description = 'Employee Location Track'
    _order = 'record_time desc, id desc'

    employee_id = fields.Many2one('hr.employee', required=True, index=True, ondelete='cascade')
    partner_id = fields.Many2one('res.partner', index=True, ondelete='set null')
    department_id = fields.Many2one('hr.department', index=True, ondelete='set null')
    company_id = fields.Many2one(
        'res.company', required=True, index=True, default=lambda self: self.env.company, ondelete='cascade'
    )

    record_time = fields.Datetime(required=True, index=True, help='Timestamp of the location sample (UTC).')
    received_at = fields.Datetime(default=fields.Datetime.now, required=True, index=True)

    latitude = fields.Float(required=True, digits=(16, 7))
    longitude = fields.Float(required=True, digits=(16, 7))
    accuracy_m = fields.Float(digits=(16, 2))

    location_text = fields.Char()
    geocode_state = fields.Selection(
        [
            ('pending', 'Pending'),
            ('success', 'Success'),
            ('failed', 'Failed'),
        ],
        string='Geocode',
        index=True,
    )
    geocode_error = fields.Char(string='Geocode Error')
    geocode_last_attempt = fields.Datetime(string='Geocode Last Attempt')
    notes = fields.Char()
    source = fields.Selection(
        [
            ('interval', 'Interval'),
            ('action', 'App Action'),
            ('manual', 'Manual'),
            ('unknown', 'Unknown'),
        ],
        default='unknown',
        index=True,
    )

    def name_get(self):
        result = []
        for rec in self:
            emp = (rec.employee_id.name or '').strip() if rec.employee_id else ''
            when = ''
            if rec.record_time:
                when = fields.Datetime.to_string(rec.record_time)
                if len(when) >= 16:
                    when = when[:16]
            loc = (rec.location_text or '').strip()
            if len(loc) > 48:
                loc = loc[:45] + '…'
            parts = [p for p in (emp, when) if p]
            title = ' · '.join(parts) if parts else _('Location sample')
            if loc:
                title = '%s · %s' % (title, loc)
            result.append((rec.id, title))
        return result

    @api.model
    def _parse_dt_utc(self, value):
        """Parse ISO-like string to UTC-naive datetime for Odoo.

        Supported:
        - YYYY-mm-ddTHH:MM:SS
        - YYYY-mm-dd HH:MM:SS
        - with trailing 'Z'
        """
        if not value:
            return False
        if isinstance(value, datetime):
            return value
        s = str(value).strip()
        if s.endswith('Z'):
            s = s[:-1]
        s = s.replace('T', ' ')
        # Drop timezone offsets if present (best-effort)
        if '+' in s:
            s = s.split('+', 1)[0].strip()
        # for "-06:00" we cannot safely split by "-" because of date; only handle " HH:MM:SS-.."
        if len(s) > 19 and (s[19] == '-' or s[19] == '+'):
            s = s[:19]
        # Drop fractional seconds
        if '.' in s:
            s = s.split('.', 1)[0]
        for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'):
            try:
                return datetime.strptime(s, fmt)
            except Exception:
                continue
        return False

    @api.model
    def _haversine_distance_m(self, lat1, lon1, lat2, lon2):
        """Great-circle distance in meters (WGS84, haversine library)."""
        return haversine((lat1, lon1), (lat2, lon2), unit=Unit.METERS)

    @api.model
    def _get_same_location_radius_m(self, company):
        try:
            radius = float(company.bquick_location_track_same_radius_m)
        except (TypeError, ValueError):
            radius = 0.0
        return radius if radius > 0 else 0.0

    @api.model
    def _is_same_location_as_reference(self, company, ref_lat, ref_lon, lat, lon):
        """True if (lat, lon) is within the company same-location radius of the reference point."""
        radius_m = self._get_same_location_radius_m(company)
        if not radius_m:
            return False
        distance_m = self._haversine_distance_m(ref_lat, ref_lon, lat, lon)
        return distance_m <= radius_m

    @api.model
    def _float_time_to_hhmm(self, value):
        try:
            v = float(value)
        except Exception:
            return ''
        hours = int(v)
        minutes = int(round((v - hours) * 60.0))
        if minutes >= 60:
            hours += 1
            minutes -= 60
        return f'{hours:02d}:{minutes:02d}'

    @api.model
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
    def _reverse_geocode_for_company(self, latitude, longitude, company=None):
        company = (company or self.env.company).sudo()
        return self.env['bquick.geolocation'].sudo().reverse_geocode(
            latitude, longitude, company=company
        )

    @api.model
    def _location_text_from_geocode(self, geo_res):
        if not geo_res or geo_res.get('error'):
            return ''
        return (geo_res.get('display_name') or '').strip()

    @api.model
    def create_partner_movement_batch(self, employee_id, company_id, items, require_track_enabled=True):
        """Create track rows immediately (geocode pending).

        Skips samples within the company ``bquick_location_track_same_radius_m`` of the
        employee's latest track (or the last created point in this batch).

        ``items``: list of dicts — latitude, longitude, notes, source, accuracy_m (optional),
        record_time (optional ISO string).

        ``require_track_enabled``: when True (legacy / v3), refuse if
        ``hr.employee.is_track_location`` is off. Team v4 passes False — if the app
        sends points, store them regardless of that flag.

        Returns dict: ``track_ids``, ``created``, ``skipped``, ``skipped_items``.
        """
        Employee = self.env['hr.employee'].sudo().browse(int(employee_id))
        if not Employee.exists():
            return {
                'track_ids': [],
                'created': 0,
                'skipped': 0,
                'skipped_items': [],
                'location_tracking_disabled': False,
            }

        if require_track_enabled and not Employee.is_track_location:
            return {
                'track_ids': [],
                'created': 0,
                'skipped': 0,
                'skipped_items': [],
                'location_tracking_disabled': True,
            }

        company_id = int(company_id)
        Company = self.env['res.company'].sudo().browse(company_id)
        partner_id = Employee.user_partner_id.id
        department_id = Employee.department_id.id
        valid_sources = {s[0] for s in self._fields['source'].selection}
        track_ids = []
        skipped_items = []

        ref_lat = ref_lon = False
        latest_track = self.sudo().search(
            [
                ('employee_id', '=', Employee.id),
                ('company_id', '=', company_id),
            ],
            order='record_time desc, id desc',
            limit=1,
        )
        if latest_track:
            ref_lat = latest_track.latitude
            ref_lon = latest_track.longitude

        for item in items or []:
            if not isinstance(item, dict):
                continue
            try:
                lat_f = float(item.get('latitude'))
                lon_f = float(item.get('longitude'))
            except (TypeError, ValueError):
                continue

            if ref_lat is not False and self._is_same_location_as_reference(
                Company, ref_lat, ref_lon, lat_f, lon_f
            ):
                distance_m = self._haversine_distance_m(ref_lat, ref_lon, lat_f, lon_f)
                skipped_items.append({
                    'latitude': lat_f,
                    'longitude': lon_f,
                    'reason': 'same_location',
                    'distance_m': round(distance_m, 2),
                    'radius_m': self._get_same_location_radius_m(Company),
                })
                continue

            record_dt = self._parse_dt_utc(item.get('record_time')) or fields.Datetime.now()
            notes = (item.get('notes') or '') or ''
            source = item.get('source') or 'unknown'
            if source not in valid_sources:
                source = 'unknown'

            accuracy = item.get('accuracy_m')
            try:
                accuracy = float(accuracy) if accuracy not in (None, False, '') else False
            except (TypeError, ValueError):
                accuracy = False

            rec = self.sudo().create({
                'employee_id': Employee.id,
                'partner_id': partner_id or False,
                'department_id': department_id or False,
                'company_id': company_id,
                'record_time': record_dt,
                'latitude': lat_f,
                'longitude': lon_f,
                'accuracy_m': accuracy or False,
                'location_text': False,
                'geocode_state': 'pending',
                'geocode_error': False,
                'geocode_last_attempt': False,
                'notes': notes,
                'source': source,
            })
            track_ids.append(rec.id)
            ref_lat = lat_f
            ref_lon = lon_f

        if track_ids:
            latest = self.sudo().browse(track_ids).sorted(
                key=lambda r: (r.record_time, r.id), reverse=True
            )[:1]
            r = latest[0]
            Employee.write({
                'latitude': r.latitude,
                'longitude': r.longitude,
                'recent_location_track_time': r.record_time,
                'map_address': False,
            })

        return {
            'track_ids': track_ids,
            'created': len(track_ids),
            'skipped': len(skipped_items),
            'skipped_items': skipped_items,
            'location_tracking_disabled': False,
        }

    @api.model
    def cron_enqueue_pending_track_geocode(self):
        """Enqueue reverse-geocode jobs for tracks stuck in pending (recovery / missed jobs)."""
        Track = self.sudo().search(
            [
                '|',
                ('geocode_state', '=', False),
                ('geocode_state', '=', 'pending'),
                ('geocode_last_attempt', '=', False),
            ],
            limit=500,
            order='id asc',
        )
        if not Track:
            return
        buckets = {}
        for t in Track:
            if not t.employee_id or not t.company_id:
                continue
            key = (t.employee_id.id, t.company_id.id)
            buckets.setdefault(key, []).append(t.id)
        TrackModel = self.env['bquick.employee.location.track'].sudo()
        for (emp_id, comp_id), ids in buckets.items():
            if not ids:
                continue
            TrackModel.with_delay(
                channel='cvl',
                eta=5,
                description='Cron: geocode %s pending track(s), employee %s' % (len(ids), emp_id),
            )._job_partner_movement_batch(emp_id, comp_id, ids)

    @api.model
    def _job_partner_movement_batch_legacy(self, employee_id, company_id, items):
        """Pre-13.0.1.1.0 job payload: geocode and create rows in the worker (deprecated)."""
        Employee = self.env['hr.employee'].sudo().browse(int(employee_id))
        if not Employee.exists():
            _logger.warning('partner_movement job: missing employee %s', employee_id)
            return

        company_id = int(company_id)
        company = self.env['res.company'].sudo().browse(company_id)
        Geo = self.env['bquick.geolocation'].sudo().with_context(
            allowed_company_ids=[company_id],
            force_company=company_id,
        )

        partner_id = Employee.user_partner_id.id
        department_id = Employee.department_id.id
        valid_sources = {s[0] for s in self._fields['source'].selection}

        latest_lat = latest_lon = latest_area = latest_record_dt = None

        for item in items or []:
            if not isinstance(item, dict):
                continue
            try:
                lat_f = float(item.get('latitude'))
                lon_f = float(item.get('longitude'))
            except (TypeError, ValueError):
                continue

            record_dt = self._parse_dt_utc(item.get('record_time')) or fields.Datetime.now()
            geo_res = self._reverse_geocode_for_company(lat_f, lon_f, company=company)
            location_text = self._location_text_from_geocode(geo_res)
            if geo_res.get('error'):
                _logger.info(
                    'partner_movement reverse geocode: emp=%s lat=%s lon=%s err=%s',
                    employee_id,
                    lat_f,
                    lon_f,
                    geo_res.get('error'),
                )

            notes = (item.get('notes') or '') or ''
            source = item.get('source') or 'unknown'
            if source not in valid_sources:
                source = 'unknown'

            accuracy = item.get('accuracy_m')
            try:
                accuracy = float(accuracy) if accuracy not in (None, False, '') else False
            except (TypeError, ValueError):
                accuracy = False

            self.sudo().create({
                'employee_id': Employee.id,
                'partner_id': partner_id or False,
                'department_id': department_id or False,
                'company_id': company_id,
                'record_time': record_dt,
                'latitude': lat_f,
                'longitude': lon_f,
                'accuracy_m': accuracy or False,
                'location_text': location_text,
                'geocode_state': 'success' if location_text else 'failed',
                'geocode_error': False if location_text else (geo_res.get('error') or 'Geocoding failed'),
                'geocode_last_attempt': fields.Datetime.now(),
                'notes': notes,
                'source': source,
            })

            latest_lat = lat_f
            latest_lon = lon_f
            latest_area = location_text
            latest_record_dt = record_dt

        if latest_record_dt is not None:
            Employee.write({
                'latitude': latest_lat,
                'longitude': latest_lon,
                'map_address': latest_area or '',
                'recent_location_track_time': latest_record_dt,
            })

    @api.model
    def _job_partner_movement_batch(self, employee_id, company_id, track_ids_or_items):
        """Background job: reverse-geocode existing pending rows, or legacy create+geocode in worker.

        Same queue channel pattern as ``customer_visit_plan`` (``cvl``).
        New API passes ``track_ids`` (ints). Stale jobs may still pass movement dicts (legacy).
        """
        if track_ids_or_items and isinstance(track_ids_or_items[0], dict):
            return self._job_partner_movement_batch_legacy(employee_id, company_id, track_ids_or_items)

        Employee = self.env['hr.employee'].sudo().browse(int(employee_id))
        if not Employee.exists():
            _logger.warning('partner_movement job: missing employee %s', employee_id)
            return

        company_id = int(company_id)
        company = self.env['res.company'].sudo().browse(company_id)
        Geo = self.env['bquick.geolocation'].sudo().with_context(
            allowed_company_ids=[company_id],
            force_company=company_id,
        )

        raw_ids = track_ids_or_items
        if isinstance(raw_ids, int):
            raw_ids = [raw_ids]
        try:
            ids = [int(x) for x in (raw_ids or [])]
        except (TypeError, ValueError):
            _logger.warning('partner_movement job: invalid track id list %r', raw_ids)
            return

        if not ids:
            return

        Track = self.sudo().browse(ids).exists()
        # Same HTTP request may commit tracks slightly after the job is picked up; retry once.
        if not Track:
            raise RetryableJobError(
                'Movement track rows are not visible yet (retry shortly).',
                seconds=5,
            )

        Track_emp = Track.filtered(lambda t: t.employee_id.id == Employee.id)
        if not Track_emp:
            emps = Track.mapped('employee_id')
            if len(emps) == 1 and emps:
                _logger.warning(
                    'partner_movement job: arg employee_id=%s does not match track rows %s; '
                    'using employee_id=%s from stored tracks.',
                    Employee.id,
                    Track.ids,
                    emps.id,
                )
                Employee = emps[0].sudo()
                company_id = int(Track[0].company_id.id)
                company = Track[0].company_id.sudo()
                Geo = self.env['bquick.geolocation'].sudo().with_context(
                    allowed_company_ids=[company_id],
                    force_company=company_id,
                )
                Track_emp = Track
            else:
                msg = (
                    'partner_movement job: cannot match employee for track ids=%s '
                    '(arg employee_id=%s, track employee_ids=%s).'
                    % (Track.ids, int(employee_id), emps.ids)
                )
                _logger.error(msg)
                raise FailedJobError(msg)

        if len(Track_emp) < len(Track):
            _logger.info(
                'partner_movement job: ignoring %s track(s) not belonging to employee %s',
                len(Track) - len(Track_emp),
                employee_id,
            )

        Track = Track_emp

        for track in Track.sorted(key=lambda t: (t.record_time, t.id)):
            if track.geocode_state not in (False, 'pending'):
                continue

            lat_f, lon_f = track.latitude, track.longitude
            geo_res = self._reverse_geocode_for_company(
                lat_f, lon_f, company=track.company_id
            )
            now = fields.Datetime.now()
            err = (geo_res.get('error') or '').strip()
            location_text = self._location_text_from_geocode(geo_res)

            if geo_res.get('error'):
                _logger.info(
                    'partner_movement reverse geocode: track=%s lat=%s lon=%s err=%s',
                    track.id,
                    lat_f,
                    lon_f,
                    geo_res.get('error'),
                )

            if location_text:
                track.write({
                    'location_text': location_text,
                    'geocode_state': 'success',
                    'geocode_error': False,
                    'geocode_last_attempt': now,
                })
                continue

            if self._geocode_error_should_retry(err):
                raise RetryableJobError(err or 'Reverse geocoding failed', seconds=300)

            track.write({
                'location_text': False,
                'geocode_state': 'failed',
                'geocode_error': err or 'Reverse geocoding failed',
                'geocode_last_attempt': now,
            })

        if Track:
            latest = Track.sorted(key=lambda t: (t.record_time, t.id), reverse=True)[:1]
            r = latest[0]
            Employee.write({
                'latitude': r.latitude,
                'longitude': r.longitude,
                'map_address': (r.location_text or '') if r.geocode_state == 'success' else '',
                'recent_location_track_time': r.record_time,
            })

    @api.model
    def get_current_location_map_points(self, visit_date=None, employee_ids=None):
        """Return latest point per employee on a date.

        Output format matches map JS expectations.
        """
        if not visit_date:
            return []
        try:
            day = fields.Date.from_string(visit_date)
        except Exception:
            return []
        start_dt = datetime.combine(day, time.min)
        end_dt = datetime.combine(day, time.max)

        domain = [
            ('record_time', '>=', fields.Datetime.to_string(start_dt)),
            ('record_time', '<=', fields.Datetime.to_string(end_dt)),
        ]
        if employee_ids:
            domain.append(('employee_id', 'in', employee_ids))

        # Fetch all points for the day (limited) then pick latest per employee.
        rows = self.search(domain, order='record_time desc, id desc', limit=10000)
        latest_by_emp = {}
        for r in rows:
            if r.employee_id.id not in latest_by_emp:
                latest_by_emp[r.employee_id.id] = r

        points = []
        for emp_id, r in latest_by_emp.items():
            title = r.employee_id.name or ''
            subtitle = r.location_text or ''
            points.append({
                'employee_id': emp_id,
                'lat': r.latitude,
                'lon': r.longitude,
                'title': title,
                'subtitle': subtitle,
                'location': subtitle,
            })
        return points

    @api.model
    def get_employee_day_map_points(self, visit_date=None, employee_id=None):
        """Return ordered points for one employee on a date (for movement trace)."""
        if not visit_date or not employee_id:
            return []
        try:
            day = fields.Date.from_string(visit_date)
        except Exception:
            return []
        start_dt = datetime.combine(day, time.min)
        end_dt = datetime.combine(day, time.max)

        domain = [
            ('employee_id', '=', employee_id),
            ('record_time', '>=', fields.Datetime.to_string(start_dt)),
            ('record_time', '<=', fields.Datetime.to_string(end_dt)),
        ]
        rows = self.search(domain, order='record_time asc, id asc', limit=10000)

        points = []
        seq = 1
        for r in rows:
            title = r.employee_id.name or ''
            location = r.location_text or ''
            time_text = fields.Datetime.to_string(r.record_time)[11:16] if r.record_time else ''
            points.append({
                'employee_id': r.employee_id.id,
                'lat': r.latitude,
                'lon': r.longitude,
                'title': title,
                'subtitle': location,
                'location': location,
                'seq': seq,
                'time': time_text,
            })
            seq += 1
        return points

