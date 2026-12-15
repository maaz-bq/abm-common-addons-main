from odoo import fields, models, _, api

class MarkAsCompleteNew(models.TransientModel):
    _name = "mark.as.complete.wizard"
    _description = "Mark as Complete"
    
    is_new_schedule_generate = fields.Boolean(string='New Schedule(4) Generate?', default=False)
    is_allow_new = fields.Boolean(string='Allow New?', default=False)
    
    @api.model
    def default_get(self, fields):
        res = super(MarkAsCompleteNew, self).default_get(fields)
        
        sch_id = self.env.context.get('active_id')
        sch_obj = self.env['service.schedule'].browse(sch_id)
        is_allow_new = False
        if sch_obj:
            early_service_from = sch_obj.early_service_from
            if early_service_from:
                pending_rows = self.env['service.schedule'].sudo().search([('customer', '=', sch_obj.customer.id),('early_service_from', '=', early_service_from.id), ('state', '=', 'pending'),
                                       ('service_date', '>', sch_obj.service_date)])
                if not pending_rows:
                    is_allow_new = True                    
            else:
                is_allow_new = True            
            res.update({'is_allow_new': is_allow_new})
            
        return res
    
    
    def mark_as_complete(self):        
        service_obj = self.env['service.schedule'].sudo()
        is_new_schedule_generate = self.is_new_schedule_generate
        
        ss = service_obj.browse(self._context.get('active_ids'))
        ss.mark_as_complete()
        
        if is_new_schedule_generate:
            ss.create_new_schedule()
            
        return True

