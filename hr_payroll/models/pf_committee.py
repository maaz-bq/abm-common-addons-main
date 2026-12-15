# -*- coding: utf-8 -*-
from odoo import models, fields, api


class BsPfCommittee(models.Model):
    _name = 'pf.committee'
    _description = 'pf committee'

    name = fields.Char(string='Name', required=True)
    date_committee = fields.Date(string='Committee Start Date', required=True, default=fields.Date.today())
    pf_board_id = fields.Many2one(comodel_name="bs.provident.board", string="Board", index=True, required=True)
    committee_line = fields.One2many(comodel_name='pf.committee.line', inverse_name='pf_committee_id', string='Committee Line', autojoin=True, ondelete='restrict')


class BsPfCommitteeLine(models.Model):
    _name = 'pf.committee.line'
    _description = 'pf committee line'

    pf_committee_id = fields.Many2one(comodel_name='pf.committee', string='Committee ID', required=True, ondelete='restrict', index=True)

    employee_id = fields.Many2one(comodel_name='hr.employee', string='Employee', required=True, domain=[('is_pf_user', '=', True)])
    job_id = fields.Many2one(comodel_name='hr.job', related='employee_id.job_id', readonly=True)
    pf_job_id = fields.Many2one(comodel_name='pf.committee.job', string='PF Designation', required=True)
    is_active = fields.Boolean(string='Active', required=True, default=True)
    active_from = fields.Date(string='From', required=True, default=fields.Date.today())
    active_to = fields.Date(string='To')


class BsPFCommitteeJob(models.Model):
    _name = 'pf.committee.job'
    _description = 'pf committee job'

    name = fields.Char(string='Job Name', required=True)
