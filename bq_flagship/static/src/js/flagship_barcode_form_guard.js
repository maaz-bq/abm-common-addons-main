odoo.define('bq_flagship.barcode_form_guard', function (require) {
'use strict';

/**
 * Flagship opens fullscreen stock_barcode while the delivery form stays in the
 * breadcrumb. Both listen on core.bus 'barcode_scanned' — ignore form handlers
 * while the barcode client action is active.
 */
var FormController = require('web.FormController');

function _fullscreenBarcodeOpen() {
    return Boolean(document.querySelector('.o_barcode_client_action'));
}

FormController.include({
    _barcodeScanned: function (barcode, target) {
        if (_fullscreenBarcodeOpen()) {
            return Promise.resolve();
        }
        return this._super.apply(this, arguments);
    },

    _quantityListener: function (event) {
        if (_fullscreenBarcodeOpen()) {
            return;
        }
        return this._super.apply(this, arguments);
    },
});

});