# Bquick Geolocation

Technical helpers for reverse geocoding and future location-related logic.

## Dependencies

- **base**
- **queue_job** (for modules that enqueue background work; this module itself only exposes API helpers)

Python: **requests** (same as `queue_job`).

## Reverse geocoding (Nominatim)

Abstract model **`bquick.geolocation`** exposes:

- **`reverse_geocode_nominatim(latitude, longitude, timeout=15)`** — calls OpenStreetMap’s public Nominatim reverse endpoint and returns:

  - `display_name`: human-readable address string on success  
  - `error`: message on failure (timeouts, HTTP errors, empty result, etc.)

### User-Agent (required by Nominatim)

Headers must identify your application. Behaviour:

1. If **`ir.config_parameter`** key **`bquick_geolocation.nominatim_user_agent`** is set (non-empty), that value is used.
2. Otherwise the default is built from **`env.company`**: **`Company Name (company@email)`** using the company’s linked email; if email is missing, **company name only** is used.

Set the company **name** and **email** under **Settings → Companies** so the fallback is valid. For production compliance with [Nominatim usage policy](https://operations.osmfoundation.org/policies/nominatim/), prefer a stable, identifiable string and respect rate limits (e.g. **~1 request per second** aggregate for the public instance).

### Used by

- **`customer_visit_plan`** — queues jobs to resolve `start_*` / `end_*` coordinates into stored addresses on visit lines (see that module’s README).

## Operational notes

- For the public Nominatim instance, keep concurrency low and prefer running geocoding jobs serially (e.g. `root:1`) unless you operate a private geocoder or add caching.
