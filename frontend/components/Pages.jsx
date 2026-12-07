"use client";
import { Form, Fields, Select, Download, SlotFinder } from "./Forms";
import {
  fmt,
  human,
  Status,
  Details,
  Table,
  Pagination,
  Visit,
} from "./Common";
import { DetailPage } from "./RecordPages";
import { PublicPage } from "./PublicPages";
export function PageActions({ payload: p }) {
  const c = p.context;
  if (
    ["dashboard", "appointments", "calendar"].includes(p.template) &&
    c.can_schedule
  )
    return (
      <a className="button" href="/appointments/new/">
        + Book appointment
      </a>
    );
  if (p.template === "table")
    return (
      <>
        {p.path === "/patients/" && (
          <>
            <a className="button secondary" href="/import/patients/">
              Import patients
            </a>
            <Download href="/patients/export/">Export CSV</Download>
          </>
        )}
        {p.path === "/directory/services/" && (
          <a className="button secondary" href="/import/services/">
            Import services
          </a>
        )}
        {c.new_url && (
          <a className="button" href={c.new_url}>
            + Add record
          </a>
        )}
      </>
    );
  if (p.template === "form")
    return (
      <a className="quiet" href={c.back}>
        ← Back
      </a>
    );
  if (p.template === "appointment_detail")
    return (
      <>
        <a className="button secondary" href="/appointments/">
          ← Appointments
        </a>
        <Download href={`/appointments/${c.a.pk}/pdf/`}>
          Appointment slip
        </Download>
      </>
    );
  if (p.template === "patient_detail")
    return (
      <a className="button secondary" href="/patients/">
        ← Patients
      </a>
    );
  if (p.template === "import")
    return (
      <Download href={p.path + "?template=csv"}>Download CSV template</Download>
    );
  return null;
}
export function PageContent({ payload: p }) {
  const c = p.context;
  if (p.layout === "public") return <PublicPage payload={p} />;
  switch (p.template) {
    case "dashboard":
      return <Dashboard c={c} />;
    case "table":
      return (
        <>
          {c.tabs?.length > 0 && (
            <div className="tabs">
              {c.tabs.map(([label, url]) => (
                <a href={url} key={url}>
                  {label}
                </a>
              ))}
            </div>
          )}
          <section className="card table-card">
            <Form method="get" className="filter-row">
              <input
                name="q"
                defaultValue={p.query.q || ""}
                placeholder="Search records"
                aria-label="Search"
              />
              <button className="button secondary">Search</button>
              <a href={p.path}>Reset</a>
            </Form>
            <Table
              headers={[...c.headers, "Action"]}
              rows={c.page.items.map((r) => [
                ...r.cells,
                r.url ? (
                  <a href={r.url} className="table-action">
                    Open ↗
                  </a>
                ) : (
                  ""
                ),
              ])}
            />
            <Pagination page={c.page} />
          </section>
        </>
      );
    case "form":
      return (
        <section className="card form-card">
          {c.hint && <p className="notice info">{c.hint}</p>}
          <Form>
            <Fields schema={c.form} />
            {c.booking_form && <SlotFinder endpoint="/api/slots/" />}
            <div className="form-actions">
              <button className="button">Save changes</button>
              <a className="button secondary" href={c.back}>
                Cancel
              </a>
            </div>
          </Form>
        </section>
      );
    case "appointments":
      return <Appointments p={p} />;
    case "calendar":
      return <Calendar p={p} />;
    case "reports":
      return <Reports p={p} />;
    case "help":
      return <Help />;
    default:
      return <DetailPage payload={p} />;
  }
}
function Dashboard({ c }) {
  const cards = [
    ["▦", "Appointments today", c.visits, "All scheduled states", ""],
    [
      "◷",
      "Waiting for consultation",
      c.waiting,
      "Checked in at reception",
      "amber",
    ],
    [
      "✓",
      "Visits completed",
      c.completed,
      "Today's appointment cohort",
      "blue",
    ],
    [
      "↻",
      "Recalls due",
      c.recall_count ?? "—",
      "Approved follow-ups to action",
      "lilac",
    ],
  ];
  return (
    <>
      <section className="welcome-panel">
        <div>
          <span className="pill light">{fmt(c.today, "date")}</span>
          <h2>Care starts with a well-planned day.</h2>
          <p>Keep your appointments moving and your follow-ups on track.</p>
        </div>
        <div className="welcome-symbol" aria-hidden="true">
          ✚
        </div>
      </section>
      <div className="metrics">
        {cards.map(([icon, title, value, sub, color]) => (
          <article className="metric" key={title}>
            <span className={"metric-icon " + color}>{icon}</span>
            <span>{title}</span>
            <strong>{value}</strong>
            <small>{sub}</small>
          </article>
        ))}
      </div>
      <div className="dashboard-grid">
        <section className="card">
          <div className="section-heading">
            <div>
              <p className="eyebrow">UP NEXT</p>
              <h2>Upcoming appointments</h2>
            </div>
            {c.can_schedule && <a href="/appointments/">View all →</a>}
          </div>
          {c.can_schedule ? (
            <div className="visit-list">
              {c.upcoming.length ? (
                c.upcoming.map((a) => (
                  <Visit key={a.pk} a={a} zone={c.org.timezone} />
                ))
              ) : (
                <div className="empty">
                  <span className="empty-icon">▦</span>
                  <h3>Your next visit starts here</h3>
                  <p>
                    Add an appointment or review your public booking requests.
                  </p>
                  <a className="button secondary" href="/appointments/new/">
                    Book an appointment
                  </a>
                </div>
              )}
            </div>
          ) : (
            <div className="empty">
              <h3>Welcome to your workspace</h3>
              <p>
                Your role provides access to the reports and financial records
                shown in the navigation.
              </p>
            </div>
          )}
        </section>
        <div className="side-stack">
          <section className="card">
            <p className="eyebrow">RECEPTION DESK</p>
            <h2>Needs attention</h2>
            {c.can_schedule && (
              <a className="attention" href="/appointments/?status=requested">
                <span>
                  Booking requests<small>Waiting for confirmation</small>
                </span>
                <b>{c.requests}</b>
              </a>
            )}
            {c.can_recalls && (
              <a className="attention" href="/recalls/">
                <span>
                  Recalls to action<small>Approved follow-ups</small>
                </span>
                <b>{c.recall_count}</b>
              </a>
            )}
            {c.reminder_issues !== null && (
              <a className="attention" href="/communications/">
                <span>
                  Communication issues<small>Review delivery outcomes</small>
                </span>
                <b>{c.reminder_issues}</b>
              </a>
            )}
          </section>
          <section className="card soft">
            <p className="eyebrow">PATIENT EXPERIENCE</p>
            <h2>A helping hand, before the visit.</h2>
            <p>
              CareBot helps with approved clinic information and appointment
              requests.
            </p>
            <a href={`/book/${c.org.slug}/`} target="_blank" rel="noopener">
              Open patient booking ↗
            </a>
          </section>
          <p className="worker-note">
            <span className={"dot " + (c.worker_ok ? "green" : "")} />
            {c.worker_ok
              ? "Notification worker is running"
              : "Notification worker is not reporting. Start the worker for reminders."}
          </p>
        </div>
      </div>
    </>
  );
}
function Appointments({ p }) {
  const c = p.context,
    q = p.query;
  return (
    <>
      <div className="tabs">
        <a className="active" href="/appointments/">
          All appointments
        </a>
        <a href="/calendar/">Day calendar</a>
        <a href="/calendar/?view=week">Week calendar</a>
        <a href="/appointments/?status=requested">Booking requests</a>
        <a href="/appointments/?status=checked_in">Waiting queue</a>
      </div>
      <section className="card table-card">
        <Form method="get" className="filter-row">
          <input
            name="q"
            placeholder="Patient name or record number"
            defaultValue={q.q || ""}
            aria-label="Patient search"
          />
          <Select
            name="status"
            label="Appointment status"
            empty="All states"
            choices={c.statuses}
            value={q.status}
          />
          <Select
            name="branch"
            label="Branch"
            empty="All assigned branches"
            choices={c.allowed_branches}
            value={q.branch}
          />
          <input
            type="date"
            name="from"
            defaultValue={q.from || ""}
            aria-label="From date"
          />
          <input
            type="date"
            name="to"
            defaultValue={q.to || ""}
            aria-label="To date"
          />
          <button className="button secondary">Filter</button>
        </Form>
        <Table
          headers={[
            "Patient",
            "Appointment",
            "Clinician / branch",
            "Service",
            "Status",
            "Action",
          ]}
          rows={c.page.items.map((a) => [
            <>
              <strong>{a.patient.name}</strong>
              <small>{a.patient.number}</small>
            </>,
            <>
              {fmt(a.start, "datetime", c.org.timezone)}
              <small>Ends {fmt(a.end, "time", c.org.timezone)}</small>
            </>,
            <>
              {a.doctor.name}
              <small>{a.branch.name}</small>
            </>,
            a.service.name,
            <Status value={a.status} label={a.status_label} />,
            <a href={`/appointments/${a.pk}/`}>Open ↗</a>,
          ])}
          empty="No appointments found. Change your filters or book a new visit."
        />
        <Pagination page={c.page} />
      </section>
    </>
  );
}
function Calendar({ p }) {
  const c = p.context,
    q = p.query;
  const dateLink = (date) => {
    const v = new URLSearchParams(q);
    v.set("date", date);
    return "/calendar/?" + v;
  };
  return (
    <>
      <div className="calendar-toolbar">
        <a className="button secondary" href={dateLink(c.previous)}>
          ← Previous
        </a>
        <strong>{fmt(c.day, "date")}</strong>
        <a className="button secondary" href={dateLink(c.next_day)}>
          Next →
        </a>
        <a href="/calendar/">Today</a>
        <a href={`/calendar/?date=${c.day}&view=week`}>Week view</a>
        <a href="/appointments/">List view</a>
      </div>
      <Form method="get" className="filter-row card">
        <input
          type="date"
          name="date"
          defaultValue={c.day}
          aria-label="Calendar date"
        />
        <input
          type="hidden"
          name="view"
          value={c.span === 7 ? "week" : "day"}
        />
        <Select
          name="branch"
          label="Branch"
          choices={c.allowed_branches}
          value={q.branch}
          empty="All permitted branches"
        />
        <Select
          name="doctor"
          label="Clinician"
          choices={c.doctors}
          value={q.doctor}
          empty="All permitted clinicians"
        />
        <Select
          name="room"
          label="Room"
          choices={c.rooms}
          value={q.room}
          empty="All rooms"
        />
        <Select
          name="status"
          label="Status"
          choices={c.statuses}
          value={q.status}
          empty="All states"
        />
        <button className="button secondary">Apply filters</button>
      </Form>
      <p className="fine">Calendar times are displayed in {c.org.timezone}.</p>
      <div className={"calendar-grid " + (c.span === 7 ? "week" : "")}>
        {c.days.map((day) => (
          <section className="card calendar-day" key={day.date}>
            <div className="section-heading">
              <h3>{fmt(day.date, "date")}</h3>
            </div>
            {day.visits.length ? (
              day.visits.map((a) => (
                <a
                  className={"calendar-event " + a.status}
                  href={`/appointments/${a.pk}/`}
                  key={a.pk}
                >
                  <span>
                    {fmt(a.start, "time", c.org.timezone)} –{" "}
                    {fmt(a.end, "time", c.org.timezone)}
                  </span>
                  <strong>{a.patient.name}</strong>
                  <small>
                    {a.doctor.name} · {a.service.name}
                  </small>
                  <Status value={a.status} label={a.status_label} />
                </a>
              ))
            ) : (
              <p className="muted">No visits scheduled.</p>
            )}
          </section>
        ))}
      </div>
    </>
  );
}
function Reports({ p }) {
  const c = p.context,
    d = c.data,
    q = p.query;
  const choices = [
    ["appointments", "Appointments"],
    ["recalls", "Recall outcomes"],
    ["communications", "Communication states"],
    ...(c.can_bill ? [["finance", "Invoice settlement"]] : []),
  ];
  return (
    <>
      <section className="card">
        <Form method="get" className="filter-row">
          <Select name="kind" label="Report" choices={choices} value={d.kind} />
          <label>
            From
            <input name="from" type="date" defaultValue={q.from || ""} />
          </label>
          <label>
            To
            <input name="to" type="date" defaultValue={q.to || ""} />
          </label>
          <Select
            name="branch"
            label="Branch"
            choices={c.allowed_branches}
            value={q.branch}
            empty="All assigned branches"
          />
          <button className="button secondary">Apply filters</button>
        </Form>
        <p className="fine">{d.rule}</p>
        <div className="metrics">
          {d.summary.map(([label, value]) => (
            <article className="metric" key={label}>
              <span>{label}</span>
              <strong>{value}</strong>
            </article>
          ))}
        </div>
        {d.truncated && (
          <div className="notice warning">
            More than 2000 records match. Refine your filters to export a
            complete selection.
          </div>
        )}
        <div className="form-actions">
          <Download href={`/reports/export/?${c.query}&format=csv`}>
            Export CSV
          </Download>
          <Download href={`/reports/export/?${c.query}&format=xlsx`}>
            Export Excel
          </Download>
        </div>
      </section>
      {d.groupings?.length > 0 && (
        <div className="two-col">
          {d.groupings.map((g) => (
            <section className="card" key={g.title}>
              <h2>By {g.title.toLowerCase()}</h2>
              <Table
                headers={[g.title, "Visits"]}
                rows={g.rows.map(([label, count]) => [human(label), count])}
              />
            </section>
          ))}
        </div>
      )}
      <section className="card table-card">
        <Table headers={d.headers} rows={c.page.items} />
        <Pagination page={c.page} />
      </section>
    </>
  );
}
function Help() {
  return (
    <div className="help-grid">
      <section className="card">
        <p className="eyebrow">RECEPTION</p>
        <h2>Keep the day moving</h2>
        <ol>
          <li>
            Add or find the patient. Check their identity and contact
            permissions.
          </li>
          <li>Book an appointment using the correct branch and clinician.</li>
          <li>Review public requests and confirm the available time.</li>
          <li>Check the patient in on arrival.</li>
          <li>Record follow-up contact outcomes.</li>
        </ol>
      </section>
      <section className="card">
        <p className="eyebrow">CLINICIANS</p>
        <h2>Record and recall</h2>
        <ol>
          <li>Start the consultation from the appointment.</li>
          <li>Record your encounter note and sign it when final.</li>
          <li>Use an addendum for later corrections.</li>
          <li>Create and approve the next recall date.</li>
          <li>Complete the appointment when the visit ends.</li>
        </ol>
      </section>
      <section className="card">
        <p className="eyebrow">ADMINISTRATION</p>
        <h2>Set up your clinic</h2>
        <p>
          Configure branches, rooms, services and doctors. Add separate
          working-hour intervals to represent lunch breaks. Record leave before
          taking new bookings.
        </p>
        <p>
          Each staff account has a role and assigned branches. Grant
          clinical-note access deliberately.
        </p>
      </section>
      <section className="card">
        <p className="eyebrow">COMMUNICATIONS</p>
        <h2>Know what was sent</h2>
        <p>
          Preview means no message was sent. Provider acceptance does not
          guarantee delivery. An uncertain result requires checking before
          retrying.
        </p>
        <p>
          The notification worker must remain running for automatic reminders.
          See the quick-start guide for its startup command.
        </p>
      </section>
    </div>
  );
}
