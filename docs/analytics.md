# Zone analytics (BI) and consolidated export

Both are for the zonal pastor of the zone (and use the same rule as the on-screen consolidated view: only
reports already marked as **received**, with their last sent copy, count). Donor names and ID numbers are
never included: only counts.

## `GET /api/zones/{zone_id}/analytics?start=YYYY-MM-DD&end=YYYY-MM-DD`

Defaults to the last six months; at most 24 months. Money is integer COP and percentages are basis points
(1000 = 10.00 %). Returns:

- `kpis`: totals for the range (`tithes_total`, `offerings_total`, `total_entries_total`, `total_expenses_total`,
  `total_to_send_total`, converts, baptisms, deaths…), `reports_expected/delivered/received`, `late_reports`,
  `on_time_rate_bp` and `last_month` with the change against the previous month (`entries_change_bp`,
  `expenses_change_bp`).
- `series`: one row per month with money, people (converts, baptisms, active members), `donors` (count),
  `sunday_attendance` and `counts` (expected, delivered, received, late).
- `churches`: comparison per church: reports expected/delivered/received, late reports, money totals,
  `avg_monthly_entries`, `active_members` (latest received month) and `tithe_per_member` (monthly average).
- `expenses_by_rubro`: spending per rubro with its `share_bp`, largest first.

## `GET /api/zones/{zone_id}/consolidated/export?period=YYYY-MM-DD&format=xlsx|pdf`

The monthly consolidated of the zone with the institutional header and logo: one row per received church,
the zone total, and a list of the churches still not received (sent, returned or missing, with days late).
`GET /api/zones/{zone_id}/consolidated` also returns a new `pending` list with those churches.
