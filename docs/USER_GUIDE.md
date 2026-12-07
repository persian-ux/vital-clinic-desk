# Staff guide

## Configure a real clinic

Create the first owner with `create_clinic_owner.cmd`. Sign in and configure clinic name, timezone, currency, public booking, message offsets, quiet hours and the clinic-approved emergency notice. Create branches, rooms, services and staff. Create doctor records and associate doctor accounts, services and branches. Add working hours through **Doctors & schedules → Hours**. Use separate morning/afternoon periods for breaks; use effective start/end dates for date-specific periods. Closures and clinician leave are separate records.

All actual credentials and provider settings stay in protected server configuration. A platform operator can use `python manage.py createsuperuser` and `/platform/` to maintain clinic status/limits; that role alone does not create a clinic membership or expose clinical records.

## Appointments

Add a patient, then **Book appointment**. Select branch, clinician, service and optional room. Time inputs use the branch's timezone. Enter a date and use **Find available times**, or type an exact allowed time. Availability shown in the browser is provisional; saving rechecks capacity inside MySQL.

Use the appointment list or calendar. Public bookings appear as **Requested** and reserve no capacity. Open the request, choose **Confirmed** and save. A conflict is shown if someone else reserved the time. Reception can check patients in; authorised clinical roles start/complete consultations. No-shows require a reason and the configured grace period. Cancellation requires a reason.

Rescheduling preserves the appointment identity, history, fee and duration. It replaces unsent reminder revisions atomically. An old edit is rejected after another staff member changes the record. Print/download an appointment slip from its detail page.

For self-service, staff verify the intended recipient and create a secure appointment link. Creating a new link revokes prior links. Deliver it through an authorised channel. The app does not pretend a submitted phone number is verified. Links expose only the limited appointment-management screen and expire after 72 hours or one successful action. The clinic cutoff still applies.

## Patient and clinical information

Patient phone numbers are not unique. A shared-family-phone warning is informational; there is no automatic merge. Staff can archive a patient instead of deleting referenced records. Consent is recorded separately for appointment and recall contact with actor, timestamp, source and selected channel. Changing channel records withdrawal of the previous channel preference.

Only clinical permission grants access to encounter notes and attachments. A doctor sees assigned appointments and relevant patients; a clinic owner does not automatically see clinical notes. Draft notes can be edited, and signing makes the note immutable in normal application workflows. Corrections are dated addenda. Clinical notes require an attended visit. Attach PDF/PNG/JPEG files up to 5 MB; downloads require authentication and permission. PDFs are downloads, not executable browser content.

## Recalls and communications

Create a recall draft with the clinician's intended date. A clinician or explicitly authorised clinical user approves it. Reception can record contact attempts and outcomes, pause/cancel contact, or link a confirmed appointment for the same patient. Complete a recall after its linked visit completes. The bot never chooses a clinical interval.

The communication outbox shows **preview**, **pending**, **accepted**, **delivered**, **unconfigured**, **failed** or **uncertain** as applicable. Local preview means **not sent**. Provider acknowledgement does not prove delivery. Review errors and use the retry control only for failed/unconfigured messages after fixing configuration. Uncertain messages require provider/manual reconciliation before a separate send.

The dashboard's worker indicator becomes stale after three minutes without a heartbeat. The worker continues after browser closure while the process/service remains running.

## Billing and reports

Issue an invoice explicitly from the appointment or **Billing → Visits awaiting an invoice**. Appointment creation never silently issues an invoice or charges a payment method. Service fee, discount and tax are calculated with Decimal rounding to two places. A service invoice has one consultation line. Record partial payments, credits and refunds. A refund needs an authorised credit that creates a refundable excess. Credit/refund reasons are mandatory. Cash, bank, Easypaisa and JazzCash are manual labels, not verified gateway integrations.

Reports share one dataset with their CSV/XLSX exports. Financial reports show current settlement of invoices issued in the selected period; they are not a separate dated cashbook. Export selections over 2,000 rows are refused so a partial file cannot be confused with the selected total. Tables paginate at 25 records; some administrative listings cap their initial selection at 2,000 rows.

## Imports and account security

Use **Patients → Import patients** or **Services → Import services**. Download the CSV template, supply UTF-8 data (or XLSX with matching headings), preview, correct errors, then commit. Limits: 2 MB, 500 data rows, no formulas/macros, bounded decompressed workbook size. All rows commit in one transaction. Duplicate warnings create separate records; they do not merge or overwrite. Preview records expire after 24 hours.

The owner can create staff accounts and edit their role, branches and explicit clinical permission from Team & access. Share temporary credentials through a secure channel; email invitation delivery is not automatic. Deactivation takes effect on the next request. Users can enable TOTP in Account security and store one-use recovery codes. Production privileged users must enrol by default.
