# Roadmap

## Done
- Accounts: invitations, password reset, lockout, one session per user, optional e-mailed sign-in code per role,
  personal-data notice.
- Organization: zones, churches, pastors, terms; edit, deactivate and reactivate.
- Reports: parameters and expense categories, copy of the previous month, receipts, review workflow with
  observations, history, access requests, historical totals, official-format Excel and PDF, reminders.
- Zonal views: overview, consolidated figures and export, dashboard, read-only directory.
- Pastor home: what is still missing to deliver.
- Works without a connection for reports already opened.
- Operations: activity log, system status, daily encrypted backup to Drive (newest 30 kept), receipts archive,
  schema health check.
- User manuals, in-app help and guided tour.

## Waiting on the client
- The official format of the zone's monthly consolidated.
- Whether the label "Miembros Defunciones" of the official report should read "Defunciones".
- Remaining questions of the [questionnaire](client-questionnaire.md): members total formula, month covered
  by a report, retention period of receipts.
- A domain of their own (with SPF/DKIM) so e-mails stop landing in spam.

## Possible next steps
- Background sync through a custom service worker (today it happens while the app is open).
- Trial with one church pastor and the zonal pastor, and adjust from what confuses them.
