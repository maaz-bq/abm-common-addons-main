odoo.define('barcode_input.ResultPage', function (require) {
"use strict";

var AbstractAction = require('web.AbstractAction');
var core = require('web.core');
var Session = require('web.session');
var Dialog = require('web.Dialog');

var QWeb = core.qweb;
var _t = core._t;

var BarcodeResultPage = AbstractAction.extend({
    contentTemplate: 'barcode_input_result_page',

    events: {
        'click .o_barcode_input_scan_again': '_onScanAgain',
        'click .o_barcode_input_rm_delete': '_onDeleteLine',
        'click .o_barcode_input_create_next': '_onCreateNext',
        'click .o_barcode_input_end_session': '_onEndSession',
    },

    init: function (parent, action) {
        this._super.apply(this, arguments);
        this.records = (action.params && action.params.records) || [];
        this.std_head_id = action.params && action.params.std_head_id;
        this.scanLines = [];
        this.isComplete = false;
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

    _onBarcodeScanned: function (barcode) {
        var self = this;
        if (!this.std_head_id || !$.contains(document, this.el)) {
            return;
        }
        Session.rpc('/barcode_input/scan_raw_material', {
            barcode: barcode,
            std_head_id: this.std_head_id,
        }).then(function (result) {
            if (result.warning) {
                self.do_warn(result.warning);
                return;
            }

            // If the scanned product is marked as an assembly, do not add a raw
            // material line. Instead, check whether the current scanned raw
            // materials satisfy the Conversion Standard and, if so, create the
            // assembly immediately using this barcode as its code.
            if (result.is_assembly) {
                Session.rpc('/barcode_input/create_next', {
                    std_head_id: self.std_head_id,
                    lines: self.scanLines,
                    assembly_code: barcode,
                }).then(function (createResult) {
                    if (createResult && createResult.warning) {
                        self.do_warn(createResult.warning);
                        return;
                    }
                    // Success: clear current lines and reset completion state,
                    // same as the explicit "Create Next" button.
                    self.scanLines = [];
                    self._renderScanLines();
                    self.isComplete = false;
                    self.$('.o_barcode_input_actions').addClass('d-none');
                });
            } else {
                var alreadyScanned = self.scanLines.some(function (line) {
                    return line.barcode === result.barcode;
                });
                if (alreadyScanned) {
                    self.do_warn(_t('This barcode') + ' (' + result.barcode + ') ' + _t('is already scanned.'));
                    return;
                }
                var rowCount = self.scanLines.length;          // existing number of rows
                self.scanLines.push({
                    index: rowCount + 1,                       // 1-based index (for display if needed)
                    barcode: result.barcode,
                    product_name: result.product_name,
                    product_id: result.product_id,
                    lot_id: result.lot_id || false,
                });
                self._renderScanLines();
                self._checkCompletion();
            }
        });
    },

    _renderScanLines: function () {
        // #region agent log
        fetch('http://127.0.0.1:7242/ingest/87d3b827-f063-4e08-9e05-3f35acf29c85',{
            method:'POST',
            headers:{
                'Content-Type':'application/json',
                'X-Debug-Session-Id':'6baf26',
            },
            body:JSON.stringify({
                sessionId:'6baf26',
                runId:'pre-fix',
                hypothesisId:'H-table-re-render',
                location:'barcode_input_result_page.js:_renderScanLines',
                message:'Rendering scanLines',
                data:{length:this.scanLines.length},
                timestamp:Date.now(),
            }),
        }).catch(()=>{});
        // #endregion agent log
        this.$('.o_raw_material_scan_lines').html(
            QWeb.render('barcode_input_raw_material_lines', { lines: this.scanLines })
        );
    },

    _onDeleteLine: function (ev) {
        ev.preventDefault();
        var $btn = $(ev.target).closest('.o_barcode_input_rm_delete');
        if (!$btn.length) {
            return;
        }
        console.log('btn', $btn);
        var barcode = $btn.attr('data-barcode');   // or $btn.data('barcode')
        console.log('barcode', barcode);
        if (!barcode) {
            return;
        }
        console.log('scanLines', this.scanLines);
        // Remove all entries whose barcode matches this one.
        // If you only want to remove one row, you can stop after the first match instead.
        this.scanLines = this.scanLines.filter(function (line) {
            return line.barcode !== barcode;
        });
    
        this._renderScanLines();
        this._checkCompletion();
    },

    _checkCompletion: function () {
        var self = this;
        if (!this.std_head_id || !this.scanLines.length) {
            this.isComplete = false;
            this.$('.o_barcode_input_actions').addClass('d-none');
            return;
        }
        Session.rpc('/barcode_input/check_completion', {
            std_head_id: this.std_head_id,
            lines: this.scanLines,
        }).then(function (result) {
            self.isComplete = !!(result && result.completed);
            self.$('.o_barcode_input_actions').toggleClass('d-none', !self.isComplete);
        });
    },

    _onScanAgain: function (ev) {
        ev.preventDefault();
        var self = this;
        if (this.scanLines.length) {
            Dialog.confirm(this, _t('The added items will not be saved.'), {
                title: _t('Discard scanned items?'),
                confirm_callback: function () {
                    self.scanLines = [];
                    self.isComplete = false;
                    self.$('.o_barcode_input_actions').addClass('d-none');
                    self.do_action('barcode_input.action_barcode_input_scan_page');
                },
            });
        } else {
            this.do_action('barcode_input.action_barcode_input_scan_page');
        }
    },

    _onCreateNext: function (ev) {
        ev.preventDefault();
        var self = this;
        Session.rpc('/barcode_input/create_next', {
            std_head_id: this.std_head_id,
            lines: this.scanLines,
        }).then(function (result) {
            if (result && result.warning) {
                self.do_warn(result.warning);
                return;
            }
            // Success: clear current lines and reset completion state.
            self.scanLines = [];
            self._renderScanLines();
            self.isComplete = false;
            self.$('.o_barcode_input_actions').addClass('d-none');
        });
    },

    _onEndSession: function (ev) {
        ev.preventDefault();
        var self = this;
        Session.rpc('/barcode_input/end_session', {
            std_head_id: this.std_head_id,
            lines: this.scanLines,
        }).then(function (result) {
            if (result && result.warning) {
                self.do_warn(result.warning);
                return;
            }
            // Optional: reset local state before navigating away.
            self.scanLines = [];
            self.isComplete = false;
            if (result && result.action) {
                self.do_action(result.action);
            } else {
                // Fallback: go back to scan page.
                self.do_action('barcode_input.action_barcode_input_scan_page');
            }
        });
    },
});

core.action_registry.add('barcode_input.result_page', BarcodeResultPage);

return {
    BarcodeResultPage: BarcodeResultPage,
};

});
