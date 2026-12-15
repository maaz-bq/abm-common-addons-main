odoo.define('bquick_geolocation.map_client_action', function (require) {
    'use strict';

    const AbstractAction = require('web.AbstractAction');
    const core = require('web.core');
    const rpc = require('web.rpc');
    const mapProvider = require('bquick_geolocation.map_provider');

    const _t = core._t;
    const DEFAULT_CENTER = {lat: 23.8103, lng: 90.4125};
    const DEFAULT_ZOOM = 6;

    /**
     * Generic map client action.
     *
     * Context inputs:
     * - map_title: string (optional)
     * - map_model: string (required) model to call
     * - map_method: string (required) method returning points
     * - map_kwargs: object (optional) kwargs passed to method
     * - map_company_id: number (optional) company for map provider / API key
     *
     * Point shape:
     *  {lat: Number, lon: Number, title: String, subtitle: String, record_id: Number}
     */
    const MapClientAction = AbstractAction.extend({
        template: 'bquick_geolocation.MapClientAction',

        init: function (parent, action) {
            this._super(parent, action);
            this.action = action || {};
            this._leafletMap = null;
            this._leafletMarkersLayer = null;
            this._googleMap = null;
            this._googleMarkers = [];
            this._googleInfoWindow = null;
            this.mapConfig = {
                provider: 'leaflet_osm',
                google_maps_api_key: false,
            };
            this._mapWarning = '';
        },

        willStart: function () {
            const ctx = (this.action && this.action.context) || {};
            this._title = ctx.map_title || _t('Map');
            this._model = ctx.map_model;
            this._method = ctx.map_method;
            this._kwargs = ctx.map_kwargs || {};
            this._companyId = ctx.map_company_id || false;
            return this._super.apply(this, arguments);
        },

        start: async function () {
            await this._super.apply(this, arguments);
            this.$('.o_bquick_map_title').text(this._title);
            await this._renderMap();
        },

        _subtitleFromContext: function () {
            const ctx = (this.action && this.action.context) || {};
            const model = ctx.map_model ? String(ctx.map_model) : '';
            const kwargs = ctx.map_kwargs || {};
            const parts = [];
            if (kwargs.visit_date) parts.push(String(kwargs.visit_date));
            if (model) parts.push(model);
            return parts.join(' • ');
        },

        _updateSubtitle: function () {
            const subtitle = this._subtitleFromContext();
            const $warning = this.$('.o_bquick_map_warning');
            const $subtitle = this.$('.o_bquick_map_subtitle_text');
            if (this._mapWarning) {
                $warning.removeClass('d-none').text(this._mapWarning);
                if (subtitle) {
                    $subtitle.text(' • ' + subtitle);
                } else {
                    $subtitle.text('');
                }
            } else {
                $warning.addClass('d-none').text('');
                $subtitle.text(subtitle);
            }
        },

        _mapWarningFromConfig: function (mapConfig) {
            if (mapConfig.provider === 'google_maps' && !mapConfig.google_maps_api_key) {
                return _t('Google Maps API key is not configured. Showing OpenStreetMap.');
            }
            return '';
        },

        _fetchMapConfig: function () {
            return rpc.query({
                model: 'bquick.geolocation',
                method: 'get_map_client_config',
                args: [this._companyId || false],
            }).guardedCatch(function () {
                return {
                    provider: 'leaflet_osm',
                    google_maps_api_key: false,
                };
            });
        },

        _fetchPoints: function () {
            if (!this._model || !this._method) {
                return Promise.resolve([]);
            }
            return rpc.query({
                model: this._model,
                method: this._method,
                args: [],
                kwargs: this._kwargs,
            }).then(function (result) {
                return Array.isArray(result) ? result : [];
            }).guardedCatch(function () {
                return [];
            });
        },

        _normalizedPoints: function (points) {
            const normalized = [];
            for (const p of points || []) {
                if (p.lat === undefined || p.lon === undefined) {
                    continue;
                }
                const lat = parseFloat(p.lat);
                const lon = parseFloat(p.lon);
                if (isNaN(lat) || isNaN(lon)) {
                    continue;
                }
                normalized.push({
                    lat: lat,
                    lon: lon,
                    title: p.title || '',
                    subtitle: p.subtitle || '',
                });
            }
            return normalized;
        },

        _popupHtml: function (title, subtitle) {
            return subtitle
                ? '<div><div style="font-weight:600;margin-bottom:2px;">' + _.escape(title) + '</div><div class="text-muted">' + _.escape(subtitle) + '</div></div>'
                : '<div style="font-weight:600;">' + _.escape(title) + '</div>';
        },

        _renderMap: async function () {
            this._setLoading(true);
            const results = await Promise.all([
                this._fetchPoints(),
                this._fetchMapConfig(),
            ]);
            const points = results[0];
            this.mapConfig = results[1];
            this._mapWarning = this._mapWarningFromConfig(this.mapConfig);
            this._updateSubtitle();
            this._setLoading(false);
            this._setCount(points.length);
            this.$('.o_bquick_map_empty').toggleClass('d-none', points.length > 0);

            const $container = this.$('.o_bquick_map_container');
            $container.empty();
            this._destroyMap();

            const normalized = this._normalizedPoints(points);
            const useGoogle = this.mapConfig.provider === 'google_maps' &&
                Boolean(this.mapConfig.google_maps_api_key);

            if (useGoogle) {
                await this._renderGoogleMap($container.get(0), normalized);
            } else {
                this._renderLeafletMap($container.get(0), normalized);
            }
        },

        _renderLeafletMap: function (container, points) {
            if (!container || typeof window.L === 'undefined') {
                return;
            }
            const L = window.L;

            this._leafletMap = L.map(container, {
                zoomControl: true,
                attributionControl: true,
            });

            L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
                maxZoom: 19,
                attribution: '&copy; OpenStreetMap contributors',
            }).addTo(this._leafletMap);

            this._leafletMarkersLayer = L.featureGroup().addTo(this._leafletMap);

            const bounds = [];
            for (const p of points) {
                const marker = L.circleMarker([p.lat, p.lon], {
                    radius: 7,
                    color: '#111827',
                    weight: 2,
                    fillColor: '#e11d48',
                    fillOpacity: 0.95,
                });
                marker.bindPopup(this._popupHtml(p.title, p.subtitle));
                marker.addTo(this._leafletMarkersLayer);
                bounds.push([p.lat, p.lon]);
            }

            if (bounds.length) {
                this._leafletMap.fitBounds(bounds, {padding: [30, 30]});
            } else {
                this._leafletMap.setView([DEFAULT_CENTER.lat, DEFAULT_CENTER.lng], DEFAULT_ZOOM);
            }
        },

        _loadGoogleMaps: function (apiKey) {
            return mapProvider.loadGoogleMaps(apiKey);
        },

        _renderGoogleMap: async function (container, points) {
            if (!container) {
                return;
            }

            let mapsApi;
            try {
                mapsApi = await this._loadGoogleMaps(this.mapConfig.google_maps_api_key);
            } catch (e) {
                this._mapWarning = _t('Could not load Google Maps. Showing OpenStreetMap instead.');
                this._updateSubtitle();
                this._renderLeafletMap(container, points);
                return;
            }

            const center = points.length
                ? {lat: points[0].lat, lng: points[0].lon}
                : DEFAULT_CENTER;

            this._googleMap = new mapsApi.Map(container, {
                center: center,
                zoom: points.length ? 12 : DEFAULT_ZOOM,
                mapTypeControl: true,
                streetViewControl: false,
                fullscreenControl: true,
            });
            this._googleInfoWindow = new mapsApi.InfoWindow();
            this._googleMarkers = [];

            const bounds = new mapsApi.LatLngBounds();
            for (const p of points) {
                const position = {lat: p.lat, lng: p.lon};
                const marker = new mapsApi.Marker({
                    map: this._googleMap,
                    position: position,
                    title: p.title || '',
                });
                marker.addListener('click', () => {
                    this._googleInfoWindow.setContent(this._popupHtml(p.title, p.subtitle));
                    this._googleInfoWindow.open({
                        anchor: marker,
                        map: this._googleMap,
                    });
                });
                this._googleMarkers.push(marker);
                bounds.extend(position);
            }

            if (points.length > 1) {
                this._googleMap.fitBounds(bounds, 30);
            } else if (points.length === 1) {
                this._googleMap.setCenter(bounds.getCenter());
                this._googleMap.setZoom(14);
            }
        },

        _setLoading: function (isLoading) {
            this.$('.o_bquick_map_loading').toggleClass('d-none', !isLoading);
        },

        _setCount: function (count) {
            this.$('.o_bquick_map_count').text(String(count || 0));
        },

        _destroyMap: function () {
            try {
                if (this._leafletMap) {
                    this._leafletMap.remove();
                }
            } catch (e) {
                // ignore
            }
            this._leafletMap = null;
            this._leafletMarkersLayer = null;

            if (this._googleMarkers) {
                for (const marker of this._googleMarkers) {
                    marker.setMap(null);
                }
            }
            this._googleMarkers = [];
            this._googleInfoWindow = null;
            this._googleMap = null;
        },

        destroy: function () {
            this._destroyMap();
            this._super.apply(this, arguments);
        },
    });

    core.action_registry.add('bquick_geolocation_map', MapClientAction);

    return MapClientAction;
});
