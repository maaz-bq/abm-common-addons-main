# Custom All API - Customer Visit Plan Endpoints

## Overview

This document covers Customer Visit Plan APIs added to `custom_all_api`.

Response shape follows existing mobile APIs:

- `status`
- `response`
- `message`

All routes are JSON-RPC (`type='json'`) and `POST`.

## Authentication

Pass credentials in `params`:

- `email`
- `access_token`

If invalid:

- `status = 401`
- `message = Unauthorized`

## Available Endpoints and Use Cases

- `POST /api/v3/customer_visit/day/list`
  - Use case: Fetch only confirmed visit days and visit lines for the authenticated employee, optionally filtered by date range.
- `POST /api/v3/customer_visit/day_line/start`
  - Use case: Mark a visit line as started, auto-set server start time, upload required start image, and store **start GPS coordinates** (required). Reverse geocoding runs in the background; addresses appear when ready.
- `POST /api/v3/customer_visit/day_line/end`
  - Use case: Mark a visit line as ended, auto-set server end time, upload required end image, and store **end GPS coordinates** (required).
- `POST /api/v3/customer_visit/day_line/update`
  - Use case: Update only visit status and notes without changing images or times.
- `POST /api/v3/customer_visit/day_line/create`
  - Use case: Add a new customer visit line to a plan day belonging to the authenticated employee (plan must be **Plan Generated** or **Confirmed**).

## Endpoint 1: List Visit Days

### Endpoint 1 Route

`POST /api/v3/customer_visit/day/list`

### Endpoint 1 Request Params

- `email` (required)
- `access_token` (required)
- `date_from` (optional, `YYYY-MM-DD`)
- `date_to` (optional, `YYYY-MM-DD`)
- `include_image` (optional; true to include base64 images)

### Success Notes

This endpoint returns days from confirmed plans only. Each **line** includes:

- `start_time`, `end_time`
- `start_latitude`, `start_longitude`, `end_latitude`, `end_longitude`
- `start_address`, `end_address` — filled after background geocoding completes (may be empty strings initially)
- `start_geocode_state`, `end_geocode_state` — `pending`, `success`, `failed`, or empty if not applicable
- `status`, `notes`
- `has_start_image`, `has_end_image`
- optionally `start_image`, `end_image` when `include_image=true`

## Endpoint 2: Start Visit

### Endpoint 2 Route

`POST /api/v3/customer_visit/day_line/start`

### Endpoint 2 Request Params

- `email` (required)
- `access_token` (required)
- `day_line_id` (required)
- `start_image` (required) — raw base64; aliases **`image_base64`** / **`image`** also accepted
- **`start_latitude`** (required)
- **`start_longitude`** (required)

Latitude must be between **-90** and **90**; longitude between **-180** and **180**.

### Endpoint 2 Behavior

- Server sets `start_time` automatically (client time ignored).
- Server stores `start_image` and **start coordinates**.
- Server sets `status` to `in_progress`.
- **Reverse geocoding** is queued; **`start_address`** / **`start_geocode_state`** update asynchronously (success response may still show `pending` / empty address).

## Endpoint 3: End Visit

### Endpoint 3 Route

`POST /api/v3/customer_visit/day_line/end`

### Endpoint 3 Request Params

- `email` (required)
- `access_token` (required)
- `day_line_id` (required)
- `end_image` (required) — aliases **`image_base64`** / **`image`** also accepted
- **`end_latitude`** (required)
- **`end_longitude`** (required)

Same latitude/longitude bounds as start.

### Endpoint 3 Behavior

- Server sets `end_time` automatically (client time ignored).
- Server stores `end_image` and **end coordinates**.
- Server sets `status` to `completed`.
- **Reverse geocoding** is queued for the end location.

## Notes on background geocoding (queue_job)

If you see all geocoding states stuck in `pending`, it usually means the OCA `queue_job` runner is not enabled. In Odoo 13 for this version of `queue_job`, the runner starts **inside the main Odoo process** when:

- `workers > 0`
- `server_wide_modules = web,queue_job`
- `longpolling_port` is set (bus)

## Endpoint 4: Update Visit Status/Notes

### Endpoint 4 Route

`POST /api/v3/customer_visit/day_line/update`

### Endpoint 4 Request Params

- `email` (required)
- `access_token` (required)
- `day_line_id` (required)
- `status` or `state` (optional)
- `notes` (optional)

### Available Visit Status Values

Use one of the following values for `status` / `state`:

- `planned`
- `in_progress`
- `completed`
- `cancelled`
- `rescheduled`
- `out_of_reach`
- `no_show`

### Endpoint 4 Behavior

- Only `status/state` and `notes` are updated.
- Images, times, coordinates, and addresses are not accepted in this endpoint.

## Endpoint 5: Create Visit Line (add customer to a plan day)

### Endpoint 5 Route

`POST /api/v3/customer_visit/day_line/create`

### Endpoint 5 Request Params

- `email` (required)
- `access_token` (required)
- `plan_day_id` (required) — id of the visit **day** (same `id` as each day in the list endpoint)
- `partner_id` (required) — Odoo contact id for the customer to visit
- `notes` (optional)

### Endpoint 5 Behavior

- Creates a new visit line with status `planned`.
- Allowed only if the plan is **Plan Generated** or **Confirmed** (not Draft / Cancelled).
- The plan day must belong to the authenticated employee.
- Duplicate **same customer on the same plan day** returns `409 Conflict`.
- The employee record must have a linked Odoo user (for access rights); otherwise `403`.
- Response `response[0]` uses the same shape as each line object in **List Visit Days** (including `partner_*`, coordinates, address fields, and geocode state fields).

## Example Request Payloads

### List Visit Days

```json
{
  "jsonrpc": "2.0",
  "params": {
    "email": "employee@company.com",
    "access_token": "bca3a788-xxxx-xxxx-xxxx-c2c0f0xxxxxx",
    "date_from": "2026-04-01",
    "date_to": "2026-04-30",
    "include_image": false
  }
}
```

### Start

```json
{
  "jsonrpc": "2.0",
  "params": {
    "email": "employee@company.com",
    "access_token": "bca3a788-xxxx-xxxx-xxxx-c2c0f0xxxxxx",
    "day_line_id": 201,
    "start_image": "/9j/4AAQSkZJRgABAQAAAQABAAD...",
    "start_latitude": 23.8103,
    "start_longitude": 90.4125
  }
}
```

### End

```json
{
  "jsonrpc": "2.0",
  "params": {
    "email": "employee@company.com",
    "access_token": "bca3a788-xxxx-xxxx-xxxx-c2c0f0xxxxxx",
    "day_line_id": 201,
    "end_image": "/9j/4AAQSkZJRgABAQAAAQABAAD...",
    "end_latitude": 23.8103,
    "end_longitude": 90.4125
  }
}
```

### Update

```json
{
  "jsonrpc": "2.0",
  "params": {
    "email": "employee@company.com",
    "access_token": "bca3a788-xxxx-xxxx-xxxx-c2c0f0xxxxxx",
    "day_line_id": 201,
    "status": "completed",
    "notes": "Visited and discussed order quantity"
  }
}
```

### Create visit line

```json
{
  "jsonrpc": "2.0",
  "params": {
    "email": "employee@company.com",
    "access_token": "bca3a788-xxxx-xxxx-xxxx-c2c0f0xxxxxx",
    "plan_day_id": 88,
    "partner_id": 12345,
    "notes": "Follow-up on quotation"
  }
}
```

## Common Error Codes

- `400`: bad request (missing required fields / invalid status / invalid lat-long)
- `401`: invalid authorization
- `403`: wrong employee for this plan day or line; or employee has no linked user; or plan state does not allow creating lines
- `404`: day line or plan day not found
- `405`: method not allowed
- `409`: duplicate customer on the same plan day; or visit already started/ended where applicable
- `500`: server error

## Best Practices

- **Image format in JSON**
  - Send image fields (`start_image`, `end_image`) as raw base64 content.
  - If client generates Data URL (`data:image/png;base64,...`), strip the prefix before sending.

- **GPS**
  - Send decimal degrees for `start_latitude` / `start_longitude` / `end_latitude` / `end_longitude`.
  - Poll **list** or refresh the line if you need **`start_address`** / **`end_address`** after geocoding completes.

- **Optimize image size**
  - Resize/compress on client before upload to reduce payload size and improve response time.
  - Prefer JPEG for photos unless transparency is required.

- **Validate inputs early**
  - Always send required auth fields: `email`, `access_token`.
  - For start: `start_image`, `start_latitude`, `start_longitude`.
  - For end: `end_image`, `end_latitude`, `end_longitude`.
  - For update endpoint, send only `status/state` and/or `notes`.
  - For create endpoint, send `plan_day_id` and `partner_id`; use day `id` from the list response.

- **Use supported status values**
  - Allowed status values: `planned`, `in_progress`, `completed`, `cancelled`, `rescheduled`, `out_of_reach`, `no_show`.

- **Handle errors deterministically**
  - On `400`, check payload shape/required fields.
  - On `401`, refresh/re-login to obtain valid `access_token`.
  - On `403`, verify the `day_line_id` belongs to authenticated employee.
  - On `500`, retry once and log request id/payload size for diagnostics.

- **Client reliability**
  - Use idempotent UX flow for start/end actions to avoid duplicate submissions.
  - Add request timeout and retry strategy with backoff for unstable networks.

## Implementation References

- Controller: `custom_all_api/controllers/customer_visit_plan.py`
- Models: `customer_visit_plan/models/customer_visit_plan_day_line.py`, `bquick_geolocation/models/bquick_geolocation.py`
