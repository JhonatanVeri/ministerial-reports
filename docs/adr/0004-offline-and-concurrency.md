# ADR 0004: Offline drafts and optimistic locking

**Status:** accepted · Each report has a `version`; saving sends the version the client started from and
the server answers 409 if it moved. Child rows get client-generated UUIDs so a draft written offline can be
replayed. Drafts live in IndexedDB and are discarded if the server version changed; receipts picked
offline wait in a queue. Sync runs while the page is open: Angular's built-in service worker does not
provide Background Sync, which would need a custom worker.

**Update (2026-12):** the last report and report list opened are also kept in IndexedDB so they can be read
without a connection; they are wiped with the drafts when the person signs out or another one signs in.
