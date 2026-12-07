# Permissions and scope

Every permission is checked server-side. Hidden navigation is supplementary. A Django superuser without clinic membership receives platform metadata access, not a general patient browser.

| Action | Owner | Doctor | Reception | Nurse | Cashier | Viewer |
|---|---|---|---|---|---|---|
| Dashboard aggregates | Clinic | Assigned | Branches | Branches | Branches | Branches |
| Appointment list/create/reschedule/cancel | Clinic | Own clinician | Assigned branches | Assigned branches | No | No |
| Check-in / no-show | Yes | Own | Yes | Yes | No | No |
| Start / complete consultation | Yes | Own | No | Yes | No | No |
| Patient demographics / import/export | Clinic | Relevant / self-created | Shared within clinic | Branch-relevant / self-created | No | No |
| Clinical notes, sign/addenda, private files | Explicit clinical grant | Relevant | Explicit grant only | Explicit grant only | Explicit grant only | Explicit grant only |
| Recall draft/contact/link/pause | Clinic | Own | Assigned branches | Assigned branches | No | No |
| Recall approval | Explicit clinical grant | Own | Explicit grant only | Explicit grant only | No recall permission | No recall permission |
| Invoices, payments, credits/refunds | Clinic | No | No | No | Assigned branches | No |
| Operational reports/exports | Clinic | Own | No | No | Assigned branches | Aggregate/non-patient columns |
| Financial report | Clinic | No | No | No | Assigned branches | No |
| Communication outbox/retry | Clinic | Own | Assigned branches | No | No | No |
| CareBot transcript handovers | Clinic | No handovers | Clinic administrative inbox | No | No | No |
| Staff/roles, schedules, services, branches, settings | Yes | No | No | No | No | No |
| Knowledge publication / audit history | Yes | No | No | No | No | No |

Explicit clinical permission is a separate owner-controlled flag; do not grant it casually. It grants clinical actions subject to the same organisation and record scope, not unrestricted access to other modules. The initial doctor role includes clinical permission. The owner can approve a recall only after an explicit clinical grant.

Patients are shared identities within one clinic for owner/reception workflows; independent organisations never share identities. Doctors/nurses see patients through permitted appointments or records they created. Encounter access remains scoped to permitted appointments; having a shared demographic record does not expose every note. Private patient attachments are shared with authorised clinical users of that patient's permitted demographic record.

Cashiers receive the minimal patient identity on authorised invoices, not the patient-record screen or clinical notes. Viewer exports omit patient names and record numbers. Filters cannot widen any underlying scope. URL/request-body identifiers, import batches, self-service links, files and background delivery are checked independently.

Expired plans are read-only; authorised existing views and exports remain available. Suspended organisations are blocked, including public booking and send eligibility. Platform operators maintain status/limits without support impersonation. Application-level audit/signed-note immutability does not prevent a privileged database operator from altering SQL data.
