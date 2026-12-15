from datetime import datetime, timedelta
from odoo import models, fields, _, api
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.helper import validator


class MoQCProblemList(models.Model):
    _name = 'mo.qc.problem.list'
    _description = 'MO WC Problem List'
    _rec_name = 'problem_type_id'

    problem_type_id = fields.Many2one('mo.qc.problem.type', string='Problem Type', domain=[('active', '=', True)])
    problem_line_ids = fields.One2many('mo.qc.problem.list.line', 'problem_list_id', string='Problem Line')

    @api.constrains('problem_type_id')
    def _check_unique_constraint_problem_type_id(self):
        for rec in self:
            # msg = "%s  - %s" % (rec.problem_type_id.type_name,rec.problem_type_id.type_name)
            msg = 'Problem Type "%s"' % rec.problem_type_id.type_name
            envobj = self.env['mo.qc.problem.list']
            conditionlist = [('problem_type_id', '=', rec.problem_type_id.id)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)


class MoQCProblemListLine(models.Model):
    _name = 'mo.qc.problem.list.line'
    _description = 'MO WC Problem List Line'
    _rec_name = 'problem_name'

    problem_list_id = fields.Many2one('mo.qc.problem.list')
    problem_name = fields.Text(string='Name')

    @api.constrains('problem_type_id')
    def _check_unique_constraint_problem_type_id(self):
        for rec in self:
            msg = 'Problem Type "%s"' % rec.problem_type_id.type_name
            envobj = self.env['mo.qc.problem.list']
            conditionlist = [('problem_type_id', '=', rec.problem_type_id.id)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)
