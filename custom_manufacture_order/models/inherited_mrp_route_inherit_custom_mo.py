from odoo import models, fields, api,_
from odoo.addons.helper import validator
from odoo.exceptions import UserError


class InheritedMRPRouteCustomMO(models.Model):
    _inherit = 'mrp.routing'

    routing_table_line_ids = fields.One2many('routing.work.center.table', 'route_id', string='Work Center Table')


class InheritedMRPRouteWCCustomMO(models.Model):
    _inherit = 'mrp.routing.workcenter'

    @api.model
    def create(self, vals):
        route = super(InheritedMRPRouteWCCustomMO, self).create(vals)
        i = 1
        for rec in route.routing_id.operation_ids:
            rec.sequence = i
            i += 1
        return route

    def unlink(self):
        for rec in self:
            id = rec.routing_id.id
            routing_id = self.env['mrp.workorder'].search([('operation_id', '=', rec.id)])
            if routing_id:
                raise UserError(_("You can't delete a work center which is already used in a work order."))
            res = super(InheritedMRPRouteWCCustomMO, self).unlink()
            route_obj = self.env['mrp.routing'].browse(id)
            i = 1
            for rec in route_obj.operation_ids:
                rec.sequence = i
                i += 1
            return res

    # def write(self, vals):
    #     route = super(InheritedMRPRouteCustomMO, self).write(vals)
    #     print('nnnnnnnnn',route)
    #     # dso["name"] = "DSO0" + str(dso.id)
    #     return route


class RoutingWorkCenterTable(models.Model):
    _name = 'routing.work.center.table'
    _rec_name = 'table_id'
    _description = 'routing work center table'

    route_id = fields.Many2one('mrp.routing', required=True)
    table_id = fields.Many2one('work.center.table.config', string='Table')

    @api.constrains('employee_id', 'table_id')
    def _check_unique_table_id(self):
        for rec in self:
            msg = 'Table "%s"' % rec.table_id.name
            envobj = self.env['routing.work.center.table']
            conditionlist = [('table_id', '=', rec.table_id.id), ('route_id', '=', rec.route_id.id)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)

