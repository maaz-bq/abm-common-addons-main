odoo.define('route_management.route_select_territory', function (require) {
"use strict";

var FormController = require('web.FormController');
var dialogs = require('web.view_dialogs');
var core = require('web.core');

var _t = core._t;

FormController.include({
    /**
     * Open the native SelectCreate territory picker on button click.
     * Domain is resolved server-side so zone-scoped managers never fall
     * back to an empty domain (which would list every territory).
     */
    _onButtonClicked: function (ev) {
        var attrs = ev.data && ev.data.attrs;
        if (this.modelName !== 'route.route' ||
                !attrs || attrs.name !== 'action_open_select_territory') {
            return this._super.apply(this, arguments);
        }

        var record = ev.data.record;
        if (record.data.state === 'validated') {
            return this._super.apply(this, arguments);
        }

        ev.stopPropagation();
        var self = this;
        this._disableButtons();

        var openPicker = function () {
            var rec = self.model.get(record.id);
            self._routeOpenTerritoryPicker(rec).always(function () {
                self._enableButtons();
            });
        };

        if (record.res_id) {
            openPicker();
            return;
        }

        this.saveRecord(this.handle, {stayInEdit: true})
            .then(openPicker)
            .guardedCatch(this._enableButtons.bind(this));
    },

    _routeOpenTerritoryPicker: function (record) {
        var self = this;
        return this._rpc({
            model: 'route.route',
            method: 'get_territory_picker_domain',
            args: [],
        }).then(function (domain) {
            new dialogs.SelectCreateDialog(self, {
                res_model: 'sale.territory',
                domain: domain || [],
                context: {
                    tree_view_ref: 'route_management.view_sale_territory_tree_route_select',
                    search_view_ref: 'route_management.view_sale_territory_search_route_select',
                },
                title: _t('Add: Sales Territory'),
                no_create: true,
                disable_multiple_selection: true,
                on_selected: function (records) {
                    if (!records || !records.length) {
                        return;
                    }
                    var selected = records[0];
                    var routeId = record.res_id;
                    if (!routeId) {
                        return self.model.notifyChanges(self.handle, {
                            sale_territory_id: {
                                id: selected.id,
                                display_name: selected.display_name || selected.name,
                            },
                        }).then(function () {
                            return self.update({});
                        });
                    }
                    return self._rpc({
                        model: 'route.route',
                        method: 'write',
                        args: [[routeId], {sale_territory_id: selected.id}],
                    }).then(function () {
                        return self.reload();
                    });
                },
            }).open();
        });
    },
});

});
