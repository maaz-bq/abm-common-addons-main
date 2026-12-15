# -*- coding: utf-8 -*-
from odoo import api, fields, models, _


class CostGapSvlCheckRun(models.Model):
    _name = 'cost.gap.svl.check.run'
    _description = 'SVL qty/value mismatch check run'
    _order = 'id desc'

    name = fields.Char(required=True, default=lambda self: _('SVL qty/value check'))
    state = fields.Selection(
        [
            ('running', 'Running'),
            ('done', 'Done'),
        ],
        default='running',
        required=True,
        index=True,
    )
    company_id = fields.Many2one(
        'res.company',
        required=True,
        default=lambda self: self.env.company,
    )
    job_total = fields.Integer(readonly=True)
    job_done = fields.Integer(readonly=True)
    product_ids = fields.Many2many(
        'product.product',
        'cost_gap_svl_check_run_product_rel',
        'run_id',
        'product_id',
        string='Mismatched products',
    )
    product_count = fields.Integer(compute='_compute_product_count')

    @api.depends('product_ids')
    def _compute_product_count(self):
        for run in self:
            run.product_count = len(run.product_ids)

    def action_open_mismatched_products(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Mismatched Products'),
            'res_model': 'product.product',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', self.product_ids.ids)],
            'target': 'current',
        }

    def _add_mismatched_products(self, product_ids):
        self.ensure_one()
        if not product_ids:
            return
        self.sudo().write({
            'product_ids': [(4, pid) for pid in product_ids],
        })

    def _mark_batch_done(self):
        """Increment finished-job counter; mark done when all batches finished."""
        self.ensure_one()
        self.env.cr.execute(
            """
            UPDATE cost_gap_svl_check_run
               SET job_done = job_done + 1,
                   state = CASE
                       WHEN job_done + 1 >= job_total THEN 'done'
                       ELSE state
                   END
             WHERE id = %s
         RETURNING job_done, job_total, state
            """,
            (self.id,),
        )
        self.invalidate_cache(
            fnames=['job_done', 'job_total', 'state'], ids=self.ids)
