# -*- coding: utf-8 -*-
from odoo import fields, http

from odoo.addons.zi_team_bridge.controllers.v4_api import TeamV4ApiMixin, json_err, json_ok


class TeamV4MovementController(http.Controller, TeamV4ApiMixin):

    @http.route('/api/v4/partner/movement/verify', type='json', auth='none', methods=['POST'], csrf=False)
    def movement_verify(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/partner/movement/verify')
        if err:
            return err
        employee = self._employee(env)
        if not employee:
            return json_err(401, 'Unauthorized')
        if 'technician.location' not in env:
            return json_err(501, 'Not available on this ERP: technician.location')
        loc = env['technician.location'].search([
            ('technician_id', '=', employee.id),
            ('date', '=', fields.Datetime.now()),
        ], limit=1)
        if loc:
            checked_in = loc.out_count <= 0 if 'out_count' in loc._fields else True
            message = (
                'Employee Already checked-In today' if checked_in
                else 'Employee Already checked-out today'
            )
            return json_err(401, message, [{
                'employee_id': employee.id,
                'is_checked_in': checked_in,
            }])
        return json_err(401, 'Employee did not checked-In today', [{
            'employee_id': employee.id,
            'is_checked_in': False,
        }])

    @http.route('/api/v4/partner/movement', type='json', auth='none', methods=['POST'], csrf=False)
    def partner_movement(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/partner/movement')
        if err:
            return err
        missing = self._need_model(env, 'bquick.employee.location.track')
        if missing:
            return missing
        employee = self._employee(env)
        if not employee:
            return json_err(401, 'Unauthorized')
        if kw.get('employee_id') not in (None, False, ''):
            try:
                claimed = int(kw.get('employee_id'))
            except (TypeError, ValueError):
                claimed = None
            if claimed is not None and claimed != employee.id:
                return json_err(400, 'employee_id does not match authenticated employee.')
        track_obj = env['bquick.employee.location.track']
        # v4: do not gate on hr.employee.is_track_location — if the app sends points, store them.
        items_to_queue = []
        for item in (kw.get('movement_data') or []):
            if not isinstance(item, dict):
                continue
            try:
                lat_f = float(item.get('latitude'))
                lon_f = float(item.get('longitude'))
            except (TypeError, ValueError):
                continue
            record_dt = track_obj._parse_dt_utc(
                item.get('record_time_utc') or item.get('record_time')
            ) or fields.Datetime.now()
            accuracy = item.get('accuracy_m') or item.get('accuracy') or False
            try:
                acc_val = float(accuracy) if accuracy not in (None, False, '') else False
            except (TypeError, ValueError):
                acc_val = False
            source = item.get('source') or 'unknown'
            if 'source' in track_obj._fields:
                allowed = dict(track_obj._fields['source'].selection)
                if source not in allowed:
                    source = 'unknown'
            items_to_queue.append({
                'latitude': lat_f,
                'longitude': lon_f,
                'notes': item.get('notes') or '',
                'source': source,
                'accuracy_m': acc_val if acc_val is not False else False,
                'record_time': fields.Datetime.to_string(record_dt),
            })
        empty = {
            'employee_id': employee.id,
            'queued': 0,
            'skipped': 0,
            'jobs_enqueued': 0,
            'skipped_same_location': False,
        }
        if not items_to_queue:
            return json_ok([empty], message='No valid movement points.')
        batch_result = track_obj.create_partner_movement_batch(
            employee.id,
            employee.company_id.id or env.company.id,
            items_to_queue,
            require_track_enabled=False,
        )
        track_ids = batch_result.get('track_ids') or []
        created = batch_result.get('created', len(track_ids))
        skipped = batch_result.get('skipped', 0)
        response_item = {
            'employee_id': employee.id,
            'queued': created,
            'skipped': skipped,
            'jobs_enqueued': 0,
            'skipped_same_location': bool(skipped and not created),
        }
        if batch_result.get('skipped_items'):
            response_item['skipped_items'] = batch_result['skipped_items']
        if not track_ids and not skipped:
            return json_ok([response_item], message='No valid movement points.')
        if not track_ids:
            return json_ok([response_item], message=(
                'Location unchanged (within company same-location radius); '
                'no new track created.'
            ))
        track_obj.with_delay(
            channel='cvl',
            eta=10,
            description='Partner movement geocode (%s pts, employee %s)' % (len(track_ids), employee.id),
        )._job_partner_movement_batch(employee.id, employee.company_id.id or env.company.id, track_ids)
        response_item['jobs_enqueued'] = 1
        message = 'Movement saved; reverse geocoding queued.'
        if skipped:
            message = '%s point(s) saved; %s skipped (same location within company radius).' % (
                created, skipped)
        return json_ok([response_item], message=message)
