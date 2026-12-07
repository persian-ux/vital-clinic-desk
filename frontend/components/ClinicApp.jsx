"use client";
import { useEffect, useRef, useState } from "react";
import { api, safePath } from "../lib/api.mjs";
import { PageContext, Form } from "./Forms";
import { PageContent, PageActions } from "./Pages";
export const initials = (value) =>
  String(value || "VP")
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((s) => s[0])
    .join("")
    .toUpperCase();
export function Brand({ href = "/" }) {
  return (
    <a className="brand" href={href}>
      <span className="brand-mark">✚</span>
      <span>
        Vital<span className="brand-small">CLINICDESK</span>
      </span>
    </a>
  );
}
export default function ClinicApp() {
  const [payload, setPayload] = useState(null),
    [error, setError] = useState(""),
    [serial, setSerial] = useState(0),
    [offline, setOffline] = useState(false);
  const loaded = useRef(false);
  async function accept(data) {
    if (data.redirect) {
      window.location.assign(safePath(data.redirect));
      return;
    }
    if (data.version !== 1 || !data.template || !data.context)
      throw new Error("Unsupported response from the clinic server.");
    setPayload(data);
    setSerial((s) => s + 1);
    setError("");
    document.title =
      (data.context.title || "Clinic workspace") + " · Vital ClinicDesk";
  }
  const reload = async () => {
    try {
      await accept(
        await api(window.location.pathname + window.location.search),
      );
    } catch (e) {
      setError(e.message);
    }
  };
  useEffect(() => {
    if (!loaded.current) {
      loaded.current = true;
      void reload();
    }
    const on = () => setOffline(false),
      off = () => setOffline(true),
      show = (e) => {
        if (e.persisted) window.location.reload();
      };
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    window.addEventListener("pageshow", show);
    if ("serviceWorker" in navigator)
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    return () => {
      window.removeEventListener("online", on);
      window.removeEventListener("offline", off);
      window.removeEventListener("pageshow", show);
    };
  }, []);
  if (error)
    return (
      <main className="public-main">
        <section className="card narrow">
          <h1>Unable to open this screen</h1>
          <p role="alert">{error}</p>
          <div className="form-actions">
            <button className="button" onClick={reload}>
              Retry
            </button>
            <a href="/login/">Sign in</a>
            <a href="/">Go to workspace</a>
          </div>
        </section>
      </main>
    );
  if (!payload)
    return (
      <main className="public-main">
        <section className="card narrow" role="status">
          <h1>Vital ClinicDesk</h1>
          <p>Loading your workspace…</p>
        </section>
      </main>
    );
  const content = <PageContent key={serial} payload={payload} />;
  return (
    <PageContext.Provider
      value={{
        payload,
        accept,
        currentPath: payload.path + window.location.search,
      }}
    >
      {offline && (
        <div className="notice warning offline-message" role="status">
          Connection interrupted. Changes are saved only when the clinic server
          confirms them.
        </div>
      )}
      {payload.layout === "public" ? (
        <div className="public-body">
          <header className="public-header">
            <Brand
              href={
                payload.context.public_org
                  ? `/book/${payload.context.public_org.slug}/`
                  : "/login/"
              }
            />
            <span>
              {payload.context.public_org?.name ||
                "A calmer day at your clinic"}
            </span>
          </header>
          <main className="public-main">
            <Messages payload={payload} />
            {content}
          </main>
          <footer className="public-footer">
            Vital ClinicDesk · by Digital Portal Official
          </footer>
        </div>
      ) : (
        <Workspace payload={payload}>{content}</Workspace>
      )}
    </PageContext.Provider>
  );
}
function Messages({ payload }) {
  return (
    <>
      {payload.messages.map((m, i) => (
        <div className={"notice " + m.tags} role="status" key={i}>
          {m.text}
        </div>
      ))}
    </>
  );
}
function Workspace({ payload, children }) {
  const c = payload.context;
  const [mobile, setMobile] = useState(false),
    [open, setOpen] = useState(false),
    [closed, setClosed] = useState(false);
  const side = useRef(null),
    toggle = useRef(null);
  useEffect(() => {
    try {
      setClosed(localStorage.getItem("vital.sidebar") === "closed");
    } catch {}
    const media = matchMedia("(max-width:900px)");
    const update = () => {
      setMobile(media.matches);
      setOpen(false);
    };
    update();
    media.addEventListener("change", update);
    return () => media.removeEventListener("change", update);
  }, []);
  useEffect(() => {
    if (!open) return;
    side.current?.querySelector("a")?.focus();
    const key = (e) => {
      if (e.key === "Escape") {
        setOpen(false);
        toggle.current?.focus();
      }
      if (e.key === "Tab") {
        const nodes = [
          toggle.current,
          ...side.current.querySelectorAll("a,button,select"),
        ].filter((n) => !n.disabled);
        const first = nodes[0],
          last = nodes.at(-1);
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, [open]);
  function toggleNav() {
    if (mobile) setOpen((v) => !v);
    else {
      setClosed((v) => !v);
      try {
        localStorage.setItem("vital.sidebar", closed ? "open" : "closed");
      } catch {}
    }
  }
  return (
    <div
      className={
        "app-body " +
        (mobile
          ? open
            ? "sidebar-mobile-open"
            : ""
          : closed
            ? "sidebar-closed"
            : "")
      }
    >
      <a className="skip" href="#main">
        Skip to content
      </a>
      <button
        className="overlay"
        aria-label="Close navigation"
        hidden={!mobile || !open}
        onClick={() => {
          setOpen(false);
          toggle.current?.focus();
        }}
      />
      <aside
        ref={side}
        id="sidebar"
        className="sidebar"
        aria-label="Main navigation"
        inert={(mobile && !open) || (!mobile && closed)}
      >
        <Brand />
        <div className="workspace">
          <span className="avatar small">{initials(c.org?.name)}</span>
          <div>
            <strong>{c.org?.name || "Platform"}</strong>
            <small>
              {c.org?.is_demo ? "Demonstration clinic" : "Clinic workspace"}
            </small>
          </div>
        </div>
        {c.clinic_memberships?.length > 1 && (
          <Form action="/choose-clinic/" className="clinic-switch">
            <label className="sr-only" htmlFor="clinic-switch">
              Clinic workspace
            </label>
            <select
              id="clinic-switch"
              name="organisation"
              defaultValue={c.org?.pk}
            >
              {c.clinic_memberships.map((m) => (
                <option value={m.organisation.pk} key={m.pk}>
                  {m.organisation.name}
                </option>
              ))}
            </select>
            <button className="button secondary">Switch clinic</button>
          </Form>
        )}
        <nav>
          {c.nav_items?.map((item, i) => (
            <div key={item.url}>
              {(i === 0 || c.nav_items[i - 1].group !== item.group) && (
                <span className="nav-group">{item.group}</span>
              )}
              <a
                className={
                  "nav-link " +
                  ((
                    item.url === "/"
                      ? payload.path === "/"
                      : payload.path.startsWith(item.url)
                  )
                    ? "active"
                    : "")
                }
                href={item.url}
              >
                <svg aria-hidden="true">
                  <use href={"/static/icons.svg#" + item.icon} />
                </svg>
                {item.title}
              </a>
            </div>
          ))}
          {c.user?.is_superuser && (
            <a className="nav-link" href="/platform/">
              Platform administration
            </a>
          )}
        </nav>
        <div className="sidebar-bottom">
          <a href="/help/">
            Help &amp; workflows <span>↗</span>
          </a>
          <small>by Digital Portal Official</small>
        </div>
      </aside>
      <div className="shell">
        <header className="topbar">
          <button
            ref={toggle}
            className="icon-button"
            aria-label="Toggle navigation"
            aria-expanded={mobile ? open : !closed}
            aria-controls="sidebar"
            onClick={toggleNav}
          >
            ☰
          </button>
          <div className="breadcrumb">
            Workspace <span>/</span>
            {c.title || "Dashboard"}
          </div>
          <div className="header-right">
            <a className="quiet" href="/security/">
              Account security
            </a>
            <span className="avatar small">{initials(c.user?.username)}</span>
            <div className="profile-name">
              <strong>{c.user?.first_name || c.user?.username}</strong>
              <small>{c.member?.role_label || "Administrator"}</small>
            </div>
            <Form action="/logout/" className="signout">
              <button
                className="icon-button"
                aria-label="Sign out"
                title="Sign out"
              >
                ↪
              </button>
            </Form>
          </div>
        </header>
        <main id="main" tabIndex={-1}>
          <div className="page-heading">
            <div>
              <p className="eyebrow">VITAL CLINICDESK</p>
              <h1>{c.title}</h1>
              <p className="muted">
                {payload.template === "dashboard"
                  ? "A clear view of your clinic, today."
                  : c.subtitle}
              </p>
            </div>
            <div className="form-actions">
              <PageActions payload={payload} />
            </div>
          </div>
          {c.org && !c.org.writable && (
            <div className="notice warning">
              This clinic is read only. Your records remain available to
              authorised users.
            </div>
          )}
          <Messages payload={payload} />
          {children}
          <footer className="footer">
            <span>Vital ClinicDesk + CareBot</span>
            <span>Thoughtful care. Organised days.</span>
          </footer>
        </main>
      </div>
    </div>
  );
}
