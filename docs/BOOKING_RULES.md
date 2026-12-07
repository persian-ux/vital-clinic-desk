# Booking correctness and times

`clinic/services.py` owns booking, rescheduling and staff state changes. The public flow uses the same booking/validation layer. Verified-capability self-service rechecks the same availability functions under the same persistent resource locks. There is no generic appointment importer or Django admin bypass.

## Locks and transactions

Capacity mutations lock in this order: organisation row; clinician rows in ascending ID order; room rows in ascending ID order; appointment row. The organisation lock intentionally serialises scheduling changes within a small clinic, favouring correctness over maximum throughput. Clinician identity is shared across branches. Locking stable rows works even when no appointment yet exists. MySQL uses InnoDB and read committed isolation. Retryable deadlock/lock-timeout errors have three bounded attempts around booking/reschedule/state-change transactions.

Related objects must belong to the clinic and be permitted for the actor. The same resource checks run at commit time. Leave/schedule changes lock the same organisation; they reject conflicting existing future reservations and ask staff to resolve them explicitly. They never silently move a visit. Editing a working period is conservatively blocked while that doctor/branch has future reserved visits.

Idempotency keys are unique within the organisation. Create/reschedule fingerprints include the submitted details; a reused key with different details is rejected. Rescheduling checks the expected revision and preserves the appointment ID. Notification invalidation and replacement happen in the transaction. Provider calls run later, outside the booking transaction.

## Intervals and states

Intervals are half-open `[start, end)`. A doctor's occupied interval includes the service's before/after buffers. A selected room uses the same blocked interval. Adjacent appointments are valid with no buffers; buffered appointments need the gap. Service duration, buffers, name and fee are snapshotted on the appointment. Future service edits do not rewrite existing appointments or issued invoices.

Capacity is blocked by confirmed, checked-in, in-consultation and completed visits. Requested/cancelled/no-show records do not reserve capacity. Requested visits must pass capacity checks before confirmation. The permitted staff transitions are:

```text
requested → confirmed or cancelled
confirmed → checked_in, cancelled, or no_show
checked_in → in_consultation or cancelled
in_consultation → completed
completed / cancelled / no_show → terminal
```

Check-in/start/completion cannot be more than 30 minutes before the scheduled start. No-show requires start plus the configured grace period. Reception cannot start/complete consultations. Cancellation/no-show require a reason. Each significant change records actor, timestamp, event and revision.

## Time and availability

UTC instants are stored in MySQL. Clinic dashboards/calendars use the clinic timezone; booking inputs and appointment details use the branch timezone. Business dates such as recall due dates are local date fields. Python zoneinfo handles timezone rules, including Windows through pinned tzdata. Naive times that are nonexistent or ambiguous at DST transitions are rejected; explicit offsets describe a unique instant.

Working hours may have effective dates. Split periods implement breaks. A doctor/branch must offer the selected active service. Leave, closures, horizon, minimum notice, room ownership and active state are validated. Slot lookup defaults to 15-minute increments, configurable 5–60 minutes. Displayed slots are provisional.

Month grids and drag/drop are deliberately omitted; day/week/list and accessible reschedule forms are implemented. Queue views use checked-in/in-consultation state filters.
