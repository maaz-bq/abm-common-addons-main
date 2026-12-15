# Customer Visit Plan

## Overview

This module manages employee-wise customer visit planning by date range.
Each plan generates daily visit buckets (`customer.visit.plan.day`) and customer visit lines (`customer.visit.plan.day.line`) where visit execution details are captured.

## Dependencies

- **hr**, **date_range**
- **bquick_geolocation** — shared reverse geolocation (OpenStreetMap Nominatim)
- Indirectly **queue_job** (via `bquick_geolocation`), used for asynchronous reverse geocoding after coordinates are saved

Ensure **`queue_job`** jobrunner is enabled (it runs in-process) so background geocoding jobs execute.

### Enabling queue_job runner (Odoo 13 / OCA queue_job)

This queue_job version does **not** run as `odoo-bin queue_job ...`. The jobrunner starts inside the main Odoo process when:

- `workers > 0`
- `server_wide_modules = web,queue_job`
- `longpolling_port` is set (bus), otherwise you may see `bus.Bus unavailable`

See your local example config: `/odoo/confs/ael-conf.conf` (Queue Job section).

## Features on Visit Lines (`customer.visit.plan.day.line`)

### Times, images, GPS coordinates

- **`start_time`** / **`end_time`** (Float time-of-day)
- **`start_image`** / **`end_image`** (`fields.Image`) — visit evidence
- **`start_latitude`**, **`start_longitude`**, **`end_latitude`**, **`end_longitude`** — GPS captured at start/end

### Resolved addresses (from coordinates)

Addresses are filled **asynchronously** by queue jobs calling **`bquick.geolocation.reverse_geocode_nominatim`**. The API responds immediately after saving coordinates; **`start_address`** / **`end_address`** may populate shortly after.

- **`start_address`** / **`end_address`** (Text) — Nominatim `display_name` when successful  
- **`start_geocode_state`** / **`end_geocode_state`** — `pending`, `success`, or `failed`  
- **`start_geocode_error`** / **`end_geocode_error`** — message when lookup failed permanently (transient failures may retry via `queue_job`)  
- **`start_geocode_last_attempt`** / **`end_geocode_last_attempt`** — last attempt timestamp  

When **start** or **end** latitude/longitude change, the corresponding geocode state is set to **`pending`**, the previous address for that side is cleared, and a new job is enqueued.

### Nightly retry (missing addresses)

A nightly cron is included to enqueue geocoding again for any visit lines where coordinates exist but an address is still missing:

- Cron record: `data/ir_cron_geocode_retry.xml`
- Method: `customer.visit.plan.day.line.cron_enqueue_missing_addresses()`
- Batch size param (optional): `customer_visit_plan.geocode_cron_batch_limit` (default 500)

### UI location

In **Plan Day** form (`customer.visit.plan.day`), under **Customers & visit info**, line columns include partner info, times, coordinates (optional columns), resolved addresses and geocode status (optional), images, status, and notes.

## Visit status values (`state`)

`planned`, `in_progress`, `completed`, `cancelled`, `rescheduled`, `out_of_reach`, `no_show`

## Execution / edit policy

Temporarily **no locking restrictions** are enforced based on parent plan state (`draft` / `plan_generated` / `confirmed` / `cancelled`). This is intentional until a final execution/edit policy is provided.

## Related API documentation

Integration for mobile/start-end flows lives in **`custom_all_api`**:

- `custom_all_api/README.md`

Queue job registration for geocoding lives in **`data/queue_job_function_data.xml`** (`_job_geocode_location`).
