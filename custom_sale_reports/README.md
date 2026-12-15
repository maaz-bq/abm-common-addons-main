# Custom Sale Reports

Adds seven XLSX reports, all reachable from *Sales > Reporting* and from the
Accounting reporting submenu for Accounting Managers:

* **Sales Person Wise Target Vs Achievement with Variance**
* **Individual Customer Sales for Each Month**
* **Targeted Sales Vs Actual Sales (Variance & Achievement)**
* **Credit limit & Due Report**
* **Dealer wise total collection report against the sales in each period(month)**
* **Dealer Sales Target Vs Achivement**
* **Dealer Wise Yearly Tunrover**

# Sales Person Wise Target Vs Achievement with Variance

## Period buckets (calendar months)

The wizard asks for `Year`, `Month From`, `Month To` and `Period Size`
(1 to 12 months). `Date From` is the **first day of Month From** and `Date To`
is the **last day of Month To**; both are read-only, e.g. Year 2026, Month From
January, Month To March gives 2026-01-01 -> 2026-03-31.

A bucket of `period_size` months starts on the first day of its first month and
ends on the last day of its final month:

| Period Size | Range | Buckets |
|---|---|---|
| 1 | Jan -> Mar 2026 | 1-31 Jan, 1-28 Feb, 1-31 Mar |
| 2 | Jan -> Mar 2026 | 1 Jan - 28 Feb, 1 - 31 Mar (short final bucket) |
| 3 | Jan -> Dec 2026 | 1 Jan - 31 Mar, 1 Apr - 30 Jun, 1 Jul - 30 Sep, 1 Oct - 31 Dec |

`Number of Columns` is derived as `ceil(months / period_size)`. When the range
is not an exact multiple of the period size, the final bucket is shorter and is
labelled with its true date range.

## Role columns

Rows are at **Sales Person** grain: one row per Sales Officer
(`sale.territory.so_employee_id`), accumulating Target and Achievement across
every territory assigned to that officer. Territories with no Sales Officer are
grouped into a single row so their figures remain visible. The selected zone
level only decides which identity columns are shown - the selected level and
every level below it, down to SO.

When an officer covers territories under different ancestors, the higher role
cells list every distinct holder, comma separated.

| Role | Zone model | Field path from `sale.territory` |
|---|---|---|
| GM | `res.country` | `country_id.gm_employee_id` |
| AGM | `sale.cluster` | `sale_cluster_id.agm_employee_id` |
| DSM | `sale.division` | `sale_division_id.dsm_employee_id` |
| RSM | `sale.region` | `sale_region_id.rsm_employee_id` |
| ASM | `sale.area` | `sale_area_id.asm_employee_id` |
| SO | `sale.territory` | `so_employee_id` |

| `zone_level` | Columns |
|---|---|
| country | GM, AGM, DSM, RSM, ASM, SO |
| cluster | AGM, DSM, RSM, ASM, SO |
| division | DSM, RSM, ASM, SO |
| region | RSM, ASM, SO |
| area | ASM, SO |
| territory | SO |

A missing designation renders an empty cell; the row is never dropped.

## Figures

* **Target** - sum of `sales.zone.target.line.target_amount` where the header is
  a Sales target in state `active` or `closed`, its period overlaps the bucket,
  and its `leaf_zone_id` is one of the reported territories.
* **Achievement** - recomputed per bucket from posted `out_invoice`
  `account_move` records (`amount_total`) grouped by
  `res_partner.sale_territory_id`. The stored `achievement_amount` on the target
  line is deliberately **not** reused because it is computed for the header's own
  period, not for the report bucket.
* **Variance** = `Target - Achievement`.
* **%.Ach** = `Achievement / Target * 100`, and `0.00%` when Target is zero.

The Grand Total row sums Target and Achievement per bucket and recomputes
%.Ach and Variance from those sums.

## Expectation on target data

Keep every `sales.zone.target` header at **exactly one calendar month** (1st to
the last day). One-month buckets then map 1:1 onto a header, and multi-month
buckets are clean sums of consecutive headers. Headers spanning arbitrary
ranges are still counted whenever they overlap a bucket, which will overstate
the target for that bucket.

# Individual Customer Sales for Each Month

One row per customer, one column per **calendar** month of the selected year
(1 January to 31 December), and a `Grand Total` column holding the sum of that
row's twelve months.
The wizard takes `Year`, and optionally `Customer Type` and `Customer`.

## Figures

Each month cell is the **Net Sales** of the Zone Wise Sales Report
(`sales_zone`) restricted to that month, that is `Sales - Sales Return`:

* **Sales** - `SUM(debit)` of posted receivable `account_move_line` records
  booked through a journal of type `sale`, bucketed on the journal entry date.
* **Sales Return** - `SUM(amount_total)` of posted `out_refund` moves, bucketed
  on the invoice date.

The two dates differ on purpose: this is exactly what the Zone Wise Sales
Report does, so a full year here reconciles with that report run over the same
year with no zone, team or billing person filter.

Rows are at `res.partner` grain with `customer_rank > 0`, so a child
invoice-address contact appears on its own line, again matching Zone Wise. A
customer whose twelve months are all zero is dropped; a month with no movement
prints `0.00`. Rows are ordered alphabetically by customer name, and the
`Grand Total` footer row sums every column.

# Targeted Sales Vs Actual Sales (Variance & Achievement)

One row per **calendar** month of the selected year, always all twelve, plus a
`Grand Total` footer row. The wizard takes `Year`, and optionally
`Customer Type` and `Customer`.

| Column | Meaning |
|---|---|
| Month | Calendar month of the selected year |
| Sales Target | Target for that month |
| Sales Target Reference | `sales.zone.target.name` of every header behind the target, comma separated |
| Sales Amount | Actual sales for that month |
| % Ach. | `Sales Amount / Sales Target * 100`, blank when there is no target |
| Variance | `Sales Target - Sales Amount`, negative values shown in parentheses |

## Figures

* **Sales Target** - sum of `sales.zone.target.line.target_amount` where the
  header is a Sales target in state `active` or `closed` and its period overlaps
  the month. Customer Type does not restrict this column.
* **Sales Amount** - `SUM(amount_total)` of posted `out_invoice` moves bucketed
  on the invoice date, the same definition the Sales Person Wise report uses for
  Achievement, optionally restricted to the selected Customer Type and Customer.

The `Grand Total` row sums Sales Target, Sales Amount and Variance over the
twelve months and recomputes `% Ach.` from the two totals rather than averaging
the monthly percentages.

## How the customer filters reach the target

Targets are defined per Sales Territory and have no customer-type split.
**Customer Type therefore filters only Sales Amount.** A specific Customer
still reaches the target through `res.partner.sale_territory_id`: only target
lines whose `leaf_zone_id` is that customer's territory are counted. With no
customer selected every target line counts. A header that ends up contributing
nothing is left out of `Sales Target Reference`.

Note that a customer with no Sales Territory still contributes to Sales Amount
but can never contribute to Sales Target.

## Expectation on target data

Keep every `sales.zone.target` header inside a single calendar month. A header
is counted in **every** month its period overlaps, contributing its full amount
to each, so a header spanning several months overstates those months and makes
the `Grand Total` exceed the sum of the distinct headers.

# Credit limit & Due Report

One row per customer, plus a `Grand Total` footer row, ranking customers by
`Sales Amount` descending as the format delivered by the client does.

| Column | Source |
|---|---|
| Customer Name | `res.partner.name` |
| Customer Type | `res.partner.mobile_customer_type` |
| Marketing Team Lead | `res.partner.sale_cluster_id.agm_employee_id` |
| Credit Limit | `res.partner.credit_amount` (`custom_sale`) |
| Sales Amount | Net Sales of the selected month range |
| Monthly/Avg. Sales | `Sales Amount / Number of Months` |
| Due Amount | `res.partner.due_amount` (`base_accounting_kit`) |

## Period

The wizard takes `Year`, `Month From` and `Month To`, all inside one calendar
year. The period runs from the **1st of Month From to the last day of Month
To**, shown read-only as `Date From` / `Date To`. `Number of Months` is
`month_to - month_from + 1` and is the divisor behind `Monthly/Avg. Sales`, so
January -> March 2026 queries 2026-01-01 -> 2026-03-31 and divides by 3.

## Figures

`Sales Amount` is the **Net Sales** column of the Zone Wise Sales Report
(`sales_zone`) over the whole period, that is `Sales - Sales Return`:

* **Sales** - `SUM(debit)` of posted receivable `account_move_line` records
  booked through a journal of type `sale`, taken on the journal entry date.
* **Sales Return** - `SUM(amount_total)` of posted `out_refund` moves, taken on
  the invoice date.

Selecting several months sums their Net Sales, because the range is queried as
one window rather than month by month. The two dates differ on purpose: it is
what Zone Wise does, so this report reconciles with that one run over the same
range and filters.

`Due Amount` is `credit - debit` on the customer, the outstanding receivable
**as it stands when the report runs**, not a figure of the selected period. It
is a non-stored compute, so it is read through the ORM instead of the report
SQL, and its column header spells out the day it was taken.

`Marketing Team Lead` is the AGM of the customer's Cluster and is empty when the
customer has no cluster or the cluster has no AGM; the row is never dropped for
it. A row is dropped only when Credit Limit, Sales Amount and Due Amount are
**all** zero, so a customer that bought nothing in the period still appears
while it owes money or carries a limit.

## Filters

Same set as the Zone Wise Sales Report except its account-mapping filters, which
feed columns this report does not have:

* `Zone Level` plus the matching zone records - Country, Cluster, Sales
  Division, Sales Region, Sales Area, Sales Territory, Thana/Upazila or Sales
  Market. Selecting no zone record reports every customer of that level. The
  level only restricts rows here; unlike Zone Wise the sheet is not grouped by
  zone, matching the client's flat format.
* `Customer Type`, offering every value of `res.partner.mobile_customer_type`.
* `Customer`, narrowed to the selected Customer Type.
* `Sales Team` (`account.move.team_id`) and `Billing Person`
  (`account.move.invoice_user_id`), which restrict Sales and Sales Return only.

Every applied filter is echoed in the sheet's subtitle row.

# Dealer wise total collection report against the sales in each period(month)

One row per dealer, plus a `Grand Total` footer row, ranked by Total Sales
descending as the format delivered by the client is. The header spans two rows:
every calendar month the selected range touches is a group of two columns, and
a `Total-YY` group repeats the pair for the whole period whenever the range
covers more than one month.

| Column | Source |
|---|---|
| Customer Wise Sales | `res.partner.name` |
| Team Leader | `res.partner.sale_cluster_id.agm_employee_id` |
| Total Sales | Net Sales of the Zone Wise Sales Report, per month |
| Total Collection | Net Collection of the Zone Wise Sales Report, per month |
| Remarks | Always empty, left for the reader to fill in |

## Period

The wizard takes a plain `Start Date` and `End Date`, so the range may cross a
year boundary. Buckets are the calendar months between them: a range starting
or ending mid-month yields a first and last bucket holding only the part of that
month which is inside the range, so 15 January to 10 March 2026 gives
`Jan-2026` (15 to 31 January), `Feb-2026` and `Mar-2026` (1 to 10 March).

## Figures

Both figures are the like-named columns of the Zone Wise Sales Report
(`sales_zone`), restricted to the bucket:

* **Total Sales** = `Sales - Sales Return`, where Sales is `SUM(debit)` of
  posted receivable `account_move_line` records booked through a journal of type
  `sale` bucketed on the journal entry date, and Sales Return is
  `SUM(amount_total)` of posted `out_refund` moves bucketed on the invoice date.
* **Total Collection** = gross collection less the three account mappings, where
  gross collection is `SUM(credit)` of every posted receivable
  `account_move_line` whatever its journal, and each mapping is
  `SUM(debit) - SUM(credit)` on its selected accounts, all bucketed on the
  journal entry date.

The two dates differ on purpose: it is what Zone Wise does, so this report
reconciles with that one run over the same range and filters.

Rows are at `res.partner` grain with `customer_rank > 0`. A dealer whose Total
Sales and Total Collection are zero in every month is dropped; a month with no
movement prints `0.00`. `Team Leader` is empty when the dealer has no cluster or
the cluster has no AGM, and the row is never dropped for it.

## Filters

Same set as the Zone Wise Sales Report, including its account mappings:

* `Zone Level` plus the matching zone records - Country, Cluster, Sales
  Division, Sales Region, Sales Area, Sales Territory, Thana/Upazila or Sales
  Market. Selecting no zone record reports every customer of that level. The
  level only restricts rows here; the sheet is not grouped by zone, matching the
  client's flat format.
* `Customer Type`, offering every value of `res.partner.mobile_customer_type`;
  pick the dealer type to get the dealer-only sheet the client asked for.
* `Customer`, narrowed to the selected Customer Type.
* `Sales Team` and `Billing Person`, which restrict Sales and Sales Return only.
  Collection and the account mappings ignore them because payments and expense
  journal entries usually carry no team or salesperson although they settle an
  invoice that did match, again matching Zone Wise.
* `Bad Debt Accounts`, `Sales Discount Accounts` and `Gift & Donation Accounts`.
  Leaving one empty makes it contribute nothing, so Total Collection is then the
  gross collection.

Every applied filter is echoed in the sheet's subtitle row, the account mappings
included, since they change Total Collection.

# Dealer Wise Yearly Tunrover

One row per **calendar** month, always all twelve, plus a `Grand Total` footer
row. The wizard takes two freely chosen years, `First Year` and `Second Year`;
each is read as the whole calendar year, 1 January to 31 December.

The name is spelled as the client's format spells it.

## Columns

Both Sales headers carry the two digit suffix of the year they hold, so 2023 and
2024 give `Sales-23`, `Sales-24` and `Variance-23 to 24`, while 2022 and 2026
give `Sales-22`, `Sales-26` and `Variance-22 to 26`.

| Column | Meaning |
|---|---|
| Month | Calendar month |
| Sales-YY1 | Net Sales of that month in First Year |
| Sales-YY2 | Net Sales of that month in Second Year |
| Variance-YY1 to YY2 | `Sales-YY2 - Sales-YY1`, negative values shown in parentheses |
| % Growth | `(Sales-YY2 / Sales-YY1) - 1`, blank when First Year has no sales |

## Figures

Each Sales cell is the **Net Sales** column of the Zone Wise Sales Report
(`sales_zone`) restricted to that month of that year, that is
`Sales - Sales Return`:

* **Sales** - `SUM(debit)` of posted receivable `account_move_line` records
  booked through a journal of type `sale`, bucketed on the journal entry date.
* **Sales Return** - `SUM(amount_total)` of posted `out_refund` moves, bucketed
  on the invoice date.

The two dates differ on purpose: it is what Zone Wise does, so a year of this
report reconciles with that one run over the same year and filters.

Both years are read in a single query, so the sheet costs one round trip. A
month with no movement prints `0.00` and its row is kept, since the format
always shows the twelve months. The `Grand Total` row sums Sales and Variance
over the twelve months and recomputes `% Growth` from the two yearly totals
rather than averaging the monthly percentages.

Picking the same year twice is allowed: both Sales columns then hold the same
figures, Variance is zero and `% Growth` is `0.00%`.

## Filters

Same set as the Zone Wise Sales Report except its account-mapping filters, which
only feed Net Collection, a column this report does not have:

* `Zone Level` plus the matching zone records - Country, Cluster, Sales
  Division, Sales Region, Sales Area, Sales Territory, Thana/Upazila or Sales
  Market. Selecting no zone record reports every customer of that level.
* `Customer Type`, offering every value of `res.partner.mobile_customer_type`;
  pick the dealer type to get the dealer-only sheet the client asked for.
* `Customer`, narrowed to the selected Customer Type.
* `Sales Team` (`account.move.team_id`) and `Billing Person`
  (`account.move.invoice_user_id`).

Unlike the other reports here, the applied filters are printed **below** the
table, together with the `Downloaded On` timestamp in the user's timezone.
