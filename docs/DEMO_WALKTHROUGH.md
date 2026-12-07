# Demo testing walkthrough

Run `seed_demo.cmd`, then `start_local.cmd`. Credentials are generated locally in `.demo_credentials.txt`; no fixed password is shipped.

1. Sign in as **demo.owner**. The dashboard uses actual database figures. Open Patients, Calendar, Recalls, Communications and Billing.
2. In the public page `/book/vital-demo/`, ask CareBot about hours, try an Urdu FAQ and request reception help. The handover appears in the owner's/receptionist's inbox.
3. Choose a future free time and submit a fictional patient's booking. It must say **awaiting reception confirmation**, not confirmed.
4. As reception, open Requested appointments and confirm it. Attempt another booking for that clinician/time; the conflict must prevent the second reservation.
5. Reschedule the first visit to another free time. Check its unchanged ID, increased revision and cancelled old reminder rows.
6. As **demo.doctor**, use an attended assigned visit to draft/sign a note and add a correction. As **demo.reception**, the clinical text and private downloads must be unavailable.
7. As the doctor, approve a recall draft. Reception records contact outcomes and links a confirmed visit. Messages remain **Preview only**.
8. In Billing, open the partially paid invoice: the demo consultation is PKR 2,000 with PKR 500 recorded and PKR 1,500 remaining. Record the remainder; a duplicate key must not allocate twice.
9. Sign in as **harbour.reception** and paste the first clinic's patient/appointment URL. Access must be denied or return not found. Each organisation has independent patient identities.
10. Test the sidebar at a phone width, press Escape to close its drawer, and verify toggling does not discard a filled form. The harmless menu preference is the only data stored in localStorage.
11. Run `run_tests.cmd` using the isolated test schema for reproducible concurrency/security assertions. Use `reconcile` for a read-only integrity check.

Seed contents per clinic: two branches, two clinicians (one cross-branch identity), two services, two rooms, all-week working periods, a closure and clinician leave; 12 fictional patients including two shared-family contacts; 16 appointments across states; five recall plans; published English/Urdu/Roman Urdu FAQs and an internal-only FAQ; one administrative handover; preview outbox entries; four invoices and manual payment examples. Rerunning seeding preserves both clinics unchanged.
