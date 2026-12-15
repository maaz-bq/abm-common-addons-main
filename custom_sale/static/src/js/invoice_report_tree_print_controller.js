odoo.define('custom_sale.InvoicePrintTreeController', function (require) {
"use strict";
    var core = require('web.core');
    var qweb = core.qweb;
    var ListController = require('web.ListController');

    var InvoicePrintTreeController = ListController.extend({

        init: function (parent, model, renderer, params) {
            this.context = renderer.state.getContext();
            return this._super.apply(this, arguments);
        },

        renderButtons: function ($node) {
            this._super.apply(this, arguments);

            var $buttonToDate = $(qweb.render('InvoicePrint.Buttons'));
            $buttonToDate.on('click', this.action_invoice_tree_print.bind(this));

            $buttonToDate.appendTo($node.find('.o_list_buttons'));
        },

        action_invoice_tree_print: function(e){
            var self = this;
            var active_id = this.model.get(this.handle).getContext()['active_ids'];
            var model_name = this.model.get(this.handle).getContext()['active_model'];
            try {
                this._rpc({
                        model: 'invoice.tree.print.wizard',
                        method: 'invoice_tree_report_pdf',
                        args: ["", active_id[0]],
                    }).then(function (result) {
                    self.do_action({
                        name: ("Customer Ledger"),
                        type: 'ir.actions.act_window',
                        res_model: 'invoice.tree.print.wizard',
                        view_mode: 'form',
                        context: {'partner_id': active_id[0]},
                        views: [[false, 'form']],
                        target: 'new'
                    });
                });
            }
            catch(err) {
              alert("Warning! You cannot print this view.");
            }
        },
    });
    return InvoicePrintTreeController;
});