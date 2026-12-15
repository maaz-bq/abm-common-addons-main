odoo.define('stock_barcode_manual_serial.barcode_form_view_guard', function (require) {
'use strict';

/**
 * Picking barcode client + form both listen on core.bus 'barcode_scanned'.
 * Some input paths emit the event without a DOM target; core FormController
 * then calls $.contains(undefined, …) and raises a client error even though
 * the fullscreen barcode action already handled the scan.
 */
var FormController = require('web.FormController');

function _domElement(node) {
    if (!node) {
        return null;
    }
    if (node.nodeType === 1) {
        return node;
    }
    if (node.jquery && node.length) {
        return node[0];
    }
    return null;
}

FormController.include({
    _barcodeScanned: function (barcode, target) {
        if (!_domElement(target) || !this.el) {
            return Promise.resolve();
        }
        return this._super.apply(this, arguments);
    },

    _quantityListener: function (event) {
        if (!event || !_domElement(event.target) || !this.el) {
            return;
        }
        return this._super.apply(this, arguments);
    },
});

});