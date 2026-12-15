odoo.define('stock_barcode_manual_serial.LinesWidget', function (require) {
'use strict';

var LinesWidget = require('stock_barcode.LinesWidget');

LinesWidget.include({
    /**
     * @override
     */
    start: function () {
        var self = this;
        return this._super.apply(this, arguments).then(function () {
            self._bindClearScanHandlers();
            return self._updateClearScanButtons();
        });
    },

    /**
     * @override
     */
    _renderLines: function () {
        var res = this._super.apply(this, arguments);
        if (this._isManualSerialBarcode() && !this._isBarcodeReadonly()) {
            if (this.mode === 'internal' || this.mode === 'delivery') {
                this.$('.o_barcode_summary_location_src').toggleClass(
                    'o_barcode_summary_location_highlight', true);
            }
            if (this.requireLotNumber) {
                this._toggleScanMessage('scan_lot');
            } else {
                this._toggleScanMessage('scan_products');
            }
        }
        this._bindClearScanHandlers();
        this._updateClearScanButtons();
        return res;
    },

    /**
     * @override
     */
    addProduct: function () {
        var res = this._super.apply(this, arguments);
        this._updateClearScanButtons();
        return res;
    },

    /**
     * @override
     */
    incrementProduct: function () {
        var res = this._super.apply(this, arguments);
        this._updateClearScanButtons();
        return res;
    },

    /**
     * @override
     */
    setLotName: function () {
        var res = this._super.apply(this, arguments);
        this._updateClearScanButtons();
        return res;
    },

    _getBarcodeClientAction: function () {
        var parent = this.getParent();
        while (parent && !parent.currentState) {
            parent = parent.getParent();
        }
        return parent;
    },

    _isManualSerialBarcode: function () {
        var action = this._getBarcodeClientAction();
        return Boolean(
            action && action._isManualSerialBarcode && action._isManualSerialBarcode()
        );
    },

    _isBarcodeReadonly: function () {
        var action = this._getBarcodeClientAction();
        if (action && action._isBarcodeReadonly) {
            return action._isBarcodeReadonly();
        }
        return this.mode === 'done' || this.mode === 'cancel';
    },

    _bindClearScanHandlers: function () {
        if (this._clearScanHandlersBound) {
            return;
        }
        this._clearScanHandlersBound = true;
        var self = this;
        this.$el.filter('.o_barcode_lines').on('click', '.o_clear_scan', function (ev) {
            self._onClickClearScan(ev);
        });
    },

    _lineHasScannedSerial: function ($line) {
        var lotName = $line.find('.o_line_lot_name').text().trim();
        var lotId = $line.find('.o_line_lot_id').text().trim();
        var qtyDone = parseFloat($line.find('.qty-done').text(), 10);
        if (isNaN(qtyDone)) {
            qtyDone = 0;
        }
        return Boolean(lotName || lotId || qtyDone > 0);
    },

    _updateClearScanButtons: function () {
        if (!this._isManualSerialBarcode() || this._isBarcodeReadonly()) {
            this.$('.o_clear_scan').addClass('o_hidden');
            return;
        }
        var self = this;
        this.$('.o_barcode_line').each(function () {
            var $line = $(this);
            var $clear = $line.find('.o_clear_scan');
            $clear.toggleClass('o_hidden', !self._lineHasScannedSerial($line));
        });
    },

    _onClickClearScan: function (ev) {
        ev.preventDefault();
        ev.stopPropagation();
        if (!this._isManualSerialBarcode() || this._isBarcodeReadonly()) {
            return;
        }
        var $line = $(ev.currentTarget).closest('.o_barcode_line');
        var lineId = $line.attr('data-id');
        if (!lineId) {
            return;
        }
        this.trigger_up('clear_scan_line', {id: lineId});
    },
});

});
