"use client";
import { usePage } from "./Forms";
export function human(value) {
  return String(value || "")
    .replaceAll("_", " ")
    .replace(/\b\w/g, (m) => m.toUpperCase());
}
export function fmt(value, type = "datetime", zone) {
  if (!value) return "—";
  if (type === "date" || /^\d{4}-\d{2}-\d{2}$/.test(value))
    return new Date(value + "T12:00:00Z").toLocaleDateString("en-GB", {
      day: "numeric",
      month: "short",
      year: "numeric",
      timeZone: "UTC",
    });
  const options =
    type === "time"
      ? { hour: "2-digit", minute: "2-digit" }
      : {
          day: "numeric",
          month: "short",
          year: "numeric",
          hour: "2-digit",
          minute: "2-digit",
        };
  try {
    return new Intl.DateTimeFormat("en-GB", {
      ...options,
      timeZone: zone || "Asia/Karachi",
      hour12: false,
    }).format(new Date(value));
  } catch {
    return String(value);
  }
}
export function Status({ value, label }) {
  return (
    <span className={"status " + (value || "")}>{label || human(value)}</span>
  );
}
export function Details({ items }) {
  return (
    <dl className="details">
      {items.map(([label, value]) => (
        <div className="detail-pair" key={label}>
          <dt>{label}</dt>
          <dd>{value ?? "—"}</dd>
        </div>
      ))}
    </dl>
  );
}
export function Table({
  headers,
  rows,
  empty = "No records in this selection.",
}) {
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            {headers.map((h, i) => (
              <th key={i}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.length ? (
            rows.map((row, i) => (
              <tr key={i}>
                {row.map((cell, j) => (
                  <td key={j}>{cell ?? "—"}</td>
                ))}
              </tr>
            ))
          ) : (
            <tr>
              <td colSpan={headers.length}>
                <div className="empty">{empty}</div>
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
export function Pagination({ page }) {
  const { payload } = usePage();
  if (!page) return null;
  const href = (n) => {
    const p = new URLSearchParams(payload.query);
    p.set("page", n);
    return payload.path + "?" + p;
  };
  return (
    <div className="pagination">
      <span>
        {page.count} records · Page {page.number} of {page.pages}
      </span>
      <div>
        {page.previous && <a href={href(page.previous)}>← Previous</a>}
        {page.next && <a href={href(page.next)}>Next →</a>}
      </div>
    </div>
  );
}
export function Visit({ a, zone }) {
  return (
    <a className="visit" href={`/appointments/${a.pk}/`}>
      <div className="visit-time">
        <strong>{fmt(a.start, "time", zone)}</strong>
        <small>{fmt(a.start.slice(0, 10), "date")}</small>
      </div>
      <div className="visit-patient">
        <strong>{a.patient.name}</strong>
        <small>
          {a.service.name} · {a.doctor.name}
        </small>
      </div>
      <Status value={a.status} label={a.status_label} />
      <span className="arrow">↗</span>
    </a>
  );
}
