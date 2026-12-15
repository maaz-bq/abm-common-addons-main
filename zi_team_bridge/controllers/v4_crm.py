# -*- coding: utf-8 -*-
from datetime import datetime, timedelta

from odoo import http

from odoo.addons.zi_team_bridge.controllers.v4_api import TeamV4ApiMixin, json_err, json_ok


class TeamV4CrmController(http.Controller, TeamV4ApiMixin):

    @http.route('/api/v4/crm/team', type='json', auth='none', methods=['POST'], csrf=False)
    def crm_team(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/crm/team')
        if err:
            return err
        missing = self._need_model(env, 'crm.team')
        if missing:
            return missing
        fields_to_read = kw.get('fields_to_read') or ['id', 'name']
        try:
            rows = env['crm.team'].search_read([('active', '=', True)], fields=fields_to_read)
        except Exception as exc:
            return json_err(500, self._exc_message(exc), [str(exc)])
        return json_ok(rows)

    @http.route('/api/v4/crm/lead/list', type='json', auth='none', methods=['POST'], csrf=False)
    def crm_lead_list(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/crm/lead/list')
        if err:
            return err
        missing = self._need_model(env, 'crm.lead')
        if missing:
            return missing
        employee = self._employee(env)
        if not employee:
            return json_err(403, 'No ERP employee linked to this user.')
        if 'is_crm_user' in employee._fields and not employee.is_crm_user:
            return json_err(401, 'Unauthorized')
        domain = [('active', '=', True)]
        if 'representative_id' in env['crm.lead']._fields:
            domain.append(('representative_id', '=', employee.id))
        else:
            domain.append(('user_id', '=', env.user.id))
        leads = []
        for rec in env['crm.lead'].search(domain, order='id desc'):
            expprod_str = ', '.join(
                rec.expected_product_ids.mapped('name')
            ) if 'expected_product_ids' in rec._fields else ''
            check_in_time = ''
            check_out_time = ''
            try:
                if rec.check_in_time:
                    check_in_time = rec.check_in_time + timedelta(hours=6)
            except Exception:
                pass
            try:
                if rec.check_out_time:
                    check_out_time = rec.check_out_time + timedelta(hours=6)
            except Exception:
                pass
            leads.append({
                'id': rec.id,
                'type': rec.type,
                'name': rec.name,
                'partner_id': rec.partner_id.id if rec.partner_id else None,
                'email_from': rec.email_from,
                'phone': rec.phone,
                'contact_name': rec.contact_name,
                'planned_revenue': rec.planned_revenue,
                'probability': rec.probability,
                'date_deadline': rec.date_deadline,
                'priority': rec.priority,
                'stage': rec.stage_id.name if rec.stage_id else None,
                'expected_product_ids': expprod_str,
                'using_products': rec.using_products if 'using_products' in rec._fields else '',
                'details': rec.details if 'details' in rec._fields else '',
                'check_in_time': check_in_time,
                'check_out_time': check_out_time,
                'visit_address': rec.visit_address if 'visit_address' in rec._fields else '',
                'next_schedule': rec.next_schedule or '' if 'next_schedule' in rec._fields else '',
                'visit_type_id': rec.visit_type_id.name if 'visit_type_id' in rec._fields and rec.visit_type_id else '',
            })
        return json_ok([{'lead_list': leads}], message='Success!')

    @http.route('/api/v4/crm/lead/create', type='json', auth='none', methods=['POST'], csrf=False)
    def crm_lead_create(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/crm/lead/create')
        if err:
            return err
        missing = self._need_model(env, 'crm.lead')
        if missing:
            return missing
        employee = self._employee(env)
        if not employee:
            return json_err(403, 'No ERP employee linked to this user.')
        if 'is_crm_user' in employee._fields and not employee.is_crm_user:
            return json_err(401, 'Unauthorized')
        try:
            customer_id = int(kw.get('customer_id'))
        except (TypeError, ValueError):
            customer_id = 0
        partner = env['res.partner'].browse(customer_id)
        if not partner.exists():
            return json_err(403, 'Failed!', ['Invalid Customer!'])
        lead_name = kw.get('lead_name')
        try:
            planned_revenue = int(kw.get('planned_revenue') or 0)
        except (TypeError, ValueError):
            planned_revenue = 0
        try:
            probability = int(kw.get('probability') or 0)
        except (TypeError, ValueError):
            probability = 0
        try:
            date_deadline = datetime.strptime(str(kw.get('date_deadline')), '%Y-%m-%d')
        except Exception:
            date_deadline = None
        try:
            check_in_time = datetime.strptime(str(kw.get('check_in_time')), '%Y-%m-%d %H:%M:%S') - timedelta(hours=6)
            check_out_time = datetime.strptime(str(kw.get('check_out_time')), '%Y-%m-%d %H:%M:%S') - timedelta(hours=6)
        except Exception:
            check_in_time = None
            check_out_time = None
        try:
            next_schedule = datetime.strptime(str(kw.get('next_schedule')), '%Y-%m-%d')
        except Exception:
            next_schedule = None
        try:
            visit_type_id = int(kw.get('visit_type_id'))
        except (TypeError, ValueError):
            visit_type_id = None
        exp_product_ids = []
        expected_product_ids = str(kw.get('expected_product_ids') or '')
        if expected_product_ids:
            for prod_id in expected_product_ids.split(','):
                prod_id = prod_id.strip()
                if not prod_id:
                    continue
                domain = [('id', '=', prod_id)]
                if 'app_sell' in env['product.product']._fields:
                    domain.append(('app_sell', '=', True))
                if env['product.product'].search(domain, limit=1):
                    exp_product_ids.append(int(prod_id))
        vals = {
            'type': 'opportunity',
            'name': lead_name,
            'partner_id': partner.id,
            'email_from': partner.email,
            'phone': partner.mobile,
            'contact_name': partner.name,
            'planned_revenue': planned_revenue,
            'probability': probability,
            'date_deadline': date_deadline,
            'priority': kw.get('priority') or '0',
            'user_id': env.user.id,
        }
        Lead = env['crm.lead']
        extra = {
            'representative_id': employee.id,
            'expected_product_ids': [(6, 0, exp_product_ids)] if exp_product_ids else False,
            'using_products': kw.get('using_products'),
            'details': kw.get('details'),
            'check_in_time': check_in_time,
            'check_out_time': check_out_time,
            'visit_address': kw.get('visit_address'),
            'next_schedule': next_schedule,
            'visit_image1': kw.get('visit_image1'),
            'visit_type_id': visit_type_id,
        }
        for key, value in extra.items():
            if key in Lead._fields:
                vals[key] = value
        try:
            lead = Lead.create(vals)
        except Exception as exc:
            return json_err(500, self._exc_message(exc), [str(exc)])
        return json_ok([{
            'id': lead.id,
            'customer_name': partner.name,
            'lead_name': lead_name,
            'message': 'Lead created successfully',
        }])
