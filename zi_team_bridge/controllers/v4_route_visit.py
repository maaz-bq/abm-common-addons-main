# -*- coding: utf-8 -*-
from odoo import fields, http
from odoo.exceptions import AccessError

from odoo.addons.zi_team_bridge.controllers.v4_api import TeamV4ApiMixin, json_err, json_ok

_ALLOWED_STATUSES = frozenset({
    'planned',
    'in_progress',
    'completed',
    'cancelled',
    'rescheduled',
    'out_of_reach',
    'no_show',
})


class TeamV4RouteVisitController(http.Controller, TeamV4ApiMixin):

    def _now_float_time(self, record):
        now_dt = fields.Datetime.context_timestamp(record, fields.Datetime.now())
        return round(now_dt.hour + (now_dt.minute / 60.0) + (now_dt.second / 3600.0), 4)

    def _get_bool(self, value):
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in ('1', 'true', 'yes', 'y')
        return bool(value)

    def _day_of_week(self, schedule_date):
        date_value = fields.Date.to_date(schedule_date) if schedule_date else None
        return date_value.weekday() if date_value else None

    def _partner_address(self, partner):
        if not partner:
            return ''
        return partner.contact_address or ''

    def _line_ref(self, visit):
        return {
            'schedule_line_id': visit.schedule_line_id.id if visit.schedule_line_id else None,
        }

    def _serialize_day_line(self, line):
        vals = {
            'id': line.id,
            'partner_id': line.partner_id.id if line.partner_id else None,
            'partner_name': line.partner_id.name if line.partner_id else '',
            'partner_phone': line.partner_phone or '',
            'customer_type': line.mobile_customer_type or '',
            'partner_address': self._partner_address(line.partner_id),
            'start_time': line.start_time,
            'start_latitude': line.start_latitude,
            'start_longitude': line.start_longitude,
            'start_address': line.start_address or '',
            'start_geocode_state': line.start_geocode_state or '',
            'end_time': line.end_time,
            'end_latitude': line.end_latitude,
            'end_longitude': line.end_longitude,
            'end_address': line.end_address or '',
            'end_geocode_state': line.end_geocode_state or '',
            'status': line.state,
            'notes': line.notes or '',
            'sale_order_amount': self._visit_amount(line, 'sale_order_amount'),
            'customer_payment_amount': self._visit_amount(line, 'customer_payment_amount'),
            'has_start_image': bool(line.start_image),
            'has_end_image': bool(line.end_image),
            'sequence': line.sequence,
            'partner_state': line.partner_id.state if hasattr(line.partner_id, 'state') else False,
        }
        vals.update(self._line_ref(line))
        return vals

    def _success_day_line(self, day_line):
        vals = {
            'id': day_line.id,
            'start_time': day_line.start_time,
            'start_latitude': day_line.start_latitude,
            'start_longitude': day_line.start_longitude,
            'start_address': day_line.start_address or '',
            'start_geocode_state': day_line.start_geocode_state or '',
            'end_time': day_line.end_time,
            'end_latitude': day_line.end_latitude,
            'end_longitude': day_line.end_longitude,
            'end_address': day_line.end_address or '',
            'end_geocode_state': day_line.end_geocode_state or '',
            'status': day_line.state,
            'notes': day_line.notes or '',
            'sale_order_amount': self._visit_amount(day_line, 'sale_order_amount'),
            'customer_payment_amount': self._visit_amount(day_line, 'customer_payment_amount'),
            'has_start_image': bool(day_line.start_image),
            'has_end_image': bool(day_line.end_image),
        }
        vals.update(self._line_ref(day_line))
        return json_ok([vals])

    def _parse_required_float(self, kw, key):
        if key not in kw or kw.get(key) in (None, False, ''):
            return None, json_err(400, '%s is required.' % key)
        try:
            return float(kw.get(key)), None
        except (TypeError, ValueError):
            return None, json_err(400, '%s must be a number.' % key)

    def _parse_lat_long(self, kw, prefix):
        lat, err = self._parse_required_float(kw, '%s_latitude' % prefix)
        if err:
            return None, None, err
        lon, err = self._parse_required_float(kw, '%s_longitude' % prefix)
        if err:
            return None, None, err
        if lat < -90.0 or lat > 90.0:
            return None, None, json_err(400, '%s_latitude must be between -90 and 90.' % prefix)
        if lon < -180.0 or lon > 180.0:
            return None, None, json_err(400, '%s_longitude must be between -180 and 180.' % prefix)
        return lat, lon, None

    def _day_line(self, env, employee, kw):
        try:
            line_id = int(kw.get('day_line_id') or 0)
        except (TypeError, ValueError):
            line_id = 0
        if not line_id:
            return None, json_err(400, 'day_line_id is required.')
        line = env['route.schedule.visit'].browse(line_id)
        try:
            if not line.exists():
                return None, json_err(404, 'Visit line not found.')
            if line.employee_id.id != employee.id:
                return None, json_err(403, 'You cannot update another employee visit line.')
        except AccessError:
            return None, json_err(403, 'You cannot update another employee visit line.')
        return line, None

    def _parse_partner_ids(self, kw):
        raw = kw.get('partner_ids')
        if raw is None and kw.get('partner_id') not in (None, False, ''):
            raw = [kw.get('partner_id')]
        if not raw:
            return None, json_err(400, 'partner_ids (or partner_id) is required.')
        if not isinstance(raw, (list, tuple)):
            return None, json_err(400, 'partner_ids must be a list of customer ids.')
        partner_ids = []
        for item in raw:
            try:
                partner_ids.append(int(item))
            except (TypeError, ValueError):
                return None, json_err(400, 'partner_ids must contain integers.')
        partner_ids = [pid for pid in partner_ids if pid]
        if not partner_ids:
            return None, json_err(400, 'partner_ids (or partner_id) is required.')
        return partner_ids, None

    def _schedule_line_for_adhoc(self, env, employee, kw):
        Line = env['route.schedule.line']
        try:
            line_id = int(kw.get('schedule_line_id') or 0)
        except (TypeError, ValueError):
            line_id = 0
        if line_id:
            line = Line.browse(line_id)
            if not line.exists():
                return None, json_err(404, 'Schedule line not found.')
            if line.employee_id.id != employee.id:
                return None, json_err(403, 'You cannot add visits to another employee schedule.')
            if line.schedule_id.state != 'running':
                return None, json_err(409, 'Route schedule is not running.')
            return line, None

        schedule_id = kw.get('schedule_id') or kw.get('plan_id')
        if not schedule_id:
            return None, json_err(
                400,
                'schedule_id (or plan_id) or schedule_line_id is required.',
            )
        try:
            schedule_id = int(schedule_id)
        except (TypeError, ValueError):
            return None, json_err(400, 'schedule_id must be an integer.')

        visit_date = kw.get('visit_date')
        if visit_date:
            visit_date = fields.Date.to_date(visit_date)
        else:
            visit_date = self._dhaka_today()

        line = Line.search([
            ('schedule_id', '=', schedule_id),
            ('employee_id', '=', employee.id),
            ('schedule_date', '=', visit_date),
            ('schedule_id.state', '=', 'running'),
        ], limit=1)
        if not line:
            return None, json_err(
                404,
                'No running schedule line found for this officer, plan, and date.',
            )
        return line, None

    def _route_visit_day_list(self, env, employee, kw):
        domain = [
            ('employee_id', '=', employee.id),
            ('schedule_id.state', '=', 'running'),
        ]
        if kw.get('date_from'):
            domain.append(('schedule_date', '>=', kw.get('date_from')))
        if kw.get('date_to'):
            domain.append(('schedule_date', '<=', kw.get('date_to')))
        include_image = self._get_bool(kw.get('include_image'))
        days = env['route.schedule.line'].search(domain, order='schedule_date asc, id asc')
        response = []
        for day in days:
            schedule = day.schedule_id
            day_vals = {
                'id': day.id,
                'visit_date': day.schedule_date,
                'day_of_week': self._day_of_week(day.schedule_date),
                'plan_id': schedule.id if schedule else None,
                'plan_name': schedule.name if schedule else '',
                'plan_state': schedule.state if schedule else '',
                'employee_id': day.employee_id.id if day.employee_id else None,
                'employee_name': day.employee_id.name if day.employee_id else '',
                'schedule_line_id': day.id,
                'lines': [],
            }
            visits = day.visit_ids.sorted(key=lambda visit: (visit.sequence, visit.id))
            for visit in visits:
                line_vals = self._serialize_day_line(visit)
                if include_image:
                    line_vals['start_image'] = visit.start_image or False
                    line_vals['end_image'] = visit.end_image or False
                day_vals['lines'].append(line_vals)
            response.append(day_vals)
        return response

    @http.route('/api/v4/route_visit/day/list', type='json', auth='none', methods=['POST'], csrf=False)
    def day_list(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/route_visit/day/list')
        if err:
            return err
        missing = self._need_model(env, 'route.schedule.visit')
        if missing:
            return missing
        employee = self._employee(env)
        if not employee:
            return json_err(403, 'No ERP employee linked to this user.')
        try:
            response = self._route_visit_day_list(env, employee, kw)
        except Exception as exc:
            return json_err(500, 'Internal Server Error', [str(exc)])
        return json_ok(response)

    @http.route('/api/v4/route_visit/create', type='json', auth='none', methods=['POST'], csrf=False)
    def create_adhoc(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/route_visit/create')
        if err:
            return err
        missing = self._need_model(env, 'route.schedule.visit')
        if missing:
            return missing
        employee = self._employee(env)
        if not employee:
            return json_err(403, 'No ERP employee linked to this user.')

        partner_ids, err = self._parse_partner_ids(kw)
        if err:
            return err

        partners = env['res.partner'].browse(partner_ids)
        missing_partners = partners.filtered(lambda p: not p.exists())
        if missing_partners:
            return json_err(
                404,
                'Partner not found.',
                [{'partner_id': pid} for pid in missing_partners.ids],
            )

        line, err = self._schedule_line_for_adhoc(env, employee, kw)
        if err:
            return err

        Visit = env['route.schedule.visit']
        try:
            for partner in partners:
                Visit.create_adhoc_visit(line, partner)
        except Exception as exc:
            return json_err(500, 'Internal Server Error', [str(exc)])

        list_kw = dict(kw)
        if not list_kw.get('date_from') and not list_kw.get('date_to'):
            list_kw['date_from'] = line.schedule_date
            list_kw['date_to'] = line.schedule_date

        try:
            response = self._route_visit_day_list(env, employee, list_kw)
        except Exception as exc:
            return json_err(500, 'Internal Server Error', [str(exc)])
        return json_ok(response)

    @http.route('/api/v4/route_visit/day_line/start', type='json', auth='none', methods=['POST'], csrf=False)
    def day_line_start(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/route_visit/day_line/start')
        if err:
            return err
        missing = self._need_model(env, 'route.schedule.visit')
        if missing:
            return missing
        employee = self._employee(env)
        if not employee:
            return json_err(403, 'No ERP employee linked to this user.')
        day_line, err = self._day_line(env, employee, kw)
        if err:
            return err
        today = self._dhaka_today()
        visit_date = day_line.schedule_date
        if not visit_date or fields.Date.to_date(visit_date) != today:
            return json_err(
                409,
                'Visit can only be started on the scheduled day (%s).' % (
                    self._dhaka_tz_name(),
                ),
                [{
                    'schedule_date': str(visit_date) if visit_date else None,
                    'server_date': str(today),
                    'timezone': self._dhaka_tz_name(),
                }],
            )
        if day_line.start_time or day_line.start_image:
            return json_err(409, 'Visit already started.')
        if day_line.end_time or day_line.end_image:
            return json_err(409, 'Visit already ended.')
        image = kw.get('start_image') or kw.get('image_base64') or kw.get('image')
        if not image:
            return json_err(400, 'start_image is required.')
        lat, lon, err = self._parse_lat_long(kw, 'start')
        if err:
            return err
        try:
            day_line.write({
                'start_time': self._now_float_time(day_line),
                'start_image': image,
                'start_latitude': lat,
                'start_longitude': lon,
                'state': 'in_progress',
            })
        except Exception as exc:
            return json_err(500, 'Internal Server Error', [str(exc)])
        return self._success_day_line(day_line)

    @http.route('/api/v4/route_visit/done/today', type='json', auth='none', methods=['POST'], csrf=False)
    def done_today(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/route_visit/done/today')
        if err:
            return err
        missing = self._need_model(env, 'route.schedule.visit')
        if missing:
            return missing
        employee = self._employee(env)
        if not employee:
            return json_err(403, 'No ERP employee linked to this user.')
        today = self._dhaka_today()
        Visit = env['route.schedule.visit']
        domain = [
            ('employee_id', '=', employee.id),
            ('schedule_date', '=', today),
            ('state', '=', 'completed'),
        ]
        try:
            count = Visit.search_count(domain)
        except Exception as exc:
            return json_err(500, 'Internal Server Error', [str(exc)])
        return json_ok({
            'date': str(today),
            'timezone': self._dhaka_tz_name(),
            'count': count,
            'employee_id': employee.id,
        })

    @http.route('/api/v4/route_visit/day_line/end', type='json', auth='none', methods=['POST'], csrf=False)
    def day_line_end(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/route_visit/day_line/end')
        if err:
            return err
        missing = self._need_model(env, 'route.schedule.visit')
        if missing:
            return missing
        employee = self._employee(env)
        if not employee:
            return json_err(403, 'No ERP employee linked to this user.')
        day_line, err = self._day_line(env, employee, kw)
        if err:
            return err
        if not day_line.start_time:
            return json_err(409, 'Visit has not started yet.')
        if day_line.end_time or day_line.end_image:
            return json_err(409, 'Visit already ended.')
        image = kw.get('end_image') or kw.get('image_base64') or kw.get('image')
        if not image:
            return json_err(400, 'end_image is required.')
        lat, lon, err = self._parse_lat_long(kw, 'end')
        if err:
            return err
        try:
            day_line.write({
                'end_time': self._now_float_time(day_line),
                'end_image': image,
                'end_latitude': lat,
                'end_longitude': lon,
                'state': 'completed',
            })
        except Exception as exc:
            return json_err(500, 'Internal Server Error', [str(exc)])
        return self._success_day_line(day_line)

    @http.route('/api/v4/route_visit/day_line/update', type='json', auth='none', methods=['POST'], csrf=False)
    def day_line_update(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/route_visit/day_line/update')
        if err:
            return err
        missing = self._need_model(env, 'route.schedule.visit')
        if missing:
            return missing
        employee = self._employee(env)
        if not employee:
            return json_err(403, 'No ERP employee linked to this user.')
        day_line, err = self._day_line(env, employee, kw)
        if err:
            return err
        vals = {}
        state = kw.get('status') or kw.get('state')
        if state:
            if state not in _ALLOWED_STATUSES:
                return json_err(400, 'Invalid status value.')
            vals['state'] = state
        if 'notes' in kw:
            vals['notes'] = kw.get('notes') or ''
        if not vals:
            return json_err(400, 'Only status/state and notes can be updated from this endpoint.')
        try:
            day_line.write(vals)
        except Exception as exc:
            return json_err(500, 'Internal Server Error', [str(exc)])
        return self._success_day_line(day_line)

    def _visit_amount(self, line, field_name):
        if field_name not in line._fields:
            return 0.0
        return line[field_name] or 0.0

    def _parse_amount(self, kw, key):
        if key not in kw or kw.get(key) in (None, False, ''):
            return None, json_err(400, '%s is required.' % key)
        try:
            amount = float(kw.get(key))
        except (TypeError, ValueError):
            return None, json_err(400, '%s must be a number.' % key)
        if amount < 0:
            return None, json_err(400, '%s cannot be negative.' % key)
        return amount, None

    def _set_day_line_amount(self, kw, route, field_name):
        env, claims, err = self._auth(kw, route)
        if err:
            return err
        missing = self._need_model(env, 'route.schedule.visit')
        if missing:
            return missing
        if field_name not in env['route.schedule.visit']._fields:
            return json_err(501, 'Visit amounts are not available on this ERP.')
        employee = self._employee(env)
        if not employee:
            return json_err(403, 'No ERP employee linked to this user.')
        day_line, err = self._day_line(env, employee, kw)
        if err:
            return err
        amount, err = self._parse_amount(kw, field_name)
        if err:
            return err
        try:
            day_line.write({field_name: amount})
        except Exception as exc:
            return json_err(500, 'Internal Server Error', [str(exc)])
        return self._success_day_line(day_line)

    @http.route(
        '/api/v4/route_visit/day_line/sale_order_amount',
        type='json', auth='none', methods=['POST'], csrf=False,
    )
    def day_line_sale_order_amount(self, **kw):
        return self._set_day_line_amount(
            kw,
            '/api/v4/route_visit/day_line/sale_order_amount',
            'sale_order_amount',
        )

    @http.route(
        '/api/v4/route_visit/day_line/customer_payment_amount',
        type='json', auth='none', methods=['POST'], csrf=False,
    )
    def day_line_customer_payment_amount(self, **kw):
        return self._set_day_line_amount(
            kw,
            '/api/v4/route_visit/day_line/customer_payment_amount',
            'customer_payment_amount',
        )
