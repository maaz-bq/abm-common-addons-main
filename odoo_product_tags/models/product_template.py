# -*- coding: utf-8 -*-

from ast import literal_eval

from odoo import api, fields, models, _


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    product_tags_ids = fields.Many2many(
        'product.tags',
        'product_tags_product_template_rel',
        'product_tmpl_id',
        'tag_id',
        string='Product Tags',
        help='Product Tags',
    )

    def _message_product_tags_change(self, old_tags, source=None):
        """Post a chatter note when product tags are added or removed."""
        self.ensure_one()
        new_tags = self.product_tags_ids
        added = new_tags - old_tags
        removed = old_tags - new_tags
        if not added and not removed:
            return
        parts = []
        if source:
            parts.append(_('<b>Product tags updated</b> (%s)') % source)
        else:
            parts.append(_('<b>Product tags updated</b>'))
        if added:
            parts.append(
                _('Added: %s') % ', '.join(added.mapped('name'))
            )
        if removed:
            parts.append(
                _('Removed: %s') % ', '.join(removed.mapped('name'))
            )
        body = '<br/>'.join(parts)
        self.message_post(body=body, subtype='mail.mt_note')

    @api.model
    def create(self, vals):
        res = super(ProductTemplate, self).create(vals)
        if not res.product_tags_ids:
            pro_tag = self.env['ir.config_parameter'].sudo().get_param(
                'odoo_product_tags.product_tags_ids')
            if pro_tag:
                tag_ids = literal_eval(pro_tag)
                if tag_ids:
                    res.write({'product_tags_ids': [(6, 0, tag_ids)]})
        elif 'product_tags_ids' in vals:
            res._message_product_tags_change(
                self.env['product.tags'],
                source=_('product creation'),
            )
        return res

    def write(self, vals):
        if 'product_tags_ids' not in vals:
            return super(ProductTemplate, self).write(vals)
        old_tags_map = {product.id: product.product_tags_ids for product in self}
        res = super(ProductTemplate, self).write(vals)
        for product in self:
            product._message_product_tags_change(old_tags_map[product.id])
        return res

    def action_apply_tags(self):
        return {
            'name': _('Apply Product Tag'),
            'type': 'ir.actions.act_window',
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'product.tags.wizard',
            'context': {
                'default_product_ids': self.ids,
            },
            'target': 'new',
        }
