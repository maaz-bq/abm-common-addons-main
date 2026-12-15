odoo.define('barcode_input.ScanPage', function (require) {
"use strict";

var AbstractAction = require('web.AbstractAction');
var core = require('web.core');
var Session = require('web.session');

var BarcodeInputScanPage = AbstractAction.extend({
    contentTemplate: 'barcode_input_scan_page',

    start: function () {
        var self = this;
        core.bus.on('barcode_scanned', this, this._onBarcodeScanned);
        return this._super.apply(this, arguments);
    },

    destroy: function () {
        core.bus.off('barcode_scanned', this, this._onBarcodeScanned);
        this._super.apply(this, arguments);
    },

    _onBarcodeScanned: function (barcode) {
        var self = this;
        if (!$.contains(document, this.el)) {
            return;
        }
        Session.rpc('/barcode_input/scan', {
            barcode: barcode,
        }).then(function (result) {
            if (result.action) {
                self.do_action(result.action);
            } else if (result.warning) {
                self.do_warn(result.warning);
            } else if (result.message) {
                self.do_warn(result.message);
            }
        });
    },
});

core.action_registry.add('barcode_input.scan_page', BarcodeInputScanPage);

return {
    BarcodeInputScanPage: BarcodeInputScanPage,
};

});
