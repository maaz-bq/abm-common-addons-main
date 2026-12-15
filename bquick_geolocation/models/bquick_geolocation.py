# Copyright 2026
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import logging
import re

from datetime import timedelta

import requests

from odoo import api, fields, models

_logger = logging.getLogger(__name__)

NOMINATIM_REVERSE_URL = 'https://nominatim.openstreetmap.org/reverse.php'
NOMINATIM_SEARCH_URL = 'https://nominatim.openstreetmap.org/search'
GOOGLE_GEOCODE_URL = "https://maps.googleapis.com/maps/api/geocode/json"
GOOGLE_PLACE_DETAILS_URL = "https://maps.googleapis.com/maps/api/place/details/json"
GOOGLE_NEARBY_SEARCH_URL = "https://maps.googleapis.com/maps/api/place/nearbysearch/json"

_GOOGLE_PLUS_CODE_PREFIX_RE = re.compile(
    r'^[A-Z0-9]{2,}\+[A-Z0-9]{2,}',
    re.IGNORECASE,
)
# Prefer POI/establishment before bare routes so factories win over "Unnamed Road".
_GOOGLE_REVERSE_PREFERRED_TYPES = (
    'establishment',
    'point_of_interest',
    'street_address',
    'premise',
    'subpremise',
    'route',
    'sublocality',
    'neighborhood',
)
_GOOGLE_POI_TYPES = frozenset({'establishment', 'point_of_interest'})
_GOOGLE_DISPLAY_COMPONENT_ORDER = (
    'establishment',
    'route',
    'sublocality_level_1',
    'sublocality_level_2',
    'sublocality',
    'neighborhood',
    'locality',
    'postal_code',
    'administrative_area_level_2',
    'country',
)
_GOOGLE_NEARBY_RADIUS_METERS = 75


class BquickGeolocation(models.AbstractModel):
    _name = 'bquick.geolocation'
    _description = 'Geolocation helpers (reverse geocoding)'

    @api.model
    def _default_nominatim_user_agent_from_company(self):
        """Nominatim requires a real User-Agent; use current company name and email."""
        company = self.env.company.sudo()
        name = (company.name or '').strip() or 'Odoo'
        email = (company.email or '').strip()
        if email:
            return '%s (%s)' % (name, email)
        return name

    @api.model
    def _get_nominatim_user_agent(self):
        param = self.env['ir.config_parameter'].sudo().get_param(
            'bquick_geolocation.nominatim_user_agent'
        )
        return (param or '').strip() or self._default_nominatim_user_agent_from_company()

    @api.model
    def _resolve_map_company(self, company=None):
        if company:
            return company.sudo()
        return self.env.company.sudo()

    @api.model
    def reverse_geocode(self, latitude, longitude, company=None, timeout=15):
        """Reverse geocode using the company's configured map provider."""
        company = self._resolve_map_company(company)
        provider = (company.bquick_map_provider or 'leaflet_osm').strip()
        if provider == 'google_maps':
            return self.reverse_geocode_google(
                latitude, longitude, company=company, timeout=timeout
            )
        return self.reverse_geocode_nominatim(latitude, longitude, timeout=timeout)

    @api.model
    def reverse_geocode_nominatim(self, latitude, longitude, timeout=15):
        """Call OpenStreetMap Nominatim reverse API.

        :return: dict with keys:
            - ``display_name`` (str|False): human-readable address when successful
            - ``city`` (str|False): best-effort city/town/village when available
            - ``country_name`` (str|False): country name when available
            - ``error`` (str|False): error message when lookup failed (HTTP, parse, etc.)
        """
        try:
            lat = float(latitude)
            lon = float(longitude)
        except (TypeError, ValueError):
            return {'display_name': False, 'error': 'Invalid latitude or longitude.'}

        params = {
            'lat': lat,
            'lon': lon,
            'zoom': 18,
            'format': 'jsonv2',
        }
        headers = {
            'User-Agent': self._get_nominatim_user_agent(),
            'Accept-Language': 'en',
        }
        try:
            response = requests.get(
                NOMINATIM_REVERSE_URL,
                params=params,
                headers=headers,
                timeout=timeout,
            )
        except requests.exceptions.Timeout as e:
            _logger.warning('Nominatim reverse geocode timeout: %s', e)
            return {'display_name': False, 'error': 'Request timeout.'}
        except requests.exceptions.RequestException as e:
            _logger.warning('Nominatim reverse geocode request error: %s', e)
            return {'display_name': False, 'error': str(e)}

        if response.status_code == 429:
            return {'display_name': False, 'error': 'Rate limited (HTTP 429).'}

        if response.status_code != 200:
            return {
                'display_name': False,
                'error': 'HTTP %s' % response.status_code,
            }

        try:
            data = response.json()
        except ValueError:
            return {
                'display_name': False,
                'city': False,
                'country_name': False,
                'error': 'Invalid JSON response.',
            }

        display_name = data.get('display_name') or False
        address = data.get('address') or {}
        city = (
            address.get('city')
            or address.get('town')
            or address.get('village')
            or address.get('municipality')
            or address.get('county')
            or False
        )
        country_name = address.get('country') or False

        if display_name or city or country_name:
            return {
                'display_name': display_name,
                'city': city,
                'country_name': country_name,
                'error': False,
            }

        return {
            'display_name': False,
            'city': False,
            'country_name': False,
            'error': 'No address in response.',
        }

    @api.model
    def _get_google_maps_api_key(self, company=None):
        company = self._resolve_map_company(company)
        return company.get_google_maps_api_key()

    @api.model
    def _google_formatted_address_is_plus_code(self, formatted_address):
        address = (formatted_address or '').strip()
        if not address:
            return False
        return bool(_GOOGLE_PLUS_CODE_PREFIX_RE.match(address.split(',')[0].strip()))

    @api.model
    def _google_result_is_pure_plus_code(self, result):
        return (result.get('types') or []) == ['plus_code']

    @api.model
    def _google_result_is_poi(self, result):
        types = set(result.get('types') or [])
        return bool(types & _GOOGLE_POI_TYPES)

    @api.model
    def _google_is_weak_route_label(self, display_name):
        text = (display_name or '').strip().lower()
        if not text:
            return True
        first = text.split(',')[0].strip()
        return first in {'unnamed road', 'unnamed road bangladesh'} or first.startswith(
            'unnamed road'
        )

    @api.model
    def _google_build_display_from_components(self, result):
        """Build a readable address from Google components, skipping plus_code."""
        by_type = {}
        for component in result.get('address_components') or []:
            types = [t for t in (component.get('types') or []) if t != 'plus_code']
            if not types:
                continue
            name = (component.get('long_name') or '').strip()
            if not name:
                continue
            for typ in types:
                by_type.setdefault(typ, name)

        parts = []
        for kind in _GOOGLE_DISPLAY_COMPONENT_ORDER:
            name = by_type.get(kind)
            if name and name not in parts:
                parts.append(name)

        if 'locality' in by_type and 'postal_code' in by_type:
            locality_postal = '%s %s' % (by_type['locality'], by_type['postal_code'])
            rebuilt = []
            for part in parts:
                if part == by_type['postal_code']:
                    continue
                if part == by_type['locality']:
                    rebuilt.append(locality_postal)
                else:
                    rebuilt.append(part)
            parts = rebuilt

        return ', '.join(parts) if parts else False

    @api.model
    def _google_display_name_from_result(self, result):
        formatted = (result.get('formatted_address') or '').strip()
        if formatted and not self._google_formatted_address_is_plus_code(formatted):
            return formatted
        return self._google_build_display_from_components(result)

    @api.model
    def _google_pick_reverse_geocode_result(self, results):
        """Pick the best Google reverse-geocode result.

        Prefer POI/establishment over bare routes. Plus-code-only formatted
        addresses are skipped for street/route picks, but POI rows may still be
        selected (Places Details will resolve the business name).
        """
        preferred = None
        display_name = False

        for wanted in _GOOGLE_REVERSE_PREFERRED_TYPES:
            for result in results:
                types = result.get('types') or []
                if wanted not in types:
                    continue
                if self._google_result_is_pure_plus_code(result):
                    continue
                is_poi = self._google_result_is_poi(result)
                formatted = result.get('formatted_address')
                if (
                    not is_poi
                    and self._google_formatted_address_is_plus_code(formatted)
                ):
                    continue
                candidate = self._google_display_name_from_result(result)
                if wanted == 'route' and self._google_is_weak_route_label(candidate):
                    continue
                if not candidate and not is_poi:
                    continue
                preferred = result
                display_name = candidate or False
                break
            if preferred:
                break

        if not preferred:
            for result in results:
                if self._google_result_is_pure_plus_code(result):
                    continue
                candidate = self._google_display_name_from_result(result)
                if candidate and not self._google_is_weak_route_label(candidate):
                    preferred = result
                    display_name = candidate
                    break

        if not preferred and results:
            preferred = results[0]
            display_name = self._google_display_name_from_result(preferred) or (
                preferred.get('formatted_address') or False
            )

        location_types = (preferred.get('types') or []) if preferred else []
        location_type = next(
            (t for t in _GOOGLE_REVERSE_PREFERRED_TYPES if t in location_types),
            location_types[0] if location_types else False,
        )
        return preferred, display_name, location_type

    @api.model
    def _google_pick_poi_place_id(self, results):
        """Return the best Geocoding ``place_id`` suitable for Places Details."""
        for result in results or []:
            if not self._google_result_is_poi(result):
                continue
            place_id = (result.get('place_id') or '').strip()
            # Stable Places ids look like ChIJ…; skip encoded Plus Code ids.
            if place_id.startswith('ChIJ'):
                return place_id
        return False

    @api.model
    def _google_http_get_json(self, url, params, timeout=15):
        try:
            response = requests.get(url, params=params, timeout=timeout)
        except requests.exceptions.Timeout as e:
            _logger.warning('Google Maps request timeout (%s): %s', url, e)
            return False, 'Request timeout.'
        except requests.exceptions.RequestException as e:
            _logger.warning('Google Maps request error (%s): %s', url, e)
            return False, str(e)
        if response.status_code != 200:
            return False, 'HTTP %s' % response.status_code
        try:
            return response.json(), False
        except ValueError:
            return False, 'Invalid JSON response.'

    @api.model
    def _google_place_details(self, place_id, api_key, timeout=15):
        """Fetch Places Details for a Geocoding ``place_id``."""
        if not place_id or not api_key:
            return False
        data, error = self._google_http_get_json(
            GOOGLE_PLACE_DETAILS_URL,
            {
                'place_id': place_id,
                'fields': 'name,formatted_address,types,business_status,geometry',
                'key': api_key,
                'language': 'en',
            },
            timeout=timeout,
        )
        if error or not data:
            if error:
                _logger.info('Google Place Details failed for %s: %s', place_id, error)
            return False
        status = data.get('status')
        if status != 'OK':
            _logger.info(
                'Google Place Details status %s for %s: %s',
                status,
                place_id,
                data.get('error_message') or '',
            )
            return False
        result = data.get('result') or {}
        name = (result.get('name') or '').strip()
        if not name:
            return False
        return {
            'name': name,
            'formatted_address': (result.get('formatted_address') or '').strip() or False,
            'types': result.get('types') or [],
            'place_id': place_id,
        }

    @api.model
    def _google_nearby_place(self, latitude, longitude, api_key, timeout=15):
        """Nearby Search for the closest named establishment."""
        if not api_key:
            return False
        data, error = self._google_http_get_json(
            GOOGLE_NEARBY_SEARCH_URL,
            {
                'location': '%s,%s' % (latitude, longitude),
                'radius': _GOOGLE_NEARBY_RADIUS_METERS,
                'type': 'establishment',
                'key': api_key,
                'language': 'en',
            },
            timeout=timeout,
        )
        if error or not data:
            if error:
                _logger.info('Google Nearby Search failed: %s', error)
            return False
        status = data.get('status')
        if status not in ('OK', 'ZERO_RESULTS'):
            _logger.info(
                'Google Nearby Search status %s: %s',
                status,
                data.get('error_message') or '',
            )
            return False
        results = data.get('results') or []
        if not results:
            return False

        def _distance_key(item):
            loc = (item.get('geometry') or {}).get('location') or {}
            try:
                dlat = float(loc.get('lat')) - float(latitude)
                dlng = float(loc.get('lng')) - float(longitude)
            except (TypeError, ValueError):
                return 1e9
            return (dlat * dlat) + (dlng * dlng)

        for item in sorted(results, key=_distance_key):
            name = (item.get('name') or '').strip()
            if not name:
                continue
            return {
                'name': name,
                'formatted_address': (
                    (item.get('vicinity') or item.get('formatted_address') or '').strip()
                    or False
                ),
                'types': item.get('types') or [],
                'place_id': (item.get('place_id') or '').strip() or False,
            }
        return False

    @api.model
    def _google_enrich_place_name(
        self, results, latitude, longitude, api_key, timeout=15
    ):
        """Resolve a human business/POI name via Places Details, then Nearby."""
        place_id = self._google_pick_poi_place_id(results)
        if place_id:
            details = self._google_place_details(place_id, api_key, timeout=timeout)
            if details:
                return details
        return self._google_nearby_place(
            latitude, longitude, api_key, timeout=timeout
        )

    @api.model
    def _google_compose_display_with_place(
        self, place_name, display_name, city=None, country_name=None
    ):
        """Prefer ``Place Name, locality`` over Plus Code / Unnamed Road labels."""
        place_name = (place_name or '').strip()
        if not place_name:
            return display_name
        if display_name and not self._google_formatted_address_is_plus_code(display_name):
            if not self._google_is_weak_route_label(display_name):
                if place_name.lower() not in display_name.lower():
                    return '%s, %s' % (place_name, display_name)
                return display_name
        tail_parts = []
        for part in (city, country_name):
            part = (part or '').strip()
            if part and part.lower() != place_name.lower() and part not in tail_parts:
                tail_parts.append(part)
        if tail_parts:
            return '%s, %s' % (place_name, ', '.join(tail_parts))
        return place_name

    @api.model
    def _google_component_from_results(self, results, *kinds):
        for result in results or []:
            for component in result.get('address_components') or []:
                types = component.get('types') or []
                if any(kind in types for kind in kinds):
                    name = (component.get('long_name') or '').strip()
                    if name:
                        return name
        return False

    @api.model
    def reverse_geocode_google(self, latitude, longitude, company=None, timeout=15):
        """Reverse geocode using Google Geocoding + Places (POI name)."""
        try:
            lat = float(latitude)
            lon = float(longitude)
        except (TypeError, ValueError):
            return {
                'display_name': False,
                'city': False,
                'country_name': False,
                'location_type': False,
                'place_name': False,
                'place_id': False,
                'error': 'Invalid latitude or longitude.',
            }

        api_key = self._get_google_maps_api_key(company)
        if not api_key:
            return {
                'display_name': False,
                'city': False,
                'country_name': False,
                'location_type': False,
                'place_name': False,
                'place_id': False,
                'error': 'Google Maps API key is not configured.',
            }

        params = {
            'latlng': f'{lat},{lon}',
            'key': api_key,
            'language': 'en',
        }

        data, error = self._google_http_get_json(
            GOOGLE_GEOCODE_URL, params, timeout=timeout
        )
        if error:
            return {
                'display_name': False,
                'city': False,
                'country_name': False,
                'location_type': False,
                'place_name': False,
                'place_id': False,
                'error': error,
            }

        status = data.get('status')
        if status != 'OK':
            error_message = data.get('error_message') or status or 'unknown'
            return {
                'display_name': False,
                'city': False,
                'country_name': False,
                'location_type': False,
                'place_name': False,
                'place_id': False,
                'error': 'Google Maps error: %s' % error_message,
            }

        results = data.get('results') or []
        if not results:
            return {
                'display_name': False,
                'city': False,
                'country_name': False,
                'location_type': False,
                'place_name': False,
                'place_id': False,
                'error': 'No address in response.',
            }

        preferred, display_name, location_type = self._google_pick_reverse_geocode_result(
            results
        )
        address_components = (preferred.get('address_components') or []) if preferred else []

        def _component(*kinds):
            for component in address_components:
                types = component.get('types') or []
                if any(kind in types for kind in kinds):
                    return component.get('long_name')
            return False

        city = (
            _component('locality')
            or _component('postal_town')
            or self._google_component_from_results(
                results, 'locality', 'postal_town', 'administrative_area_level_4'
            )
            or _component('administrative_area_level_2')
            or self._google_component_from_results(
                results, 'administrative_area_level_2', 'administrative_area_level_1'
            )
            or False
        )
        country_name = (
            _component('country')
            or self._google_component_from_results(results, 'country')
            or False
        )

        place = self._google_enrich_place_name(
            results, lat, lon, api_key, timeout=timeout
        )
        place_name = place.get('name') if place else False
        place_id = place.get('place_id') if place else False
        if place_name:
            display_name = self._google_compose_display_with_place(
                place_name, display_name, city=city, country_name=country_name
            )
            place_types = place.get('types') or []
            location_type = next(
                (t for t in _GOOGLE_REVERSE_PREFERRED_TYPES if t in place_types),
                'establishment',
            )

        if display_name or city or country_name or place_name:
            return {
                'display_name': display_name,
                'city': city or display_name,
                'country_name': country_name,
                'location_type': location_type,
                'place_name': place_name or False,
                'place_id': place_id or False,
                'error': False,
            }

        return {
            'display_name': False,
            'city': False,
            'country_name': False,
            'location_type': False,
            'place_name': False,
            'place_id': False,
            'error': 'No address in response.',
        }

    @api.model
    def get_map_client_config(self, company_id=None):
        """Return map provider settings for the web client map action."""
        if company_id:
            company = self.env['res.company'].browse(company_id).exists()
            if not company:
                company = self.env.company
        else:
            company = self.env.company
        company = company.sudo()
        provider = company.bquick_map_provider or 'leaflet_osm'
        config = {
            'provider': provider,
            'google_maps_api_key': False,
        }
        if provider == 'google_maps':
            api_key = company.get_google_maps_api_key()
            if api_key:
                config['google_maps_api_key'] = api_key
        return config

    @api.model
    def forward_geocode(self, query, company=None, timeout=15, limit=1):
        """Forward geocode using the company's configured map provider."""
        company = self._resolve_map_company(company)
        provider = (company.bquick_map_provider or 'leaflet_osm').strip()
        if provider == 'google_maps':
            return self.forward_geocode_google(
                query, company=company, timeout=timeout, limit=limit
            )
        return self.forward_geocode_nominatim(query, timeout=timeout, limit=limit)

    @api.model
    def forward_geocode_google(self, query, company=None, timeout=15, limit=1):
        """Forward geocode using Google Geocoding API."""
        q = (query or '').strip()
        if not q:
            return {
                'lat': False,
                'lon': False,
                'display_name': False,
                'error': 'Query is required.',
            }

        api_key = self._get_google_maps_api_key(company)
        if not api_key:
            return {
                'lat': False,
                'lon': False,
                'display_name': False,
                'error': 'Google Maps API key is not configured.',
            }

        params = {
            'address': q,
            'key': api_key,
            'language': 'en',
        }

        try:
            response = requests.get(
                GOOGLE_GEOCODE_URL,
                params=params,
                timeout=timeout,
            )
        except requests.exceptions.Timeout as e:
            _logger.warning('Google Maps forward geocode timeout: %s', e)
            return {
                'lat': False,
                'lon': False,
                'display_name': False,
                'error': 'Request timeout.',
            }
        except requests.exceptions.RequestException as e:
            _logger.warning('Google Maps forward geocode request error: %s', e)
            return {
                'lat': False,
                'lon': False,
                'display_name': False,
                'error': str(e),
            }

        if response.status_code != 200:
            return {
                'lat': False,
                'lon': False,
                'display_name': False,
                'error': 'HTTP %s' % response.status_code,
            }

        try:
            data = response.json()
        except ValueError:
            return {
                'lat': False,
                'lon': False,
                'display_name': False,
                'error': 'Invalid JSON response.',
            }

        status = data.get('status')
        if status != 'OK':
            error_message = data.get('error_message') or status or 'unknown'
            return {
                'lat': False,
                'lon': False,
                'display_name': False,
                'error': 'Google Maps error: %s' % error_message,
            }

        results = data.get('results') or []
        if not results:
            return {
                'lat': False,
                'lon': False,
                'display_name': False,
                'error': 'No results.',
            }

        first = results[0]
        location = (first.get('geometry') or {}).get('location') or {}
        try:
            lat = float(location.get('lat'))
            lon = float(location.get('lng'))
        except (TypeError, ValueError):
            return {
                'lat': False,
                'lon': False,
                'display_name': False,
                'error': 'Invalid coordinates in response.',
            }

        return {
            'lat': lat,
            'lon': lon,
            'display_name': first.get('formatted_address') or False,
            'error': False,
        }

    @api.model
    def forward_geocode_nominatim(self, query, timeout=15, limit=1):
        """Forward geocode (address → coordinates) using Nominatim.

        :return: dict with keys:
            - ``lat`` (float|False)
            - ``lon`` (float|False)
            - ``display_name`` (str|False)
            - ``error`` (str|False)
        """
        q = (query or '').strip()
        if not q:
            return {'lat': False, 'lon': False, 'display_name': False, 'error': 'Query is required.'}

        params = {
            'q': q,
            'format': 'jsonv2',
            'limit': int(limit or 1),
        }
        headers = {
            'User-Agent': self._get_nominatim_user_agent(),
            'Accept-Language': 'en',
        }
        try:
            response = requests.get(
                NOMINATIM_SEARCH_URL,
                params=params,
                headers=headers,
                timeout=timeout,
            )
        except requests.exceptions.Timeout as e:
            _logger.warning('Nominatim forward geocode timeout: %s', e)
            return {'lat': False, 'lon': False, 'display_name': False, 'error': 'Request timeout.'}
        except requests.exceptions.RequestException as e:
            _logger.warning('Nominatim forward geocode request error: %s', e)
            return {'lat': False, 'lon': False, 'display_name': False, 'error': str(e)}

        if response.status_code == 429:
            return {'lat': False, 'lon': False, 'display_name': False, 'error': 'Rate limited (HTTP 429).'}
        if response.status_code != 200:
            return {'lat': False, 'lon': False, 'display_name': False, 'error': 'HTTP %s' % response.status_code}

        try:
            data = response.json()
        except ValueError:
            return {'lat': False, 'lon': False, 'display_name': False, 'error': 'Invalid JSON response.'}

        if not data:
            return {'lat': False, 'lon': False, 'display_name': False, 'error': 'No results.'}

        first = data[0]
        try:
            lat = float(first.get('lat'))
            lon = float(first.get('lon'))
        except (TypeError, ValueError):
            return {'lat': False, 'lon': False, 'display_name': False, 'error': 'Invalid coordinates in response.'}

        return {
            'lat': lat,
            'lon': lon,
            'display_name': first.get('display_name') or False,
            'error': False,
        }

    @api.model
    def _normalize_query(self, query):
        return self.env['bquick.geocode.cache']._normalize_text(query)

    @api.model
    def _cache_ttl_days(self):
        ttl = int(self.env.company.sudo().bquick_geocode_cache_ttl_days or 0)
        return ttl

    @api.model
    def _is_cache_fresh(self, cache_rec):
        ttl = self._cache_ttl_days()
        if ttl <= 0:
            return True
        dt = cache_rec.fetched_at or cache_rec.write_date or cache_rec.create_date
        if not dt:
            return False
        cutoff = fields.Datetime.now() - timedelta(days=ttl)
        return dt >= cutoff

    @api.model
    def _nominatim_search(self, query, timeout=15, limit=7):
        q = (query or '').strip()
        if not q:
            return {'results': [], 'error': 'Query is required.'}
        params = {
            'q': q,
            'format': 'jsonv2',
            'limit': int(limit or 7),
        }
        headers = {
            'User-Agent': self._get_nominatim_user_agent(),
            'Accept-Language': 'en',
        }
        try:
            response = requests.get(
                NOMINATIM_SEARCH_URL,
                params=params,
                headers=headers,
                timeout=timeout,
            )
        except requests.exceptions.Timeout as e:
            _logger.warning('Nominatim search timeout: %s', e)
            return {'results': [], 'error': 'Request timeout.'}
        except requests.exceptions.RequestException as e:
            _logger.warning('Nominatim search request error: %s', e)
            return {'results': [], 'error': str(e)}

        if response.status_code == 429:
            return {'results': [], 'error': 'Rate limited (HTTP 429).'}
        if response.status_code != 200:
            return {'results': [], 'error': 'HTTP %s' % response.status_code}

        try:
            data = response.json()
        except ValueError:
            return {'results': [], 'error': 'Invalid JSON response.'}

        results = []
        for item in (data or []):
            try:
                lat = float(item.get('lat'))
                lon = float(item.get('lon'))
            except (TypeError, ValueError):
                continue
            results.append({
                'place_id': item.get('place_id') and str(item.get('place_id')) or False,
                'display_name': item.get('display_name') or False,
                'lat': lat,
                'lon': lon,
            })
        return {'results': results, 'error': False}

    @api.model
    def autocomplete_address(self, query, limit=7):
        """Return suggestions for an address.

        Hybrid strategy:
        - If cache has at least one match (fresh entries only), return cache results and DO NOT call provider.
        - Only when cache has no matches, call provider search and return those results (not cached yet).
        """
        q = (query or '').strip()
        if not q:
            return []

        provider = (self.env.company.sudo().bquick_geocode_provider or 'nominatim').strip()
        query_norm = self._normalize_query(q)
        Cache = self.env['bquick.geocode.cache'].sudo()

        suggestions = []
        cached = Cache.search(
            [
                ('provider', '=', provider),
                ('display_name_norm', 'ilike', query_norm),
            ],
            limit=int(limit or 7),
        )
        for rec in cached:
            if not self._is_cache_fresh(rec):
                continue
            suggestions.append({
                'place_id': rec.place_id or False,
                'display_name': rec.display_name,
                'lat': rec.lat,
                'lon': rec.lon,
                'source': 'cache',
            })

        # If cache has any match, do not query provider on typing.
        if suggestions:
            return suggestions

        if provider != 'nominatim':
            return suggestions

        api_res = self._nominatim_search(q, limit=int(limit or 7))
        for item in api_res.get('results') or []:
            item['source'] = 'nominatim'
            suggestions.append(item)
        return suggestions

    @api.model
    def cache_selected_suggestion(self, suggestion):
        """Upsert the selected suggestion into cache immediately."""
        s = suggestion or {}
        provider = (s.get('provider') or self.env.company.sudo().bquick_geocode_provider or 'nominatim').strip()
        place_id = s.get('place_id')
        display_name = (s.get('display_name') or '').strip()
        lat = s.get('lat')
        lon = s.get('lon')
        if not display_name:
            return False
        try:
            lat = float(lat)
            lon = float(lon)
        except (TypeError, ValueError):
            return False

        Cache = self.env['bquick.geocode.cache'].sudo()
        rec = False
        if place_id:
            rec = Cache.search([('provider', '=', provider), ('place_id', '=', str(place_id))], limit=1)
        if not rec:
            rec = Cache.search(
                [('provider', '=', provider), ('display_name_norm', '=', Cache._normalize_text(display_name))],
                limit=1,
            )

        now = fields.Datetime.now()
        vals = {
            'provider': provider,
            'place_id': place_id and str(place_id) or False,
            'display_name': display_name,
            'lat': lat,
            'lon': lon,
            'fetched_at': now,
            'last_chosen': now,
        }
        if rec:
            rec.write({
                **vals,
                'chosen_count': (rec.chosen_count or 0) + 1,
            })
            return rec.id
        vals['chosen_count'] = 1
        rec = Cache.create(vals)
        return rec.id

    @api.model
    def search_and_cache(self, query, limit=7):
        """Call provider search, cache all returned results, return best (first) result."""
        q = (query or '').strip()
        if not q:
            return {'lat': False, 'lon': False, 'display_name': False, 'place_id': False, 'error': 'Query is required.'}

        provider = (self.env.company.sudo().bquick_geocode_provider or 'nominatim').strip()
        if provider != 'nominatim':
            return {'lat': False, 'lon': False, 'display_name': False, 'place_id': False, 'error': 'Unsupported provider.'}

        api_res = self._nominatim_search(q, limit=limit)
        if api_res.get('error'):
            return {'lat': False, 'lon': False, 'display_name': False, 'place_id': False, 'error': api_res['error']}

        results = api_res.get('results') or []
        Cache = self.env['bquick.geocode.cache'].sudo()
        now = fields.Datetime.now()
        for item in results:
            display_name = (item.get('display_name') or '').strip()
            if not display_name:
                continue
            place_id = item.get('place_id')
            try:
                lat = float(item.get('lat'))
                lon = float(item.get('lon'))
            except (TypeError, ValueError):
                continue

            rec = False
            if place_id:
                rec = Cache.search([('provider', '=', provider), ('place_id', '=', str(place_id))], limit=1)
            if not rec:
                rec = Cache.search(
                    [('provider', '=', provider), ('display_name_norm', '=', Cache._normalize_text(display_name))],
                    limit=1,
                )

            vals = {
                'provider': provider,
                'place_id': place_id and str(place_id) or False,
                'display_name': display_name,
                'lat': lat,
                'lon': lon,
                'fetched_at': now,
            }
            if rec:
                rec.write(vals)
            else:
                Cache.create(vals)

        best = results[0] if results else {}
        return {
            'lat': best.get('lat') or False,
            'lon': best.get('lon') or False,
            'display_name': best.get('display_name') or False,
            'place_id': best.get('place_id') or False,
            'error': False,
        }
