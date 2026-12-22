# ADR 0003: Visibility rules

**Status:** accepted · Roles are `admin`, `zonal` and `pastor`. The administrator manages accounts and never
sees reports or directories. A zonal pastor only opens a report after marking it as received and then
sees the last *sent* snapshot, never live edits. A new pastor sees the directory and rubros but only the
reports from their arrival month, unless the zonal approves an access request. Creating a report for a
month before arrival is rejected so nobody creates what they cannot open. All of this is centralised in
`services/access.py` and `services/reports.py`.

**Update (2026-12):** at the client's request the zonal pastor can also list and export (never change) the
directory of the churches in the zone.
