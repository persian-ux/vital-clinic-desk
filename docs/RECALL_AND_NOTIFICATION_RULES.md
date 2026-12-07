# Recalls and the delivery engine

Only a clinician or explicitly authorised clinical user approves a recall's date. No AI interval inference exists. Draft → approved → contacted/booked, with pause/cancel controls; due is derived by the worker. A booked recall completes only after its linked patient visit completes. Contact attempts, owner and administrative outcome are retained. Record declined/wrong-number contact as an outcome, update consent/contact details and pause the recall as needed.

Appointments and recalls are distinct. Confirmation creates a generic administrative notice plus future offset reminders. Offsets already past are skipped; the system does not emit a burst of late messages. Quiet hours delay scheduled offset/recall messages until the next allowed hour, skipping appointment reminders that would arrive after the visit. The immediate confirmation acknowledgement is exempt from quiet hours. Pause/cancel/booked/completed recall states invalidate unsent recall messages.

Outbox keys deduplicate clinic, record, revision and reminder type; each row snapshots its selected channel. The worker rechecks current patient consent, active status, channel, clinic status, appointment revision/state and recall approval immediately before delivery. Withdrawal or channel change cancels a stale queued row. Delivery already in progress cannot be retracted.

`process_notifications --once` does one bounded pass; without `--once`, it checks every 20 seconds. A local file lock prevents accidental duplicate long-running workers from one folder. MySQL `select_for_update(skip_locked=True)` protects concurrent job claims across processes. Processing rows carry a lease token. A lease older than five minutes becomes uncertain rather than automatically being resent. A provider response lost after acceptance likewise becomes uncertain. Exactly-once external delivery is not claimed.

WhatsApp 429 responses receive bounded exponential retry, at most five attempts. Rejected/unconfigured credentials and templates are visible to staff. SMTP failures with uncertain acknowledgement and HTTP timeouts/5xx become uncertain. Manual retry is available for known failed/unconfigured results only. Verified WhatsApp statuses move forward monotonically; duplicate/out-of-order callbacks do not downgrade delivered/read states. Accepted is not delivered.

Preview rows are **not sent**. Demo clinics force preview regardless of configured providers. No actual provider test or real patient delivery was performed during development.
