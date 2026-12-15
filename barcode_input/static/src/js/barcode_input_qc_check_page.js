odoo.define('barcode_input.QcCheckPage', function (require) {
"use strict";

var AbstractAction = require('web.AbstractAction');
var core = require('web.core');
var Session = require('web.session');

var QWeb = core.qweb;

var BarcodeInputQcCheckPage = AbstractAction.extend({
    contentTemplate: 'barcode_input_qc_check_page',

    init: function (parent, action) {
        this._super.apply(this, arguments);
        this.step = (action.params && action.params.step) || 'scan_assembly';
        this.assembly_id = action.params && action.params.assembly_id;
        this.product_name = (action.params && action.params.product_name) || '';
        this.assembly_display_name = (action.params && action.params.assembly_display_name) || '';
    },

    start: function () {
        var self = this;
        core.bus.on('barcode_scanned', this, this._onBarcodeScanned);
        return this._super.apply(this, arguments);
    },

    destroy: function () {
        core.bus.off('barcode_scanned', this, this._onBarcodeScanned);
        this._super.apply(this, arguments);
    },

    _render: function () {
        this.$el.html(QWeb.render('barcode_input_qc_check_page', { widget: this }));
    },

    _onBarcodeScanned: function (barcode) {
        var self = this;
        if (!$.contains(document, this.el)) {
            return;
        }
        if (this.step === 'scan_assembly') {
            Session.rpc('/barcode_input/qc_check_scan_assembly', {
                barcode: barcode,
            }).then(function (result) {
                if (result.warning) {
                    self.do_warn(result.warning);
                    return;
                }
                if (result.step === 'scan_fg') {
                    self.step = 'scan_fg';
                    self.assembly_id = result.assembly_id;
                    self.product_name = result.product_name || '';
                    self.assembly_display_name = result.assembly_display_name || '';
                    self._render();
                }
            });
        } else if (this.step === 'scan_fg') {
            Session.rpc('/barcode_input/qc_check_scan_fg', {
                assembly_id: self.assembly_id,
                barcode: barcode,
            }).then(function (result) {
                if (result.warning) {
                    self.do_warn(result.warning);
                    return;
                }
                if (result.ok) {
                    self.do_warn(result.message || 'QC Check completed successfully.');
                    self.step = 'scan_assembly';
                    self.assembly_id = null;
                    self.product_name = '';
                    self.assembly_display_name = '';
                    self._render();
                }
            });
        }
    },
});

core.action_registry.add('barcode_input.qc_check_page', BarcodeInputQcCheckPage);

return {
    BarcodeInputQcCheckPage: BarcodeInputQcCheckPage,
};

});
