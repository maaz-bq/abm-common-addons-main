odoo.define('bquick_employee_geolocation.sr_movement_dashboard', function (require) {
    'use strict';

    const AbstractAction = require('web.AbstractAction');
    const core = require('web.core');
    const rpc = require('web.rpc');
    const mapProvider = require('bquick_geolocation.map_provider');

    const _t = core._t;

    const SRMovementDashboard = AbstractAction.extend({
        template: 'bquick_employee_geolocation.SRMovementDashboard',

        events: {
            'click .o_cvp_map_submit': '_onSubmit',
            'click .o_cvp_map_clear': '_onClear',
        },

        init: function (parent, action) {
            this._super(parent, action);
            this.action = action || {};
            this._mapState = null;
            this._mapConfig = null;
            this._employeeOptions = [];
        },

        start: async function () {
            await this._super.apply(this, arguments);
            await this._loadEmployees();
            this._initDefaultFilters();
            this._initSearchableSelect();
            await this._initMap();
            this._bindTooltipToggle();
            return this;
        },

        _bindTooltipToggle: function () {
            // Delegate tooltip expand/collapse clicks.
            // Leaflet tooltips live in the map container DOM.
            const self = this;
            $(document)
                .off('click.o_bquick_tt_toggle')
                .on('click.o_bquick_tt_toggle', '.o_bquick_tt_toggle', function (e) {
                    e.preventDefault();
                    e.stopPropagation();
                    const $tooltip = $(this).closest('.o_bquick_map_permanent_tooltip');
                    $tooltip.toggleClass('is-expanded');
                    const expanded = $tooltip.hasClass('is-expanded');
                    $(this).text(expanded ? _t('Less') : _t('More'));
                    // Best-effort: keep map layout stable after tooltip resize.
                    try {
                        if (self._mapState && self._mapState.engine === 'leaflet' && self._mapState.map) {
                            self._mapState.map.invalidateSize(false);
                        }
                    } catch (err) {
                        // ignore
                    }
                });
        },

        _initDefaultFilters: function () {
            const today = new Date();
            const yyyy = today.getFullYear();
            const mm = String(today.getMonth() + 1).padStart(2, '0');
            const dd = String(today.getDate()).padStart(2, '0');
            this.$('input.o_cvp_map_date').val(`${yyyy}-${mm}-${dd}`);
            this.$('input.o_cvp_searchable_input').val('');
            this.$('input.o_cvp_employee_id').val('');
            this._setSelectedEmployeeName('');
        },

        _initMap: async function () {
            const $container = this.$('.o_bquick_map_container');
            $container.empty();
            mapProvider.destroyMap(this._mapState);
            this._mapConfig = await mapProvider.fetchMapConfig(false);
            this._mapState = await mapProvider.createMap($container.get(0), this._mapConfig, {zoom: 5});
            if (this._mapState && this._mapState.mapWarning === 'google_fallback') {
                this._notifyGoogleFallback();
            }
            this._setEmpty(true);
            const self = this;
            setTimeout(function () {
                mapProvider.invalidateSize(self._mapState);
            }, 0);
        },

        _loadEmployees: function () {
            const self = this;
            return rpc.query({
                model: 'hr.employee',
                method: 'search_read',
                args: [[]],
                kwargs: {
                    fields: ['name'],
                    limit: 2000,
                },
            }).then(function (employees) {
                const list = employees || [];
                list.sort(function (a, b) {
                    const an = (a && a.name ? String(a.name) : '').toLowerCase();
                    const bn = (b && b.name ? String(b.name) : '').toLowerCase();
                    return an.localeCompare(bn);
                });
                self._employeeOptions = list;
            }).guardedCatch(function () {
                self._employeeOptions = [];
            });
        },

        _onClear: function () {
            this._initDefaultFilters();
            this._renderEmployeeOptions('');
            mapProvider.clearMarkers(this._mapState);
            this._setCount(0);
            this._setEmpty(true);
            mapProvider.setDefaultView(this._mapState, 5);
        },

        _onSubmit: async function () {
            const date = (this.$('input.o_cvp_map_date').val() || '').trim();
            const employeeId = (this.$('input.o_cvp_employee_id').val() || '').trim();
            if (!date || !employeeId) {
                this.call('notification', 'notify', {
                    title: _t('Missing filters'),
                    message: _t('Please select a date and an employee.'),
                    type: 'warning',
                });
                return;
            }

            this._setSelectedEmployeeName(this._getSelectedEmployeeName());
            this._setLoading(true);
            const points = await this._fetchPoints(date, employeeId);
            this._setLoading(false);
            this._setCount(points.length);
            this._renderPoints(points);
        },

        _getSelectedEmployeeName: function () {
            const val = (this.$('input.o_cvp_searchable_input').val() || '').trim();
            if (val) return val;
            const selectedId = (this.$('input.o_cvp_employee_id').val() || '').trim();
            if (!selectedId) return '';
            for (const emp of (this._employeeOptions || [])) {
                if (String(emp.id) === String(selectedId)) {
                    return emp.name || '';
                }
            }
            return '';
        },

        _setSelectedEmployeeName: function (name) {
            const n = (name || '').trim();
            this.$('.o_cvp_movement_employee_name').text(n ? `— ${n}` : '');
        },

        _fetchPoints: function (visitDate, employeeId) {
            return rpc.query({
                model: 'bquick.employee.location.track',
                method: 'get_employee_day_map_points',
                args: [],
                kwargs: {
                    visit_date: visitDate,
                    employee_id: parseInt(employeeId, 10),
                },
            }).then(function (result) {
                return Array.isArray(result) ? result : [];
            }).guardedCatch(function () {
                return [];
            });
        },

        _initSearchableSelect: function () {
            const self = this;
            const $container = this.$('.o_cvp_searchable_select_container');
            const $input = $container.find('.o_cvp_searchable_input');
            const $dropdown = $container.find('.o_cvp_searchable_select_dropdown');

            this._renderEmployeeOptions('');

            $input.on('click', function (e) {
                e.stopPropagation();
                $dropdown.toggleClass('d-none');
            });

            $input.on('focus', function () {
                $dropdown.removeClass('d-none');
            });

            $input.on('input', function () {
                const term = String($(this).val() || '').toLowerCase();
                self._renderEmployeeOptions(term);
                $dropdown.removeClass('d-none');
            });

            $(document).on('click.o_cvp_searchable_select', function (e) {
                if (!$(e.target).closest('.o_cvp_searchable_select_container').length) {
                    $dropdown.addClass('d-none');
                }
            });
        },

        _renderEmployeeOptions: function (searchTerm) {
            const term = (searchTerm || '').toLowerCase();
            const $optionsWrap = this.$('.o_cvp_searchable_select_options');
            const selectedId = (this.$('input.o_cvp_employee_id').val() || '').trim();

            $optionsWrap.empty();
            $optionsWrap.append(
                `<div class="o_cvp_searchable_option ${selectedId ? '' : 'o_cvp_selected'}" data-value="">${_.escape(_t('Select an employee'))}</div>`
            );

            const filtered = [];
            for (const emp of this._employeeOptions) {
                const name = (emp && emp.name) ? String(emp.name) : '';
                if (!term || name.toLowerCase().includes(term)) {
                    filtered.push(emp);
                }
            }

            for (const emp of filtered.slice(0, 300)) {
                const isSel = selectedId && String(emp.id) === String(selectedId);
                $optionsWrap.append(
                    `<div class="o_cvp_searchable_option ${isSel ? 'o_cvp_selected' : ''}" data-value="${emp.id}">${_.escape(emp.name || '')}</div>`
                );
            }

            const self = this;
            $optionsWrap.find('.o_cvp_searchable_option').off('click').on('click', function (e) {
                e.stopPropagation();
                const value = String($(this).data('value') || '');
                const text = $(this).text().trim();
                self.$('input.o_cvp_employee_id').val(value);
                self.$('input.o_cvp_searchable_input').val(value ? text : '');
                self._setSelectedEmployeeName(value ? text : '');
                self.$('.o_cvp_searchable_select_dropdown').addClass('d-none');
                self._renderEmployeeOptions(self.$('input.o_cvp_searchable_input').val());
            });
        },

        _clearMarkers: function () {
            mapProvider.clearMarkers(this._mapState);
        },

        _buildPopupHtml: function (p) {
            const title = p.title || '';
            const seq = (p.seq !== undefined && p.seq !== null) ? String(p.seq) : '';
            const timeText = p.time || '';
            const location = p.location || '';
            const subtitle = p.subtitle || '';
            const empId = p.employee_id ? String(p.employee_id) : '';
            const avatarUrl = empId ? `/web/image/hr.employee/${encodeURIComponent(empId)}/image_128` : '';
            const subtitleLine = (timeText || location)
                ? [timeText, location].filter(Boolean).join(' - ')
                : subtitle;
            const popupTitle = seq ? `#${_.escape(seq)} ${_.escape(title)}` : _.escape(title);
            const detailText = _.escape(subtitleLine || '');
            return `<div class="o_bquick_map_popup">
                  ${avatarUrl ? `<img class="o_bquick_map_avatar" src="${avatarUrl}" alt=""/>` : ``}
                  <div class="o_bquick_map_popup_text">
                      <div class="o_bquick_map_popup_title">${popupTitle}</div>
                      ${detailText ? `<div class="o_bquick_tt_details text-muted">${detailText}</div>` : ``}
                      ${detailText ? `<a href="#" class="o_bquick_tt_toggle text-muted">${_.escape(_t('More'))}</a>` : ``}
                  </div>
               </div>`;
        },

        _renderPointsLeaflet: function (points) {
            const L = window.L;
            const icon = L.icon({
                iconUrl: '/bquick_geolocation/static/src/img/map_marker.png',
                iconSize: [34, 34],
                iconAnchor: [17, 32],
                popupAnchor: [0, -30],
                tooltipAnchor: [0, -28],
            });

            const bounds = [];
            const pathLatLngs = [];
            for (const p of points) {
                const lat = parseFloat(p.lat);
                const lon = parseFloat(p.lon);
                if (isNaN(lat) || isNaN(lon)) continue;

                pathLatLngs.push([lat, lon]);
                const marker = L.marker([lat, lon], {icon: icon});
                const popupHtml = this._buildPopupHtml(p);
                marker.bindTooltip(popupHtml, {
                    permanent: true,
                    interactive: true,
                    direction: 'top',
                    offset: [0, -10],
                    opacity: 0.95,
                    className: 'o_bquick_map_permanent_tooltip',
                });
                marker.bindPopup(popupHtml);
                marker.addTo(this._mapState.markersLayer);
                bounds.push([lat, lon]);
            }

            if (pathLatLngs.length >= 2) {
                L.polyline(pathLatLngs, {
                    color: '#000000',
                    weight: 8,
                    opacity: 1.0,
                    lineCap: 'square',
                    lineJoin: 'miter',
                }).addTo(this._mapState.markersLayer);
                const line = L.polyline(pathLatLngs, {
                    color: '#000000',
                    weight: 6,
                    opacity: 1.0,
                    lineCap: 'square',
                    lineJoin: 'miter',
                }).addTo(this._mapState.markersLayer);

                if (typeof L.polylineDecorator === 'function' && L.Symbol && L.Symbol.arrowHead) {
                    try {
                        L.polylineDecorator(line, {
                            patterns: [
                                {
                                    offset: 20,
                                    repeat: 60,
                                    symbol: L.Symbol.arrowHead({
                                        pixelSize: 22,
                                        headAngle: 60,
                                        polygon: true,
                                        pathOptions: {
                                            color: '#000000',
                                            weight: 6,
                                            opacity: 1.0,
                                            fill: true,
                                            fillColor: '#000000',
                                            fillOpacity: 1.0,
                                        },
                                    }),
                                },
                            ],
                        }).addTo(this._mapState.markersLayer);
                    } catch (e) {
                        // best effort
                    }
                }
            }

            if (bounds.length) {
                this._mapState.map.fitBounds(bounds, {padding: [40, 40]});
                try {
                    const z = this._mapState.map.getZoom();
                    if (typeof z === 'number') {
                        this._mapState.map.setZoom(Math.max(1, z - 1));
                    }
                } catch (e) {
                    // ignore
                }
            } else {
                mapProvider.setDefaultView(this._mapState, 5);
            }
        },

        _renderPointsGoogle: function (points) {
            const mapsApi = this._mapState.mapsApi;
            const bounds = [];
            const pathLatLngs = [];
            for (const p of points) {
                const lat = parseFloat(p.lat);
                const lon = parseFloat(p.lon);
                if (isNaN(lat) || isNaN(lon)) continue;

                const position = {lat: lat, lng: lon};
                pathLatLngs.push(position);
                const popupHtml = this._buildPopupHtml(p);
                const marker = new mapsApi.Marker({
                    map: this._mapState.googleMap,
                    position: position,
                    title: p.title || '',
                    icon: {
                        url: '/bquick_geolocation/static/src/img/map_marker.png',
                        scaledSize: new mapsApi.Size(34, 34),
                        anchor: new mapsApi.Point(17, 32),
                    },
                });
                marker.addListener('click', () => {
                    this._mapState.googleInfoWindow.setContent(popupHtml);
                    this._mapState.googleInfoWindow.open({
                        anchor: marker,
                        map: this._mapState.googleMap,
                    });
                });
                this._mapState.googleMarkers.push(marker);
                bounds.push([lat, lon]);
            }

            if (pathLatLngs.length >= 2) {
                const polyline = new mapsApi.Polyline({
                    path: pathLatLngs,
                    strokeColor: '#000000',
                    strokeOpacity: 1.0,
                    strokeWeight: 6,
                    map: this._mapState.googleMap,
                });
                this._mapState.googlePolylines.push(polyline);
            }

            if (bounds.length) {
                mapProvider.fitLatLngs(this._mapState, bounds, 40);
            } else {
                mapProvider.setDefaultView(this._mapState, 5);
            }
        },

        _renderPoints: function (points) {
            this._clearMarkers();
            this._setEmpty(points.length === 0);
            if (!this._mapState) {
                return;
            }
            if (this._mapState.engine === 'google') {
                this._renderPointsGoogle(points);
            } else {
                this._renderPointsLeaflet(points);
            }

            const self = this;
            setTimeout(function () {
                mapProvider.invalidateSize(self._mapState);
            }, 0);
        },

        _setLoading: function (isLoading) {
            this.$('.o_bquick_map_loading').toggleClass('d-none', !isLoading);
        },

        _setEmpty: function (isEmpty) {
            this.$('.o_bquick_map_empty').toggleClass('d-none', !isEmpty);
        },

        _setCount: function (count) {
            this.$('.o_bquick_map_count').text(String(count || 0));
        },

        _notifyGoogleFallback: function () {
            this.call('notification', 'notify', {
                title: _t('Google Maps unavailable'),
                message: _t(
                    'Could not load Google Maps for this company. Showing OpenStreetMap instead. ' +
                    'Check that Maps JavaScript API is enabled, billing is active, and the API key allows this site.'
                ),
                type: 'warning',
                sticky: false,
            });
        },

        destroy: function () {
            mapProvider.destroyMap(this._mapState);
            this._mapState = null;
            this._super.apply(this, arguments);
        },
    });

    core.action_registry.add('bquick_sr_movement_dashboard', SRMovementDashboard);

    return SRMovementDashboard;
});

