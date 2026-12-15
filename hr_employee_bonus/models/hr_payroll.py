from odoo import models, fields, api


# class HRSalaryRule(models.Model):
#     _inherit = 'hr.salary.rule'
#
#     @api.model
#     def get_rule_amount(self, target_rule, employee, payslip_id=False):
#         blacklist = []
#         result_dict = {}
#
#         def _sum_salary_rule_category(localdict, category, amount):
#             if category.parent_id:
#                 localdict = _sum_salary_rule_category(localdict, category.parent_id, amount)
#             localdict['categories'].dict[category.code] = category.code in localdict['categories'].dict and \
#                                                           localdict['categories'].dict[category.code] + amount or amount
#             return localdict
#
#         class BrowsableObject(object):
#             def __init__(self, employee_id, dict, env):
#                 self.employee_id = employee_id
#                 self.dict = dict
#                 self.env = env
#
#             def __getattr__(self, attr):
#                 return attr in self.dict and self.dict.__getitem__(attr) or 0.0
#
#         class InputLine(BrowsableObject):
#             """a class that will be used into the python code, mainly for usability purposes"""
#
#             def sum(self, code, from_date, to_date=None):
#                 if to_date is None:
#                     to_date = fields.Date.today()
#                 self.env.cr.execute("""
#                         SELECT sum(amount) as sum
#                         FROM hr_payslip as hp, hr_payslip_input as pi
#                         WHERE hp.employee_id = %s AND hp.state = 'done'
#                         AND hp.date_from >= %s AND hp.date_to <= %s AND hp.id = pi.payslip_id AND pi.code = %s""",
#                                     (self.employee_id, from_date, to_date, code))
#                 return self.env.cr.fetchone()[0] or 0.0
#
#         class WorkedDays(BrowsableObject):
#             """a class that will be used into the python code, mainly for usability purposes"""
#
#             def _sum(self, code, from_date, to_date=None):
#                 if to_date is None:
#                     to_date = fields.Date.today()
#                 self.env.cr.execute("""
#                         SELECT sum(number_of_days) as number_of_days, sum(number_of_hours) as number_of_hours
#                         FROM hr_payslip as hp, hr_payslip_worked_days as pi
#                         WHERE hp.employee_id = %s AND hp.state = 'done'
#                         AND hp.date_from >= %s AND hp.date_to <= %s AND hp.id = pi.payslip_id AND pi.code = %s""",
#                                     (self.employee_id, from_date, to_date, code))
#                 return self.env.cr.fetchone()
#
#             def sum(self, code, from_date, to_date=None):
#                 res = self._sum(code, from_date, to_date)
#                 return res and res[0] or 0.0
#
#             def sum_hours(self, code, from_date, to_date=None):
#                 res = self._sum(code, from_date, to_date)
#                 return res and res[1] or 0.0
#
#         class Payslips(BrowsableObject):
#             """a class that will be used into the python code, mainly for usability purposes"""
#
#             def sum(self, code, from_date, to_date=None):
#                 if to_date is None:
#                     to_date = fields.Date.today()
#                 self.env.cr.execute("""SELECT sum(case when hp.credit_note = False then (pl.total) else (-pl.total) end)
#                                 FROM hr_payslip as hp, hr_payslip_line as pl
#                                 WHERE hp.employee_id = %s AND hp.state = 'done'
#                                 AND hp.date_from >= %s AND hp.date_to <= %s AND hp.id = pl.slip_id AND pl.code = %s""",
#                                     (self.employee_id, from_date, to_date, code))
#                 res = self.env.cr.fetchone()
#                 return res and res[0] or 0.0
#
#         rules_dict = {}
#         worked_days_dict = {}
#         inputs_dict = {}
#         payslip = self.env['hr.payslip'].browse(payslip_id)
#         for worked_days_line in payslip.worked_days_line_ids:
#             worked_days_dict[worked_days_line.code] = worked_days_line
#         for input_line in payslip.input_line_ids:
#             inputs_dict[input_line.code] = input_line
#
#         categories = BrowsableObject(payslip.employee_id.id, {}, self.env)
#         inputs = InputLine(payslip.employee_id.id, inputs_dict, self.env)
#         worked_days = WorkedDays(payslip.employee_id.id, worked_days_dict, self.env)
#         payslips = Payslips(payslip.employee_id.id, payslip, self.env)
#         rules = BrowsableObject(payslip.employee_id.id, rules_dict, self.env)
#
#         baselocaldict = {'categories': categories, 'rules': rules, 'payslip': payslips, 'worked_days': worked_days,
#                          'inputs': inputs}
#         localdict = dict(baselocaldict, employee=employee, contract=employee.contract_id)
#         contracts = employee.contract_id
#         if len(contracts) == 1 and payslip.struct_id:
#             structure_ids = list(set(payslip.struct_id._get_parent_structure().ids))
#         else:
#             structure_ids = contracts.get_all_structures()
#         # get the rules of the structure and thier children
#         rule_ids = self.env['hr.payroll.structure'].browse(structure_ids).get_all_rules()
#         # run the rules by sequence
#         sorted_rule_ids = [id for id, sequence in sorted(rule_ids, key=lambda x: x[1])]
#         sorted_rules = self.env['hr.salary.rule'].browse(sorted_rule_ids)
#         for contract in contracts:
#             employee = contract.employee_id
#             localdict = dict(baselocaldict, employee=employee, contract=contract)
#             for rule in sorted_rules:
#                 key = rule.code + '-' + str(contract.id)
#                 localdict['result'] = None
#                 localdict['result_qty'] = 1.0
#                 localdict['result_rate'] = 100
#                 # check if the rule can be applied
#                 if rule._satisfy_condition(localdict) and rule.id not in blacklist:
#                     # compute the amount of the rule
#                     amount, qty, rate = rule._compute_rule(localdict)
#                     # check if there is already a rule computed with that code
#                     previous_amount = rule.code in localdict and localdict[rule.code] or 0.0
#                     # set/overwrite the amount computed for this rule in the localdict
#                     tot_rule = amount * qty * rate / 100.0
#                     localdict[rule.code] = tot_rule
#                     rules_dict[rule.code] = rule
#                     # sum the amount for its salary category
#                     localdict = _sum_salary_rule_category(localdict, rule.category_id, tot_rule - previous_amount)
#                     result_dict[key] = {
#                         'salary_rule_id': rule.id,
#                         'code': rule.code,
#                         'sequence': rule.sequence,
#                         'amount': amount,
#                         'quantity': qty,
#                         'rate': rate,
#                     }
#                 else:
#                     # blacklist this rule and its children
#                     blacklist += [id for id, seq in rule._recursive_search_of_rules()]
#             if result_dict.get(target_rule.code + '-' + str(contract.id)):
#                 return result_dict.get(target_rule.code + '-' + str(contract.id)).get('amount')
#             else:
#                 return 0.0


class HRPayslipInheritHrBonus(models.Model):
    _inherit = 'hr.payslip'

    @api.model
    def get_inputs(self, contracts, date_from, date_to):
        res = []
        res = super(HRPayslipInheritHrBonus, self).get_inputs(contracts, date_from, date_to)
        
        #structure_ids = contracts.get_all_structures()
        #rule_ids = self.env['hr.payroll.structure'].browse(structure_ids).get_all_rules()
        #sorted_rule_ids = [id for id, sequence in sorted(rule_ids, key=lambda x: x[1])]
        #inputs = self.env['hr.salary.rule'].browse(sorted_rule_ids).mapped('input_ids')
        
        #inputs = self.env['hr.payroll.structure'].browse(structure_ids).get_all_rules()
        #sorted_rule_ids = [id for id, sequence in sorted(rule_ids, key=lambda x:x[1])]
        #inputs = self.env['hr.salary.rule'].browse(rule_ids).mapped('input_ids')
        #----not used
        
        for contract in contracts:
            if date_from and date_to:
                employee_bonuses = self.env['hr.employee.bonus'].search([('employee_id', '=', contract.employee_id.id),
                                                                         ('date', '>=', date_from),
                                                                         ('date', '<=', date_to),
                                                                         ('state', '=', 'confirmed')])
                if employee_bonuses:
                    for rec in employee_bonuses:
                        #bonus_name = rec.bonus_type_id.name
                        payroll_code = rec.bonus_type_id.payroll_code
                        bonus_amount = rec.bonus_amount                        
                        for result in res:
                            if result.get('code') == payroll_code:
                                total_bonus_amt = result.get('amount') or 0
                                # if result.get('amount') > 0:
                                #     total_bonus_amt = result['amount']
                                result['amount'] = total_bonus_amt + bonus_amount
                        
                        # res += [{
                        #     'input_type_id':input.id,
                        #     'name': bonus_name,#'Employee Bonuses',
                        #     'code': payroll_code,#'Bonus',
                        #     'amount': bonus_amount,#sum(employee_bonuses.mapped('bonus_amount')),
                        #     'contract_id': contract.id
                        # }]
                    
            # for input in inputs:
            #     input_data = {
            #         'name': input.name,
            #         'code': input.code,
            #         'contract_id': contract.id,
            #     }
            #     res += [input_data]
        return res
        
    def action_payslip_done(self):
        res = super(HRPayslipInheritHrBonus, self).action_payslip_done()
        if self.employee_id:
            employee_id = self.employee_id.id
            date_from = self.date_from
            date_to = self.date_to
            input_lines = self.input_line_ids
            
            payroll_codes =[line.code for line in input_lines if line.amount > 0]
            
            bonus_rows = self.env['hr.employee.bonus'].search(
                [('employee_id', '=', employee_id),
                 ('date', '>=', date_from),
                 ('date', '<=', date_to),
                 ('state', '=', 'confirmed'),
                 ('bonus_type_id.payroll_code', 'in', payroll_codes)])
            
            for rec in bonus_rows:
                rec.state = 'paid'
                rec.payslip_id = self.id
            
                
    