"use client";
import { Form, Fields, Select, Download } from "./Forms";
import { fmt, human, Status, Details, Table, Visit } from "./Common";
export function DetailPage({ payload: p }) {
  const c = p.context;
  switch (p.template) {
    case "appointment_detail":
      return <Appointment c={c} />;
    case "patient_detail":
      return <Patient c={c} />;
    case "recall_detail":
      return <Recall c={c} />;
    case "invoice":
      return <Invoice c={c} />;
    case "communication":
      return <Communication c={c} />;
    case "carebot":
      return <CareBot c={c} />;
    case "security":
      return <Security c={c} />;
    case "team":
      return <Team c={c} />;
    case "import":
      return <Import c={c} />;
    case "platform":
      return <Platform c={c} />;
    case "share_link":
      return (
        <section className="card form-card">
          <h2>One-time appointment management</h2>
          <p>
            Share this link only with the patient or their verified authorised
            contact, using the agreed private contact channel.
          </p>
          <label htmlFor="private-link">Private link</label>
          <input id="private-link" value={c.link_url} readOnly />
          <p className="fine">
            Expires {fmt(c.expires, "datetime", c.org.timezone)}. This page does
            not send a message. Anyone with the link can perform its limited
            appointment action until it is used or expires.
          </p>
          <a href={`/appointments/${c.a.pk}/`}>Return to appointment →</a>
        </section>
      );
    default:
      return (
        <section className="card">
          <h2>Screen unavailable</h2>
          <p>Please return to the workspace and try again.</p>
          <a href="/">Open workspace</a>
        </section>
      );
  }
}
function Appointment({ c }) {
  const a = c.a,
    n = c.note,
    z = a.branch.timezone;
  return (
    <>
      <div className="detail-grid">
        <section className="card">
          <div className="section-heading">
            <h2>{a.patient.name}</h2>
            <Status value={a.status} label={a.status_label} />
          </div>
          <Details
            items={[
              [
                "Patient record",
                c.can_patients ? (
                  <a href={`/patients/${a.patient.pk}/`}>
                    {a.patient.number} ↗
                  </a>
                ) : (
                  a.patient.number
                ),
              ],
              [
                "Scheduled time",
                fmt(a.start, "datetime", z) + " – " + fmt(a.end, "time", z),
              ],
              ["Branch timezone", z],
              ["Clinician", a.doctor.name],
              ["Service", a.service_name || a.service.name],
              ["Location", a.branch.name + (a.room ? " · " + a.room.name : "")],
              ["Service fee", c.org.currency + " " + a.fee],
              ["Revision", a.revision],
              ...(a.reason ? [["Reason / outcome", a.reason]] : []),
            ]}
          />
          {["confirmed", "requested"].includes(a.status) && (
            <div className="form-actions">
              <a
                className="button secondary"
                href={`/appointments/${a.pk}/reschedule/`}
              >
                Reschedule
              </a>
              <Form action={`/appointments/${a.pk}/link/`}>
                <button className="button secondary">
                  Create secure patient link
                </button>
              </Form>
            </div>
          )}
          {c.can_bill && (
            <div className="form-actions">
              {c.invoice ? (
                <a href={`/billing/${c.invoice.pk}/`}>
                  Open invoice {c.invoice.number} →
                </a>
              ) : (
                <a href={`/appointments/${a.pk}/invoice/`}>
                  Issue service invoice →
                </a>
              )}
            </div>
          )}
        </section>
        <section className="card">
          <p className="eyebrow">VISIT WORKFLOW</p>
          <h2>Update appointment</h2>
          {c.transitions.length ? (
            <Form>
              <input type="hidden" name="revision" value={a.revision} />
              <Select
                name="status"
                label="Next state"
                choices={c.transitions}
              />
              <label htmlFor="reason">Reason or outcome</label>
              <textarea name="reason" id="reason" rows={3} maxLength={250} />
              <p className="fine">
                A reason is required for cancellation or no-show.
              </p>
              <button className="button">Update state</button>
            </Form>
          ) : (
            <p className="muted">
              This visit has reached its final state. Its history is retained.
            </p>
          )}
        </section>
      </div>
      {c.can_clinical && (
        <section className="card section-gap">
          <div className="section-heading">
            <h2>Clinical encounter</h2>
            <a href={`/appointments/${a.pk}/note/`}>
              {n?.signed_at ? "Add addendum" : "Write / edit note"} →
            </a>
          </div>
          {n ? (
            <>
              <Status
                value={n.signed_at ? "completed" : "requested"}
                label={
                  n.signed_at
                    ? "Signed " + fmt(n.signed_at, "datetime", z)
                    : "Draft"
                }
              />
              <div className="preserve">{n.body}</div>
              {n.addenda.map((add) => (
                <div className="addendum" key={add.pk}>
                  <strong>
                    Addendum · {fmt(add.created_at, "datetime", z)} ·{" "}
                    {add.author.username}
                  </strong>
                  <p className="preserve">{add.body}</p>
                </div>
              ))}
            </>
          ) : (
            <p className="muted">No encounter note has been recorded.</p>
          )}
        </section>
      )}
      <section className="card section-gap">
        <h2>Appointment history</h2>
        <div className="timeline">
          {c.events.map((e) => (
            <div key={e.pk}>
              <span className="dot green" />
              <strong>{human(e.action)}</strong>
              <small>
                {fmt(e.created_at, "datetime", z)} ·{" "}
                {e.actor?.username || "Patient / system"}
              </small>
              <p>{e.detail}</p>
            </div>
          ))}
        </div>
      </section>
    </>
  );
}
function Patient({ c }) {
  const p = c.patient;
  return (
    <>
      {c.duplicate && (
        <div className="notice info">
          Another patient shares this phone number. This may be a family
          contact; verify identity before making changes.
        </div>
      )}
      <div className="detail-grid">
        <section className="card">
          <div className="section-heading">
            <h2>{p.name}</h2>
            <Status
              value={p.active ? "confirmed" : "cancelled"}
              label={p.active ? "Active" : "Archived"}
            />
          </div>
          <p className="muted">{p.number}</p>
          <Details
            items={[
              [
                "Date of birth",
                p.birth_date ? fmt(p.birth_date, "date") : "Not provided",
              ],
              ["Phone", p.phone || "Not provided"],
              ["Email", p.email || "Not provided"],
              ["Guardian / contact", p.guardian || "Not provided"],
              ["Language", p.language_label],
              ["Contact channel", p.channel_label],
              [
                "Appointment messages",
                p.appointment_consent ? "Allowed" : "Not allowed",
              ],
              ["Recall messages", p.recall_consent ? "Allowed" : "Not allowed"],
            ]}
          />
          <a href={`/patients/${p.pk}/edit/`}>Edit patient information →</a>
        </section>
        <section className="card">
          <div className="section-heading">
            <h2>Visit history</h2>
            {c.can_schedule && (
              <a href={`/appointments/new/?patient=${p.pk}`}>Book a visit →</a>
            )}
          </div>
          {c.appointments.length ? (
            c.appointments.map((a) => (
              <Visit key={a.pk} a={a} zone={c.org.timezone} />
            ))
          ) : (
            <p className="muted">No appointments recorded.</p>
          )}
          {c.can_recalls && (
            <a href={`/recalls/new/?patient=${p.pk}`}>
              Create a recall draft →
            </a>
          )}
        </section>
      </div>
      {c.can_clinical && (
        <section className="card section-gap">
          <div className="section-heading">
            <h2>Private attachments</h2>
            <a href={`/patients/${p.pk}/upload/`}>Upload document →</a>
          </div>
          {c.files.length ? (
            c.files.map((f) => (
              <Download
                className="history-row"
                href={`/files/${f.pk}/`}
                key={f.pk}
              >
                <strong>{f.name}</strong>
                <span>Download ↧</span>
              </Download>
            ))
          ) : (
            <p className="muted">No private attachments.</p>
          )}
        </section>
      )}
    </>
  );
}
function Recall({ c }) {
  const r = c.r;
  return (
    <div className="detail-grid">
      <section className="card">
        <Status value={r.status} label={r.status_label} />
        <h2>{r.patient.name}</h2>
        <Details
          items={[
            ["Responsible clinician", r.doctor.name],
            ["Branch", r.branch.name],
            ["Due date", fmt(r.due, "date")],
            [
              "Approved by",
              r.approved_by?.username || "Awaiting clinical approval",
            ],
            [
              "Contact permission",
              r.recall_consent ? "Allowed" : "Withdrawn / not provided",
            ],
            ["Staff owner", r.owner?.username || "Unassigned"],
            ["Contact attempts", r.contact_count],
            ["Outcome", r.outcome || "Not recorded"],
          ]}
        />
        {r.appointment_id && (
          <a href={`/appointments/${r.appointment_id}/`}>
            Open linked appointment →
          </a>
        )}
      </section>
      <section className="card">
        <h2>Record progress</h2>
        {c.states.length ? (
          <Form>
            <Select name="status" label="Next state" choices={c.states} />
            <Select
              name="appointment"
              label="Linked appointment (required for booked)"
              empty="Choose a confirmed visit"
              choices={c.visits.map((a) => [
                a.pk,
                fmt(a.start, "datetime", c.org.timezone) +
                  " · " +
                  a.doctor.name,
              ])}
            />
            <label htmlFor="outcome">Administrative outcome</label>
            <textarea name="outcome" id="outcome" rows={3} maxLength={250} />
            <button className="button">Save progress</button>
          </Form>
        ) : (
          <p className="muted">
            No further actions are available for your role in this state.
          </p>
        )}
        <p className="fine">
          Only authorised clinical staff can approve a recall. Invalid
          transitions are rejected.
        </p>
      </section>
    </div>
  );
}
function Invoice({ c }) {
  const i = c.invoice;
  return (
    <>
      <div className="detail-grid">
        <section className="card">
          <div className="section-heading">
            <h2>Service invoice</h2>
            <Download href={`/billing/${i.pk}/pdf/`} className="quiet">
              Download PDF ↧
            </Download>
          </div>
          <p>
            <strong>{i.patient.name}</strong>
            <br />
            {i.patient.number}
          </p>
          <div className="invoice-line">
            <span>{i.description}</span>
            <strong>
              {c.org.currency} {i.subtotal}
            </strong>
          </div>
          <Details
            items={[
              ["Discount", i.discount],
              ["Tax rate", i.tax_rate + "%"],
              ["Total issued", i.total],
              ["Payments", i.paid],
              ["Credit notes", i.credited],
              ["Refunds", i.refunded],
              ["Outstanding balance", <strong>{i.balance}</strong>],
            ]}
          />
          <p className="fine">
            Issued values are preserved. Corrections are recorded as credits and
            refunds.
          </p>
        </section>
        <section className="card">
          <h2>Record billing entry</h2>
          <Form>
            <Fields schema={c.form} />
            <button className="button">Record entry</button>
          </Form>
        </section>
      </div>
      <section className="card section-gap">
        <h2>Payment &amp; credit history</h2>
        <Table
          headers={["When", "Type", "Amount", "Method", "Reference", "Reason"]}
          rows={c.entries.map((e) => [
            fmt(e.created_at, "datetime", c.org.timezone),
            e.kind_label,
            e.amount,
            e.method,
            e.reference,
            e.reason,
          ])}
          empty="No payment entries recorded."
        />
      </section>
    </>
  );
}
function Communication({ c }) {
  const m = c.message_item;
  return (
    <section className="card form-card">
      <div className="section-heading">
        <h2>{m.patient.name}</h2>
        <Status value={m.status} />
      </div>
      <p className="fine">
        {human(m.channel)} · {fmt(m.due, "datetime", c.org.timezone)}
      </p>
      <div className="message-preview preserve">{m.body}</div>
      <p>{m.error}</p>
      {m.status === "preview" && (
        <div className="notice info">
          Preview only — this message was not sent to anyone.
        </div>
      )}
      {["failed", "unconfigured"].includes(m.status) && (
        <Form>
          <button className="button">Queue a retry</button>
        </Form>
      )}
      <h3>Attempts</h3>
      {c.attempts.length ? (
        c.attempts.map((a) => (
          <p key={a.pk}>
            {fmt(a.created_at, "datetime", c.org.timezone)} · {human(a.state)} ·{" "}
            {a.detail}
          </p>
        ))
      ) : (
        <p className="muted">No delivery attempts yet.</p>
      )}
    </section>
  );
}
function CareBot({ c }) {
  return (
    <>
      <div className="notice info">
        <strong>{c.mode}</strong> · CareBot handles approved clinic information
        and appointment requests. Clinical questions go to staff.
      </div>
      <div className="section-heading">
        <h2>Patient handovers</h2>
        <a href={`/book/${c.org.slug}/`} target="_blank" rel="noopener">
          Preview patient experience ↗
        </a>
      </div>
      <section className="card">
        {c.items.length ? (
          c.items.map((i) => (
            <article className="handover" key={i.pk}>
              <div className="section-heading">
                <div>
                  <Status value={i.status} />
                  <h3>{i.reason}</h3>
                  <p>{i.contact || "No contact supplied"}</p>
                </div>
                <small>{fmt(i.created_at, "datetime", c.org.timezone)}</small>
              </div>
              <p className="muted">
                Owner: {i.owner?.username || "Unassigned"}
              </p>
              <details>
                <summary>View administrative conversation</summary>
                {i.messages.map((m, j) => (
                  <p className="chat-line" key={j}>
                    <strong>{human(m.role)}:</strong> {m.text}
                  </p>
                ))}
              </details>
              <Form className="inline-form">
                <input type="hidden" name="handover" value={i.pk} />
                <button
                  className="button secondary"
                  name="status"
                  value="assigned"
                >
                  Assign to me
                </button>
                <button
                  className="button secondary"
                  name="status"
                  value="closed"
                >
                  Close handover
                </button>
              </Form>
            </article>
          ))
        ) : (
          <div className="empty">
            <h3>No handovers waiting</h3>
            <p>Patient requests for a staff member will appear here.</p>
          </div>
        )}
      </section>
    </>
  );
}
function Security({ c }) {
  return (
    <section className="card form-card">
      <h2>Authenticator verification</h2>
      {c.profile.enabled ? (
        <div className="notice success">
          Two-step verification is enabled for your account.
        </div>
      ) : (
        <>
          <p>
            Scan the QR code with your authenticator, then enter the current
            code and your password.
          </p>
          <img
            className="qr"
            src={"data:image/png;base64," + c.qr}
            alt="Authenticator enrolment QR code"
          />
          <details>
            <summary>Manual setup key</summary>
            <code>{c.secret}</code>
          </details>
          <Form>
            <input type="hidden" name="action" value="enrol" />
            <label htmlFor="code">Authenticator code</label>
            <input
              id="code"
              name="code"
              autoComplete="one-time-code"
              inputMode="numeric"
              pattern="[0-9]{6}"
              maxLength={6}
              required
            />
            <label htmlFor="password">Current password</label>
            <input
              id="password"
              name="password"
              type="password"
              autoComplete="current-password"
              required
            />
            <button className="button">Enable verification</button>
          </Form>
        </>
      )}
      {c.codes.length > 0 && (
        <>
          <div className="notice warning">
            These recovery codes are shown once. Store them in your password
            manager.
          </div>
          <ul className="code-list">
            {c.codes.map((code) => (
              <li key={code}>
                <code>{code}</code>
              </li>
            ))}
          </ul>
          <a className="button" href="/">
            Continue to workspace
          </a>
        </>
      )}
      <p className="fine">
        If you lose access, a server operator must follow the documented
        identity-checked recovery procedure. There is no public bypass.
      </p>
    </section>
  );
}
function Team({ c }) {
  return (
    <div className="detail-grid">
      <section className="card">
        <h2>Clinic members</h2>
        {c.people.map((person) => (
          <article className="history-row" key={person.pk}>
            <div>
              <strong>{person.user.first_name || person.user.username}</strong>
              <small>
                <a href={`/team/${person.pk}/`}>{person.user.username}</a> ·{" "}
                {person.role_label} · {person.active ? "Active" : "Inactive"}
              </small>
              <small>
                Clinical access:{" "}
                {person.clinical_access ? "Explicit grant" : "Role default"}
              </small>
            </div>
            {person.active && person.pk !== c.member.pk && (
              <Form confirm="Deactivate this clinic membership?">
                <button
                  className="button small-button secondary"
                  name="deactivate"
                  value={person.pk}
                >
                  Deactivate
                </button>
              </Form>
            )}
          </article>
        ))}
      </section>
      <section className="card">
        <h2>Add a staff account</h2>
        <Form>
          <Fields schema={c.form} />
          <button className="button">Create staff account</button>
        </Form>
      </section>
    </div>
  );
}
function Import({ c }) {
  return (
    <>
      <section className="card form-card">
        <h2>Validate before importing</h2>
        <p>
          Only demographics or service definitions are imported. Preview expires
          in 24 hours. Commit creates every row together; any error prevents all
          writes. Duplicate warnings do not merge records.
        </p>
        <Form>
          <Fields schema={c.form} />
          <button className="button">Preview import</button>
        </Form>
      </section>
      {c.rows.length > 0 && (
        <>
          <section className="card table-card">
            <Table
              headers={["Row", "Data", "Validation"]}
              rows={c.rows.map((r) => [
                r.line,
                <>
                  {Object.entries(r.data).map(([k, v]) => (
                    <div key={k}>
                      <strong>{k}</strong>: {String(v)}
                    </div>
                  ))}
                </>,
                <>
                  {r.errors.map((e, i) => (
                    <p className="notice error" key={i}>
                      {e}
                    </p>
                  ))}
                  {r.warnings.map((w, i) => (
                    <p className="notice warning" key={i}>
                      {w}
                    </p>
                  ))}
                  {r.good && <Status value="confirmed" label="Valid" />}
                </>,
              ])}
            />
          </section>
          {c.valid ? (
            <Form>
              <input type="hidden" name="batch" value={c.batch.token} />
              <button className="button">
                Commit {c.rows.length} validated records
              </button>
            </Form>
          ) : (
            <div className="notice warning">
              Correct the errors in your source file and upload it again.
              Nothing has been imported.
            </div>
          )}
        </>
      )}
    </>
  );
}
function Platform({ c }) {
  return (
    <div className="detail-grid">
      <section className="card">
        <h2>Clinic accounts</h2>
        {c.clinics.length ? (
          c.clinics.map((o) => (
            <a className="history-row" href={"?id=" + o.pk} key={o.pk}>
              <div>
                <strong>{o.name}</strong>
                <small>
                  {o.slug} · {human(o.status)}
                </small>
              </div>
              <span>Manage →</span>
            </a>
          ))
        ) : (
          <p>No clinic accounts.</p>
        )}
      </section>
      <section className="card">
        <h2>Account metadata</h2>
        <Form>
          <Fields schema={c.form} />
          <button className="button">Save account</button>
        </Form>
        <p className="fine">
          This area manages subscriptions and account metadata. Clinical records
          require a separate authorised membership.
        </p>
      </section>
    </div>
  );
}
