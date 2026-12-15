odoo.define('vat_management_report.VatOpsDashboard', function (require) {
"use strict";

var AbstractAction = require('web.AbstractAction');
var ajax = require('web.ajax');
var core = require('web.core');
var QWeb = core.qweb;
var _t = core._t;

function firstDayOfMonth() {
    var d = new Date();
    var month = ('0' + (d.getMonth() + 1)).slice(-2);
    return d.getFullYear() + '-' + month + '-01';
}

function todayIso() {
    var d = new Date();
    var month = ('0' + (d.getMonth() + 1)).slice(-2);
    var day = ('0' + d.getDate()).slice(-2);
    return d.getFullYear() + '-' + month + '-' + day;
}

/**
 * Shared client-action base for sale/purchase VAT ops dashboards.
 * xmlDependencies forces QWeb templates to load even when the webclient
 * qweb bundle is stale (common cause of "menu click does nothing").
 */
var VatOpsDashboardBase = AbstractAction.extend({
    template: 'VatOpsDashboardMain',
    hasControlPanel: true,
    xmlDependencies: [
        '/vat_management_report/static/src/xml/vat_ops_dashboard.xml',
    ],
    cssLibs: [
        '/vat_management_report/static/src/css/vat_ops_dashboard.css',
    ],
    events: {
        'click .bq-vat-dash-refresh': '_onRefresh',
        'click .bq-vat-dash-clear': '_onClear',
        'click .bq-vat-dash-tile': '_onTileClick',
    },
    // Subclasses set rpcMethod before/through init.
    rpcMethod: null,

    init: function (parent, action, options) {
        this._super.apply(this, arguments);
        this.action = action || {};
        this.filters = {
            date_from: firstDayOfMonth(),
            date_to: todayIso(),
            company_id: false,
        };
        this.dashboardData = null;
        if (action && (action.display_name || action.name)) {
            this._title = action.display_name || action.name;
        }
    },

    // Do NOT load KPI/table data here — Refresh only.
    start: function () {
        var self = this;
        return this._super.apply(this, arguments).then(function () {
            try {
                if (!QWeb.has_template('VatOpsDashboardMain') ||
                    !QWeb.has_template('VatOpsDashboardFilters')) {
                    // Last-resort reload if templates still missing after xmlDependencies.
                    return ajax.loadXML(
                        '/vat_management_report/static/src/xml/vat_ops_dashboard.xml',
                        QWeb
                    ).then(function () {
                        self._renderShell();
                    });
                }
                self._renderShell();
            } catch (err) {
                console.error('VAT ops dashboard failed to start', err);
                self.do_warn(
                    _t('VAT Dashboard'),
                    _t('Could not open the dashboard. Hard-refresh the browser (Ctrl+Shift+R) and try again.')
                );
            }
        });
    },

    _renderShell: function () {
        this._renderFilters();
        this._renderEmptyState();
    },

    _renderFilters: function () {
        this.$('.bq-vat-dash-filters').html(
            QWeb.render('VatOpsDashboardFilters', {widget: this})
        );
    },

    _renderEmptyState: function () {
        this.$('.bq-vat-dash-body').html(QWeb.render('VatOpsDashboardEmpty', {}));
    },

    _renderLoading: function () {
        this.$('.bq-vat-dash-body').html(
            QWeb.render('VatOpsDashboardLoading', {})
        );
    },

    _renderTiles: function () {
        this.$('.bq-vat-dash-body').html(
            QWeb.render('VatOpsDashboardTiles', {widget: this})
        );
    },

    _collectFilters: function () {
        this.filters.date_from = this.$('.bq-vat-dash-date-from').val() || false;
        this.filters.date_to = this.$('.bq-vat-dash-date-to').val() || false;
    },

    _onRefresh: function (ev) {
        ev.preventDefault();
        var self = this;
        if (!this.rpcMethod) {
            this.do_warn(_t('VAT Dashboard'), _t('Dashboard is not configured.'));
            return;
        }
        this._collectFilters();
        this._renderLoading();
        return this._rpc({
            model: 'vat.ops.dashboard',
            method: this.rpcMethod,
            args: [this.filters],
        }).then(function (data) {
            self.dashboardData = data;
            self._renderTiles();
        }).guardedCatch(function () {
            if (self.dashboardData) {
                self._renderTiles();
            } else {
                self._renderEmptyState();
            }
            self.do_warn(_t('Dashboard'), _t('Failed to load dashboard data.'));
        });
    },

    _onClear: function (ev) {
        ev.preventDefault();
        this.filters = {
            date_from: firstDayOfMonth(),
            date_to: todayIso(),
            company_id: false,
        };
        this.dashboardData = null;
        this._renderShell();
    },

    _onTileClick: function (ev) {
        var key = this.$(ev.currentTarget).data('tile-key');
        if (!this.dashboardData || !this.dashboardData.tiles) {
            return;
        }
        var tiles = this.dashboardData.tiles;
        var tile = null;
        for (var i = 0; i < tiles.length; i++) {
            if (tiles[i].key === key) {
                tile = tiles[i];
                break;
            }
        }
        if (tile && tile.action) {
            this.do_action(tile.action);
        }
    },
});

var SaleDashboard = VatOpsDashboardBase.extend({
    rpcMethod: 'get_sale_dashboard_data',
});

var PurchaseDashboard = VatOpsDashboardBase.extend({
    rpcMethod: 'get_purchase_dashboard_data',
});

core.action_registry.add('vat_sale_ops_dashboard', SaleDashboard);
core.action_registry.add('vat_purchase_ops_dashboard', PurchaseDashboard);

return {
    SaleDashboard: SaleDashboard,
    PurchaseDashboard: PurchaseDashboard,
};
});
