odoo.define('bquick_employee_geolocation.sr_current_location_dashboard', function (require) {
    'use strict';

    const AbstractAction = require('web.AbstractAction');
    const core = require('web.core');
    const rpc = require('web.rpc');
    const mapProvider = require('bquick_geolocation.map_provider');

    const _t = core._t;

    const SRCurrentLocationDashboard = AbstractAction.extend({
        template: 'bquick_employee_geolocation.SRCurrentLocationDashboard',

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
            this._selectedEmployeeIds = new Set();
        },

        start: async function () {
            await this._super.apply(this, arguments);
            await this._loadEmployees();
            this._initDefaultFilters();
            this._initSearchableMultiSelect();
            this._initAddressAutocomplete();
            await this._initMap();
            this._bindTooltipToggle();
            // Auto fetch on load (default date + current filters)
            await new Promise(function (resolve) { setTimeout(resolve, 0); });
            await this._onSubmit();
            return this;
        },

        _bindTooltipToggle: function () {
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

            this._selectedEmployeeIds = new Set();
            this.$('input.o_cvp_employee_ids').val('');
            this.$('input.o_cvp_searchable_input').val('');
            this._renderSelectedChips();

            this.$('input.o_cvp_map_address').val('');
            this.$('input.o_cvp_center_lat').val('');
            this.$('input.o_cvp_center_lon').val('');
            this._hideSuggestions();
        },

        _initMap: async function () {
            const $container = this.$('.o_bquick_map_container');
            $container.empty();
            mapProvider.destroyMap(this._mapState);
            this._mapConfig = await mapProvider.fetchMapConfig(false);
            this._mapState = await mapProvider.createMap($container.get(0), this._mapConfig, {zoom: 6});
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
            mapProvider.setDefaultView(this._mapState, 6);
        },

        _onSubmit: async function () {
            const date = (this.$('input.o_cvp_map_date').val() || '').trim();
            if (!date) {
                this.call('notification', 'notify', {
                    title: _t('Missing date'),
                    message: _t('Please select a date.'),
                    type: 'warning',
                });
                return;
            }

            this._setLoading(true);
            const points = await this._fetchPoints(date, Array.from(this._selectedEmployeeIds));
            this._setLoading(false);
            this._setCount(points.length);
            this._renderPoints(points);
        },

        _fetchPoints: function (visitDate, employeeIds) {
            return rpc.query({
                model: 'bquick.employee.location.track',
                method: 'get_current_location_map_points',
                args: [],
                kwargs: {
                    visit_date: visitDate,
                    employee_ids: employeeIds,
                },
            }).then(function (result) {
                return Array.isArray(result) ? result : [];
            }).guardedCatch(function () {
                return [];
            });
        },

        _clearMarkers: function () {
            mapProvider.clearMarkers(this._mapState);
        },

        _buildPopupHtml: function (p) {
            const title = p.title || '';
            const subtitle = p.location || p.subtitle || '';
            const empId = p.employee_id ? String(p.employee_id) : '';
            const avatarUrl = empId ? `/web/image/hr.employee/${encodeURIComponent(empId)}/image_128` : '';
            const detailText = _.escape(subtitle || '');
            return `<div class="o_bquick_map_popup">
                  ${avatarUrl ? `<img class="o_bquick_map_avatar" src="${avatarUrl}" alt=""/>` : ``}
                  <div class="o_bquick_map_popup_text">
                      <div class="o_bquick_map_popup_title">${_.escape(title)}</div>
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
            for (const p of points) {
                const lat = parseFloat(p.lat);
                const lon = parseFloat(p.lon);
                if (isNaN(lat) || isNaN(lon)) continue;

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

            if (bounds.length) {
                this._mapState.map.fitBounds(bounds, {padding: [30, 30]});
            } else {
                mapProvider.setDefaultView(this._mapState, 6);
            }
        },

        _renderPointsGoogle: function (points) {
            const mapsApi = this._mapState.mapsApi;
            const bounds = [];
            for (const p of points) {
                const lat = parseFloat(p.lat);
                const lon = parseFloat(p.lon);
                if (isNaN(lat) || isNaN(lon)) continue;

                const position = {lat: lat, lng: lon};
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

            if (bounds.length) {
                mapProvider.fitLatLngs(this._mapState, bounds, 30);
            } else {
                mapProvider.setDefaultView(this._mapState, 6);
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

        // Address autocomplete (reuses bquick.geolocation cache/provider)
        _initAddressAutocomplete: function () {
            const self = this;
            this._acTimer = null;
            this._acLastTerm = '';
            this._acSuggestions = [];

            const $input = this.$('input.o_cvp_map_address');
            $input.on('input', function () {
                const term = String($(this).val() || '').trim();
                self.$('input.o_cvp_center_lat').val('');
                self.$('input.o_cvp_center_lon').val('');
                self._debouncedAutocomplete(term);
            });

            $input.on('focus', function () {
                const term = String($(this).val() || '').trim();
                if (term && self._acSuggestions.length) {
                    self._showSuggestions();
                }
            });

            $input.on('keydown', function (e) {
                if (e.key === 'Escape') {
                    self._hideSuggestions();
                }
            });

            $(document).on('click.o_cvp_address_ac_cl', function (e) {
                if (!$(e.target).closest('.o_cvp_address_autocomplete').length) {
                    self._hideSuggestions();
                }
            });
        },

        _debouncedAutocomplete: function (term) {
            const self = this;
            const t = (term || '').trim();
            if (this._acTimer) {
                clearTimeout(this._acTimer);
            }
            if (!t || t.length < 3) {
                this._acSuggestions = [];
                this._hideSuggestions();
                return;
            }
            this._acTimer = setTimeout(function () {
                self._fetchSuggestions(t);
            }, 400);
        },

        _fetchSuggestions: function (term) {
            const self = this;
            this._acLastTerm = term;
            return rpc.query({
                model: 'bquick.geolocation',
                method: 'autocomplete_address',
                args: [],
                kwargs: {
                    query: term,
                    limit: 7,
                },
            }).then(function (res) {
                const list = Array.isArray(res) ? res : [];
                const currentTerm = String(self.$('input.o_cvp_map_address').val() || '').trim();
                if (currentTerm !== self._acLastTerm) {
                    return;
                }
                self._acSuggestions = list;
                self._renderSuggestions(list);
            }).guardedCatch(function () {
                self._acSuggestions = [];
                self._hideSuggestions();
            });
        },

        _renderSuggestions: function (suggestions) {
            const self = this;
            const $box = this.$('.o_cvp_address_suggestions');
            $box.empty();

            const list = Array.isArray(suggestions) ? suggestions : [];
            if (!list.length) {
                this._hideSuggestions();
                return;
            }

            for (const s of list.slice(0, 15)) {
                const dn = s.display_name || '';
                if (!dn) continue;
                const source = s.source === 'cache' ? _t('cached') : _t('nominatim');
                const placeId = s.place_id ? String(s.place_id) : '';
                const lat = (s.lat !== undefined && s.lat !== null) ? String(s.lat) : '';
                const lon = (s.lon !== undefined && s.lon !== null) ? String(s.lon) : '';
                $box.append(
                    `<div class="o_cvp_address_suggestion"
                          data-place-id="${_.escape(placeId)}"
                          data-lat="${_.escape(lat)}"
                          data-lon="${_.escape(lon)}"
                          data-display-name="${_.escape(dn)}">
                        <span>${_.escape(dn)}</span>
                        <span class="o_cvp_address_suggestion_source">(${_.escape(source)})</span>
                     </div>`
                );
            }

            $box.find('.o_cvp_address_suggestion').off('click').on('click', function (e) {
                e.preventDefault();
                e.stopPropagation();
                const $el = $(this);
                const dn = String($el.data('display-name') || '');
                const lat = String($el.data('lat') || '');
                const lon = String($el.data('lon') || '');
                const placeId = String($el.data('place-id') || '');

                self.$('input.o_cvp_map_address').val(dn);
                self.$('input.o_cvp_center_lat').val(lat);
                self.$('input.o_cvp_center_lon').val(lon);
                self._hideSuggestions();

                rpc.query({
                    model: 'bquick.geolocation',
                    method: 'cache_selected_suggestion',
                    args: [],
                    kwargs: {
                        suggestion: {
                            provider: 'nominatim',
                            place_id: placeId || false,
                            display_name: dn,
                            lat: lat,
                            lon: lon,
                        },
                    },
                }).guardedCatch(function () {
                    // best effort
                });
            });

            this._showSuggestions();
        },

        _showSuggestions: function () {
            this.$('.o_cvp_address_suggestions').removeClass('d-none');
        },

        _hideSuggestions: function () {
            this.$('.o_cvp_address_suggestions').addClass('d-none');
        },

        // Employees multiselect (same as customer_visit_plan dashboard)
        _initSearchableMultiSelect: function () {
            const self = this;
            const $container = this.$('.o_cvp_multi_select_container');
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

            $(document).on('click.o_cvp_multi_select', function (e) {
                if (!$(e.target).closest('.o_cvp_multi_select_container').length) {
                    $dropdown.addClass('d-none');
                }
            });
        },

        _renderEmployeeOptions: function (searchTerm) {
            const term = (searchTerm || '').toLowerCase();
            const $optionsWrap = this.$('.o_cvp_searchable_select_options');
            $optionsWrap.empty();

            const filtered = [];
            for (const emp of this._employeeOptions) {
                const name = (emp && emp.name) ? String(emp.name) : '';
                if (!term || name.toLowerCase().includes(term)) {
                    filtered.push(emp);
                }
            }

            for (const emp of filtered.slice(0, 300)) {
                const selected = this._selectedEmployeeIds.has(emp.id);
                $optionsWrap.append(
                    `<div class="o_cvp_searchable_option ${selected ? 'o_cvp_selected' : ''}" data-value="${emp.id}">
                        ${_.escape(emp.name || '')}
                    </div>`
                );
            }

            const self = this;
            $optionsWrap.find('.o_cvp_searchable_option').off('click').on('click', function (e) {
                e.stopPropagation();
                const value = parseInt(String($(this).data('value') || '0'), 10);
                if (!value) return;
                if (self._selectedEmployeeIds.has(value)) {
                    self._selectedEmployeeIds.delete(value);
                } else {
                    self._selectedEmployeeIds.add(value);
                }
                self.$('input.o_cvp_employee_ids').val(Array.from(self._selectedEmployeeIds).join(','));
                self._renderSelectedChips();
                self._renderEmployeeOptions(self.$('input.o_cvp_searchable_input').val());
            });
        },

        _renderSelectedChips: function () {
            const $wrap = this.$('.o_cvp_selected_chips');
            $wrap.empty();
            const ids = Array.from(this._selectedEmployeeIds);
            if (!ids.length) return;
            const byId = {};
            for (const emp of this._employeeOptions) {
                byId[emp.id] = emp.name || '';
            }
            for (const id of ids) {
                const name = byId[id] || String(id);
                $wrap.append(`<span class="badge badge-light mr-1 mb-1">${_.escape(name)}</span>`);
            }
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

    core.action_registry.add('bquick_sr_current_location_dashboard', SRCurrentLocationDashboard);

    return SRCurrentLocationDashboard;
});

