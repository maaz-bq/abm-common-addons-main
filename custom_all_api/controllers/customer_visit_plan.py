import logging

from odoo import fields, http
from odoo.http import request

_logger = logging.getLogger(__name__)

# Plan states in which employees may create new visit lines on their plan days.
_PLAN_STATES_ALLOW_DAY_LINE_CREATE = frozenset({'plan_generated', 'confirmed'})


class CustomerVisitPlanController(http.Controller):
    def _auth_employee(self, email, access_token):
        if not email or not access_token:
            return False
        return request.env['hr.employee'].sudo().search(
            [('work_email', '=', email), ('access_token', '=', access_token)],
            limit=1
        )

    def _now_float_time(self, record):
        now_dt = fields.Datetime.context_timestamp(record, fields.Datetime.now())
        return round(now_dt.hour + (now_dt.minute / 60.0) + (now_dt.second / 3600.0), 4)

    def _get_bool(self, value):
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in ('1', 'true', 'yes', 'y')
        return bool(value)

    def _get_authenticated_day_line(self, kw):
        email = kw.get('email')
        access_token = kw.get('access_token')
        employee = self._auth_employee(email, access_token)
        if not employee:
            return None, None, {
                'status': 401,
                'response': ['Invalid Authorization!'],
                'message': 'Unauthorized',
            }

        try:
            line_id = int(kw.get('day_line_id') or 0)
        except Exception:
            line_id = 0
        if not line_id:
            return employee, None, {
                'status': 400,
                'response': ['day_line_id is required.'],
                'message': 'Bad Request',
            }

        day_line = request.env['customer.visit.plan.day.line'].sudo().browse(line_id)
        if not day_line.exists():
            return employee, None, {
                'status': 404,
                'response': ['Visit line not found.'],
                'message': 'Not Found',
            }
        if day_line.employee_id.id != employee.id:
            return employee, None, {
                'status': 403,
                'response': ['You cannot update another employee visit line.'],
                'message': 'Forbidden',
            }
        return employee, day_line, None

    def _get_authenticated_plan_day(self, kw):
        email = kw.get('email')
        access_token = kw.get('access_token')
        employee = self._auth_employee(email, access_token)
        if not employee:
            return None, None, {
                'status': 401,
                'response': ['Invalid Authorization!'],
                'message': 'Unauthorized',
            }
        if not employee.user_id:
            return employee, None, {
                'status': 403,
                'response': ['Employee has no linked Odoo user; cannot apply access rights.'],
                'message': 'Forbidden',
            }

        try:
            plan_day_id = int(kw.get('plan_day_id') or 0)
        except Exception:
            plan_day_id = 0
        if not plan_day_id:
            return employee, None, {
                'status': 400,
                'response': ['plan_day_id is required.'],
                'message': 'Bad Request',
            }

        plan_day = request.env['customer.visit.plan.day'].sudo().browse(plan_day_id)
        if not plan_day.exists():
            return employee, None, {
                'status': 404,
                'response': ['Plan day not found.'],
                'message': 'Not Found',
            }
        if plan_day.employee_id.id != employee.id:
            return employee, None, {
                'status': 403,
                'response': ['You cannot add visits to another employee plan day.'],
                'message': 'Forbidden',
            }
        if plan_day.plan_state not in _PLAN_STATES_ALLOW_DAY_LINE_CREATE:
            return employee, None, {
                'status': 403,
                'response': [
                    'Plan must be in Plan Generated or Confirmed state to add visits.',
                ],
                'message': 'Forbidden',
            }
        return employee, plan_day, None

    def _parse_optional_float_time(self, kw, key):
        """Return float time in [0, 24), None if absent, or 'invalid'."""
        if key not in kw:
            return None
        val = kw.get(key)
        if val is None or val is False or (isinstance(val, str) and val.strip() == ''):
            return None
        try:
            f = float(val)
        except (TypeError, ValueError):
            return 'invalid'
        if f < 0 or f >= 24:
            return 'invalid'
        return f

    def _parse_required_float(self, kw, key, label=None):
        label = label or key
        if key not in kw:
            return None, {
                'status': 400,
                'response': [f'{label} is required.'],
                'message': 'Bad Request',
            }
        val = kw.get(key)
        if val is None or val is False or (isinstance(val, str) and val.strip() == ''):
            return None, {
                'status': 400,
                'response': [f'{label} is required.'],
                'message': 'Bad Request',
            }
        try:
            return float(val), None
        except (TypeError, ValueError):
            return None, {
                'status': 400,
                'response': [f'{label} must be a number.'],
                'message': 'Bad Request',
            }

    def _parse_required_lat_long(self, kw, prefix):
        lat, err = self._parse_required_float(kw, f'{prefix}_latitude', f'{prefix}_latitude')
        if err:
            return None, None, err
        lon, err = self._parse_required_float(kw, f'{prefix}_longitude', f'{prefix}_longitude')
        if err:
            return None, None, err
        if lat < -90.0 or lat > 90.0:
            return None, None, {
                'status': 400,
                'response': [f'{prefix}_latitude must be between -90 and 90.'],
                'message': 'Bad Request',
            }
        if lon < -180.0 or lon > 180.0:
            return None, None, {
                'status': 400,
                'response': [f'{prefix}_longitude must be between -180 and 180.'],
                'message': 'Bad Request',
            }
        return lat, lon, None

    def _serialize_day_line(self, line):
        return {
            'id': line.id,
            'partner_id': line.partner_id.id if line.partner_id else None,
            'partner_name': line.partner_id.name if line.partner_id else '',
            'partner_phone': line.partner_phone or '',
            'partner_address': line.partner_contact_address or '',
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
            'has_start_image': bool(line.start_image),
            'has_end_image': bool(line.end_image),
        }

    @http.route('/api/v3/customer_visit/day/list', type='json', auth="none", methods=['POST'], csrf=False)
    def customer_visit_day_list(self, **kw):
        if request.httprequest.method != 'POST':
            return {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed',
            }

        email = kw.get('email')
        access_token = kw.get('access_token')
        employee = self._auth_employee(email, access_token)
        if not employee:
            return {
                'status': 401,
                'response': ['Invalid Authorization!'],
                'message': 'Unauthorized',
            }

        try:
            domain = [
                ('employee_id', '=', employee.id),
                ('plan_id.state', '=', 'confirmed'),
            ]
            if kw.get('date_from'):
                domain.append(('visit_date', '>=', kw.get('date_from')))
            if kw.get('date_to'):
                domain.append(('visit_date', '<=', kw.get('date_to')))

            include_image = self._get_bool(kw.get('include_image'))
            day_recs = request.env['customer.visit.plan.day'].with_user(employee.user_id).search(
                domain, order='visit_date asc, id asc'
            )

            response = []
            for day in day_recs:
                day_vals = {
                    'id': day.id,
                    'visit_date': day.visit_date,
                    'day_of_week': day.day_of_week,
                    'plan_id': day.plan_id.id if day.plan_id else None,
                    'plan_name': day.plan_id.name if day.plan_id else '',
                    'plan_state': day.plan_state,
                    'employee_id': day.employee_id.id if day.employee_id else None,
                    'employee_name': day.employee_id.name if day.employee_id else '',
                    'lines': [],
                }
                for line in day.line_ids:
                    line_vals = self._serialize_day_line(line)
                    if include_image:
                        line_vals['start_image'] = line.start_image or False
                        line_vals['end_image'] = line.end_image or False
                    day_vals['lines'].append(line_vals)
                response.append(day_vals)

            return {
                'status': 200,
                'response': response,
                'message': 'Success',
            }
        except Exception as e:
            _logger.exception('customer_visit_day_list failed')
            return {
                'status': 500,
                'response': [str(e)],
                'message': 'Internal Server Error',
            }

    def _success_day_line_response(self, day_line):
        return {
            'status': 200,
            'response': [{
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
                'has_start_image': bool(day_line.start_image),
                'has_end_image': bool(day_line.end_image),
            }],
            'message': 'Success',
        }

    @http.route('/api/v3/customer_visit/day_line/start', type='json', auth="none", methods=['POST'], csrf=False)
    def customer_visit_day_line_start(self, **kw):
        if request.httprequest.method != 'POST':
            return {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed',
            }

        employee, day_line, err = self._get_authenticated_day_line(kw)
        if err:
            return err

        if day_line.start_time or day_line.start_image:
            return {
                'status': 409,
                'response': ['Visit already started.'],
                'message': 'Conflict',
            }
        if day_line.end_time or day_line.end_image:
            return {
                'status': 409,
                'response': ['Visit already ended.'],
                'message': 'Conflict',
            }

        image_base64 = kw.get('start_image') or kw.get('image_base64') or kw.get('image')
        if not image_base64:
            return {
                'status': 400,
                'response': ['start_image is required.'],
                'message': 'Bad Request',
            }

        start_lat, start_lon, err = self._parse_required_lat_long(kw, 'start')
        if err:
            return err

        try:
            vals = {
                'start_time': self._now_float_time(day_line.with_user(employee.user_id)),
                'start_image': image_base64,
                'start_latitude': start_lat,
                'start_longitude': start_lon,
                'state': 'in_progress',
            }
            day_line.with_user(employee.user_id).write(vals)
            return self._success_day_line_response(day_line)
        except Exception as e:
            _logger.exception('customer_visit_day_line_start failed')
            return {
                'status': 500,
                'response': [str(e)],
                'message': 'Internal Server Error',
            }

    @http.route('/api/v3/customer_visit/day_line/end', type='json', auth="none", methods=['POST'], csrf=False)
    def customer_visit_day_line_end(self, **kw):
        if request.httprequest.method != 'POST':
            return {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed',
            }

        employee, day_line, err = self._get_authenticated_day_line(kw)
        if err:
            return err

        if not day_line.start_time:
            return {
                'status': 409,
                'response': ['Visit has not started yet.'],
                'message': 'Conflict',
            }
        if day_line.end_time or day_line.end_image:
            return {
                'status': 409,
                'response': ['Visit already ended.'],
                'message': 'Conflict',
            }

        image_base64 = kw.get('end_image') or kw.get('image_base64') or kw.get('image')
        if not image_base64:
            return {
                'status': 400,
                'response': ['end_image is required.'],
                'message': 'Bad Request',
            }

        end_lat, end_lon, err = self._parse_required_lat_long(kw, 'end')
        if err:
            return err

        try:
            vals = {
                'end_time': self._now_float_time(day_line.with_user(employee.user_id)),
                'end_image': image_base64,
                'end_latitude': end_lat,
                'end_longitude': end_lon,
                'state': 'completed',
            }
            day_line.with_user(employee.user_id).write(vals)
            return self._success_day_line_response(day_line)
        except Exception as e:
            _logger.exception('customer_visit_day_line_end failed')
            return {
                'status': 500,
                'response': [str(e)],
                'message': 'Internal Server Error',
            }

    @http.route('/api/v3/customer_visit/day_line/update', type='json', auth="none", methods=['POST'], csrf=False)
    def customer_visit_day_line_update(self, **kw):
        if request.httprequest.method != 'POST':
            return {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed',
            }

        employee, day_line, err = self._get_authenticated_day_line(kw)
        if err:
            return err

        vals = {}
        state = kw.get('status') or kw.get('state')
        if state:
            allowed_states = {'planned', 'in_progress', 'completed', 'cancelled', 'rescheduled', 'out_of_reach', 'no_show'}
            if state not in allowed_states:
                return {
                    'status': 400,
                    'response': ['Invalid status value.'],
                    'message': 'Bad Request',
                }
            vals['state'] = state
        if 'notes' in kw:
            vals['notes'] = kw.get('notes') or ''

        if not vals:
            return {
                'status': 400,
                'response': ['Only status/state and notes can be updated from this endpoint.'],
                'message': 'Bad Request',
            }

        try:
            day_line.with_user(employee.user_id).write(vals)
            return self._success_day_line_response(day_line)
        except Exception as e:
            _logger.exception('customer_visit_day_line_update failed')
            return {
                'status': 500,
                'response': [str(e)],
                'message': 'Internal Server Error',
            }

    @http.route('/api/v3/customer_visit/day_line/create', type='json', auth="none", methods=['POST'], csrf=False)
    def customer_visit_day_line_create(self, **kw):
        if request.httprequest.method != 'POST':
            return {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed',
            }

        employee, plan_day, err = self._get_authenticated_plan_day(kw)
        if err:
            return err

        try:
            partner_id = int(kw.get('partner_id') or 0)
        except Exception:
            partner_id = 0
        if not partner_id:
            return {
                'status': 400,
                'response': ['partner_id is required.'],
                'message': 'Bad Request',
            }

        partner = request.env['res.partner'].with_user(employee.user_id).browse(partner_id)
        if not partner.exists():
            return {
                'status': 400,
                'response': ['Customer (partner) not found or not accessible.'],
                'message': 'Bad Request',
            }

        dup = request.env['customer.visit.plan.day.line'].with_user(employee.user_id).search([
            ('plan_day_id', '=', plan_day.id),
            ('partner_id', '=', partner_id),
        ], limit=1)
        if dup:
            return {
                'status': 409,
                'response': ['This customer is already on this plan day.'],
                'message': 'Conflict',
            }

        vals = {
            'plan_day_id': plan_day.id,
            'partner_id': partner_id,
            'state': 'planned',
        }
        if 'notes' in kw:
            vals['notes'] = kw.get('notes') or ''

        try:
            day_line = request.env['customer.visit.plan.day.line'].with_user(
                employee.user_id
            ).create(vals)
            return {
                'status': 200,
                'response': [self._serialize_day_line(day_line)],
                'message': 'Success',
            }
        except Exception as e:
            _logger.exception('customer_visit_day_line_create failed')
            return {
                'status': 500,
                'response': [str(e)],
                'message': 'Internal Server Error',
            }
