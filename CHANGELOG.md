# Changelog

Dates are those of the release to production.

## 2026-12

### Changed
- Menu icons weigh as much as their text and rest dimmer than it; the whole menu moves at one pace.
- The top stripe shows the four colours side by side on every screen.
- The password screens look like the sign-in page, with the same background and photos.
- Only the administrator changes the sign-in pictures: there is one sign-in page for every zone.
- The app says when a newer version is available and when something unexpected fails.
- Sideways phone photos of the sign-in page are turned upright; PDF receipts open on iPhone.
- Uploads no longer hold up other requests; old sign-in counters are cleared daily.
- Smaller cleanups: duplicated and dead code, labels in the expense form, restoring older backups, pinned
  GitHub actions, unprivileged nginx in the local Docker setup (it listens on 8080 inside the container).

### Fixed
- A person can be erased from the church directory; personal data waits for the data notice on the server too.
- The old address and the zonal pastor are told when an account's e-mail changes.
- Access requests show who is asking; the zonal pastor can keep a receipt out of the archive; archived
  receipts open inside the app and are erased from Drive with their report line.
- Expected and late reports no longer count months before a church existed or money-only months, and a closed
  church keeps the months it reported.
- Money settings leave a trace in the activity log.
- Server messages in Spanish; blank names, extreme values, repeated rows and very long passwords are refused.
- Production logs an error when it runs on development defaults; dependency versions are pinned.
- Sent reports keep their figures when a rubro changes; ended rubros are no longer copied or re-extended, and
  running temporary ones can be ended.
- Double clicks no longer repeat an action, and screens say when loading or an action failed.
- History screens no longer load forever or show one church's months under another.
- Receipts: PDFs and saved photos can be chosen, large photos are reduced, deleting asks first, and queued files
  that cannot be uploaded are named.
- Offline changes are marked in the report list and the texts say how they are sent.
- History times in local time; the previous balance warns when it no longer matches.
- One titular pastor after a same-day replacement; a month cannot have both a report and a historical total.
- Long texts, repeated documents, pasted control characters and out-of-month dates are handled instead of failing.
- A new password unlocks the account; reminders also go out for deadlines near either end of a month.
- Long "money to send" lists continue on more pages of the PDF.
- Management screens load when opened, so the app starts lighter.
- Invitation and password links stop working when the account's e-mail changes. Invitations still pending
  at release time must be sent again.
- A zonal pastor can no longer assign or manage someone who serves in another zone.
- A pastor who returns to a church no longer sees the months someone else was in charge.
- Zone rubro lines cannot be renamed, held back or removed from a report.
- Typing is blocked while a report is being saved, and unsent changes are no longer discarded without asking.
- The startup error page shows only the kind of error.

### Added
- Docker (local use): same security headers as production, and a check on GitHub that it still builds and starts.
- The success notice drops in and draws its check; no motion for people who ask their device to reduce it.
- One same heading (logos, names and flag) on the three sheets of the official report.
- The church's flag on the official report and its donations sheet, the zone consolidated, the dashboard and the manuals.
- Reports and manuals use the system's typeface (Times New Roman) and the same four logos as the screens and e-mails;
  the old painted emblem and the scanned letterhead are gone.
- Accents in the colours of the Foursquare logos: top band, active menu item, report sections and dashboard figures.
- Phones: downloads and row actions behind a "⋯" button, bottom bar for the church pastor, nothing floating over the
  field being typed.
- E-mailed 6-digit sign-in code, chosen per role by the administrator (replaces the authenticator app and QR).
- Google Drive connected by the administrator; daily encrypted backup keeps the newest 30.
- `GET /api/health/schema` and a deploy that fails loudly when migrations cannot run.
- Cross-fade, blur-up pictures, receipt viewer with zoom, shared-element title when opening a report.
- Zonal pastor: read-only directory of the churches in the zone.
- Pastor home: card with what is still missing to deliver.
- Parameters show the initial 10 %, 1 % and day 5 with a button to change them.
- Reports and the report list can be read without a connection; offline banner.
- "Not spam" note in invitation, password and code e-mails; logo embedded in the e-mails.
- User manual generator for the three roles.

### Changed
- Screens say "informe" everywhere and write months and dates in words.
- No second "Nuevo informe" button for a month that already has a report.
- "Nuevo copiando el anterior" only shows when the month before has a report.
- Dashboard: no "-100 %" for a month without received reports; neutral colour for the delivery counts.

### Fixed
- Official report: the heading repeats on every donations page in Excel, long text is no longer cut and
  the word Iglesia is not written twice.
- Spacing of lists, forms and buttons; accessibility findings (landmarks, names, contrast, keyboard).
- Typos in the official report: Jurídica, Reintegrados, Jóvenes, Reunión.
- Security headers on API responses.
