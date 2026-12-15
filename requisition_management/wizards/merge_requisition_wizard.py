from odoo import models, fields, _, api
from odoo.exceptions import AccessError


class MergeReqAutomatic(models.TransientModel):

    _name = 'requisition.merge.auto'
    _description = 'Merge Req Wizard'

    @api.model
    def default_get(self, fields):
        res = super(MergeReqAutomatic, self).default_get(fields)
        active_ids = self.env.context.get('active_ids')
        req_list1 = []

        trueChecker = []
        for data in active_ids:
            self.env.cr.execute(""" SELECT state, is_merged, purchase_ref FROM requisition_requisition where id = %s """, [data])
            reqList = self.env.cr.fetchone()
            if reqList[0] != 'approve' or reqList[1] != False or reqList[2] != None:
                trueChecker.append(reqList[0])
        if len(trueChecker) > 0:
            raise AccessError(
                _("Warning! You cannot merge these requisitions.")
            )

        for data in active_ids:
            self.env.cr.execute(""" SELECT * FROM requisition_product_line where requisition_id = %s """, [data])
            reqList = self.env.cr.dictfetchall()
            for newdata in reqList:
                req_list1.append(newdata['id'])

        if self.env.context.get('active_model') == 'requisition.requisition' and active_ids:
            res['requisition_ids'] = [(6, 0, req_list1)]
        return res

    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirmed'),
        ('approve', 'Approved'),
        ('cancel', 'Cancelled'),
    ], related='requisition_ids.state', string='Merge Requisition Status', readonly=True, copy=False, store=True)
    requisition_ids = fields.Many2many('requisition.product.line', string='Contacts')

    def action_merge(self):
        active_ids = self.env.context.get('active_ids')
        reqDict = []
        mydict = []
        project_name_ref = ''
        for data in active_ids:
            project_name=self.env['requisition.requisition'].browse(data).project_name
            if project_name_ref:
                project_name_ref = project_name_ref + "," + project_name
            else:
                project_name_ref = project_name
            # updating requisition table state data
            query = """ UPDATE requisition_requisition SET is_merged = True WHERE id = %s """
            self.env.cr.execute(query, [data])

            self.env.cr.execute(""" SELECT * FROM requisition_product_line where requisition_id = %s """, [data])
            reqList = self.env.cr.dictfetchall()
            for newdata in reqList:
                reqDict.append(newdata['id'])

        for data in reqDict:
            self.env.cr.execute(""" SELECT * FROM requisition_product_line where id = %s
                                              """, [data])
            res = self.env.cr.dictfetchall()
            mydict.append(
                {'product_id': res[0]['product_id'], 'req_id': res[0]['requisition_id'],
                 'demand_qty': res[0]['demand_qty']})

        result = {}
        for d in mydict:
            id = d['product_id']
            qty = d['demand_qty']
            if id in result:
                result[id]['reqId'] += [{"req_id": d['req_id']}]
                result[id]['demand_qty'] += d['demand_qty']
            else:
                result[id] = {"product_id": id, "demand_qty": qty, "reqId": [{"req_id": d['req_id']}]}
        result = [r for r in result.values()]

        name = self.env['ir.sequence'].get('requisition_merge_code')        
        mergeData = self.env['requisition.merge'].create({
            'name': name,
            'project_name': project_name_ref,
        })
        mergeParentId = mergeData['id']

        for line in result:
            reqId = line['reqId']
            insert = []
            for data in reqId:
                insert.append(data['req_id'])
            # this query will be used frequently
            product = self.env['product.product'].browse(line['product_id'])
            available_qty = product.qty_available

            demand_qty = line['demand_qty']
            gap_qty = demand_qty - available_qty
            data = self.env['requisition.merge.line'].create({
                'product_id': line['product_id'],
                'acc_demand_qty': demand_qty,
                'gap_qty': gap_qty,
                'available_qty': available_qty,
                'merge_requisition_id': mergeParentId,
                'requisition_line_ids': [(6, 0, insert)],
                'remarks': '',
            })
            mergeId = data['id']

            for data in reqId:
                query = """ UPDATE requisition_requisition SET requisition_merge_id = %s WHERE id = %s """
                self.env.cr.execute(query, [mergeParentId, data['req_id']])

            for data in line['reqId']:
                query = """ UPDATE requisition_product_line SET requisition_merge_id = %s WHERE id = %s """
                self.env.cr.execute(query, [mergeId, data['req_id']])

