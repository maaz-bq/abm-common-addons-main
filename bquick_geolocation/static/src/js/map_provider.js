odoo.define('bquick_geolocation.map_provider', function (require) {
    'use strict';

    const rpc = require('web.rpc');

    const DEFAULT_CENTER = {lat: 23.8103, lng: 90.4125};

    function fetchMapConfig(companyId) {
        return rpc.query({
            model: 'bquick.geolocation',
            method: 'get_map_client_config',
            args: [companyId || false],
        }).guardedCatch(function () {
            return {
                provider: 'leaflet_osm',
                google_maps_api_key: false,
            };
        });
    }

    function usesGoogle(mapConfig) {
        return Boolean(
            mapConfig &&
            mapConfig.provider === 'google_maps' &&
            mapConfig.google_maps_api_key
        );
    }

    function loadGoogleMaps(apiKey) {
        apiKey = (apiKey || '').trim();
        if (!apiKey) {
            return Promise.reject(new Error('Missing Google Maps API key.'));
        }

        if (
            window.__bquickGoogleMapsApiKey === apiKey &&
            window.google &&
            window.google.maps
        ) {
            return Promise.resolve(window.google.maps);
        }

        return new Promise(function (resolve, reject) {
            const callbackName = 'bquickGoogleMapsInit_' + Date.now();
            const priorAuthFailure = window.gm_authFailure;

            window.gm_authFailure = function () {
                window.gm_authFailure = priorAuthFailure;
                reject(new Error('Google Maps authentication failed.'));
            };

            window[callbackName] = function () {
                delete window[callbackName];
                window.gm_authFailure = priorAuthFailure;
                if (window.google && window.google.maps) {
                    window.__bquickGoogleMapsApiKey = apiKey;
                    resolve(window.google.maps);
                } else {
                    reject(new Error('Google Maps failed to initialize.'));
                }
            };

            const script = document.createElement('script');
            script.async = true;
            script.defer = true;
            script.onerror = function () {
                delete window[callbackName];
                window.gm_authFailure = priorAuthFailure;
                reject(new Error('Failed to load Google Maps JavaScript API.'));
            };
            script.src = 'https://maps.googleapis.com/maps/api/js?key=' +
                encodeURIComponent(apiKey) +
                '&loading=async&callback=' +
                encodeURIComponent(callbackName);
            document.head.appendChild(script);
        });
    }

    function createLeafletMap(container, options) {
        const zoom = (options && options.zoom) || 6;
        const map = window.L.map(container, {
            zoomControl: true,
            attributionControl: true,
        });
        window.L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
            maxZoom: 19,
            attribution: '&copy; OpenStreetMap contributors',
        }).addTo(map);
        const markersLayer = window.L.featureGroup().addTo(map);
        map.setView([DEFAULT_CENTER.lat, DEFAULT_CENTER.lng], zoom);
        return {
            engine: 'leaflet',
            map: map,
            markersLayer: markersLayer,
            mapWarning: false,
        };
    }

    function createGoogleMap(container, mapsApi, options) {
        const zoom = (options && options.zoom) || 6;
        const googleMap = new mapsApi.Map(container, {
            center: DEFAULT_CENTER,
            zoom: zoom,
            mapTypeControl: true,
            streetViewControl: false,
            fullscreenControl: true,
        });
        return {
            engine: 'google',
            mapsApi: mapsApi,
            googleMap: googleMap,
            googleMarkers: [],
            googlePolylines: [],
            googleInfoWindow: new mapsApi.InfoWindow(),
            mapWarning: false,
        };
    }

    function createMap(container, mapConfig, options) {
        if (!container || typeof window.L === 'undefined') {
            return Promise.resolve(null);
        }
        if (usesGoogle(mapConfig)) {
            return loadGoogleMaps(mapConfig.google_maps_api_key).then(function (mapsApi) {
                try {
                    return createGoogleMap(container, mapsApi, options);
                } catch (e) {
                    container.innerHTML = '';
                    const leafletState = createLeafletMap(container, options);
                    leafletState.mapWarning = 'google_fallback';
                    return leafletState;
                }
            }).guardedCatch(function () {
                container.innerHTML = '';
                const leafletState = createLeafletMap(container, options);
                leafletState.mapWarning = 'google_fallback';
                return leafletState;
            });
        }
        return Promise.resolve(createLeafletMap(container, options));
    }

    function destroyMap(mapState) {
        if (!mapState) {
            return;
        }
        if (mapState.engine === 'leaflet' && mapState.map) {
            try {
                mapState.map.remove();
            } catch (e) {
                // ignore
            }
        }
        if (mapState.engine === 'google') {
            clearMarkers(mapState);
            mapState.googleMap = null;
            mapState.googleInfoWindow = null;
            mapState.mapsApi = null;
        }
    }

    function clearMarkers(mapState) {
        if (!mapState) {
            return;
        }
        if (mapState.engine === 'leaflet' && mapState.markersLayer) {
            mapState.markersLayer.clearLayers();
        }
        if (mapState.engine === 'google') {
            for (const marker of mapState.googleMarkers || []) {
                marker.setMap(null);
            }
            for (const polyline of mapState.googlePolylines || []) {
                polyline.setMap(null);
            }
            mapState.googleMarkers = [];
            mapState.googlePolylines = [];
            if (mapState.googleInfoWindow) {
                mapState.googleInfoWindow.close();
            }
        }
    }

    function setDefaultView(mapState, zoom) {
        if (!mapState) {
            return;
        }
        if (mapState.engine === 'leaflet' && mapState.map) {
            mapState.map.setView([DEFAULT_CENTER.lat, DEFAULT_CENTER.lng], zoom);
        } else if (mapState.engine === 'google' && mapState.googleMap) {
            mapState.googleMap.setCenter(DEFAULT_CENTER);
            mapState.googleMap.setZoom(zoom);
        }
    }

    function invalidateSize(mapState) {
        if (mapState && mapState.engine === 'leaflet' && mapState.map) {
            mapState.map.invalidateSize(true);
        }
    }

    function fitLatLngs(mapState, latLngPairs, padding) {
        if (!mapState || !latLngPairs || !latLngPairs.length) {
            setDefaultView(mapState, 6);
            return;
        }
        const pad = padding || 30;
        if (mapState.engine === 'leaflet' && mapState.map) {
            mapState.map.fitBounds(latLngPairs, {padding: [pad, pad]});
            return;
        }
        if (mapState.engine === 'google' && mapState.googleMap && mapState.mapsApi) {
            const bounds = new mapState.mapsApi.LatLngBounds();
            for (const pair of latLngPairs) {
                bounds.extend({lat: pair[0], lng: pair[1]});
            }
            mapState.googleMap.fitBounds(bounds, pad);
        }
    }

    return {
        DEFAULT_CENTER: DEFAULT_CENTER,
        fetchMapConfig: fetchMapConfig,
        usesGoogle: usesGoogle,
        loadGoogleMaps: loadGoogleMaps,
        createMap: createMap,
        destroyMap: destroyMap,
        clearMarkers: clearMarkers,
        setDefaultView: setDefaultView,
        invalidateSize: invalidateSize,
        fitLatLngs: fitLatLngs,
    };
});
