odoo.define('custom_financial_reports.GenerateProfitLoss', function (require) {
"use strict";

var core = require('web.core');
var ListController = require('web.ListController');
    var GenerateProfitLoss = ListController.include({
       renderButtons: function($node) {
       this._super.apply(this, arguments);
           if (this.$buttons) {
             this.$buttons.find('.oe_action_btn_generate_profit_loss').click(this.proxy('action_generate_profit_loss'));
           }
        },

    action_generate_profit_loss: function (e) {
        var self = this;
        var active_id = this.model.get(this.handle).getContext()['active_ids'];
        var model_name = this.model.get(this.handle).getContext()['active_model'];
            this._rpc({
                    model: 'month.wise.profit.loss.dashboard',
                    method: 'js_python_method',
                    args: ["", model_name, active_id],
                }).then(function (result) {
                    self.do_action({
                        name: ("Generate Profit/Loss"),
                        type: 'ir.actions.act_window',
                        res_model: 'month.wise.profit.loss.dashboard.wizard',
                        view_mode: 'form',
                        views: [[false, 'form']],
                        target: 'new'
                    });
                });
   },
});
});
