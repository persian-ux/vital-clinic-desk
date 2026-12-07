"use client";
import { useState, useEffect, useRef } from "react";
import { Form, Fields, Select, SlotFinder, usePage } from "./Forms";
import { api } from "../lib/api.mjs";
import { fmt } from "./Common";
export function PublicPage({ payload: p }) {
  const c = p.context;
  if (p.template === "login")
    return (
      <div className="auth-layout">
        <section className="auth-story">
          <span className="pill">Your clinic, connected</span>
          <h1>
            More time for
            <br />
            <em>better care.</em>
          </h1>
          <p>
            Appointments, follow-ups and patient administration in one
            considered workspace.
          </p>
          <div className="story-cards">
            {[
              "A clearer schedule",
              "Timely follow-ups",
              "Access you control",
            ].map((v, i) => (
              <div key={v}>
                <b>0{i + 1}</b>
                <span>{v}</span>
              </div>
            ))}
          </div>
        </section>
        <section className="auth-form">
          <p className="eyebrow">STAFF WORKSPACE</p>
          <h2>Welcome back</h2>
          <p className="muted">Sign in with your clinic account.</p>
          {c.problem && (
            <div className="notice error" role="alert">
              {c.problem}
            </div>
          )}
          <Form>
            <label htmlFor="username">Username</label>
            <input
              id="username"
              name="username"
              autoComplete="username"
              maxLength={150}
              required
              autoFocus
            />
            <label htmlFor="password">Password</label>
            <input
              id="password"
              name="password"
              type="password"
              autoComplete="current-password"
              required
            />
            <button className="button full" type="submit">
              Sign in securely <span>→</span>
            </button>
          </Form>
          <a className="subtle-link" href="/password-reset/">
            Forgot your password?
          </a>
          <p className="fine">
            First installation? Create your clinic owner using the included
            setup tools.
          </p>
        </section>
      </div>
    );
  if (p.template === "mfa")
    return (
      <section className="card narrow">
        <p className="eyebrow">SECOND-STEP VERIFICATION</p>
        <h1>Verify it&apos;s you</h1>
        <p className="muted">
          Enter your authenticator code or an unused recovery code.
        </p>
        {c.problem && (
          <div className="notice error" role="alert">
            {c.problem}
          </div>
        )}
        <Form>
          <label htmlFor="code">Verification code</label>
          <input
            id="code"
            name="code"
            autoComplete="one-time-code"
            maxLength={128}
            required
            autoFocus
          />
          <button className="button">Verify and sign in</button>
        </Form>
      </section>
    );
  if (p.template === "booking")
    return (
      <>
        <div className="public-intro">
          <span className="pill">{c.public_org.name}</span>
          <h1>
            Your next visit,
            <br />
            <em>made simple.</em>
          </h1>
          <p>
            Choose your preferred appointment. Reception will review your
            request and confirm the time.
          </p>
        </div>
        <div className="booking-grid">
          <section className="card">
            <h2>Request an appointment</h2>
            <Form>
              <Fields schema={c.form} />
              <SlotFinder endpoint={`/book/${c.public_org.slug}/slots/`} />
              <h3>Your contact details</h3>
              <Fields schema={c.person_form} />
              <button className="button full">
                Submit appointment request →
              </button>
              <p className="fine">
                This request does not reserve a slot until reception confirms
                it. For medical questions, contact a clinician.
              </p>
            </Form>
          </section>
          <aside>
            <section className="card soft">
              <h2>We&apos;re here to help</h2>
              <p>{c.public_org.address}</p>
              <p>{c.public_org.phone}</p>
              <p>{c.public_org.email}</p>
            </section>
            <Chat slug={c.public_org.slug} />
          </aside>
        </div>
      </>
    );
  if (p.template === "booking_success")
    return (
      <section className="card narrow">
        <span className="pill">REQUEST RECEIVED</span>
        <h1>Thank you. Reception will be in touch.</h1>
        <p>
          Your appointment request has been received. This is not yet a
          confirmed reservation. Reception will review availability and contact
          you.
        </p>
        <a href={`/book/${c.public_org.slug}/`}>Return to clinic booking</a>
      </section>
    );
  if (p.template === "manage_link")
    return (
      <section className="card narrow">
        <p className="eyebrow">SECURE APPOINTMENT MANAGEMENT</p>
        {c.done ? (
          <>
            <h1>Your change is saved</h1>
            <p>
              The appointment has been updated. This one-time link is now
              closed.
            </p>
          </>
        ) : (
          <>
            <h1>Your appointment</h1>
            <p>
              {c.a.service.name} · {c.a.doctor.name}
              <br />
              {fmt(c.a.start, "datetime", c.a.branch.timezone)} ·{" "}
              {c.a.branch.name}
            </p>
            <p className="fine">
              Branch timezone: {c.a.branch.timezone}. Changes are subject to the
              clinic&apos;s cutoff and availability.
            </p>
            {c.problem && <div className="notice error">{c.problem}</div>}
            <Form>
              <Select
                name="action"
                label="Action"
                choices={[
                  ["confirm", "Confirm current time"],
                  ["reschedule", "Request a different available time"],
                  ["cancel", "Cancel appointment"],
                ]}
              />
              <label htmlFor="start">New time, only for rescheduling</label>
              <input type="datetime-local" name="start" id="start" />
              <button className="button">Confirm change</button>
            </Form>
          </>
        )}
      </section>
    );
  const reset = p.template.split("/").at(-1);
  const text = {
    password_reset: [
      "Reset your password",
      "Enter your account email. If an eligible account exists and email delivery is configured, you will receive a reset link.",
    ],
    password_reset_done: [
      "Check your email",
      "If an eligible account exists, a reset message will be sent. If email is not configured, ask your clinic administrator to use the documented local recovery procedure.",
    ],
    password_reset_confirm: c.validlink
      ? [
          "Choose a new password",
          "Use a unique password of at least 12 characters.",
        ]
      : [
          "Reset link unavailable",
          "This link is invalid or has expired. Request a new password reset.",
        ],
    password_reset_complete: [
      "Password updated",
      "You can now sign in with your new password.",
    ],
  }[reset];
  if (text)
    return (
      <section className="card narrow">
        <h1>{text[0]}</h1>
        <p>{text[1]}</p>
        {c.form && (
          <Form>
            <Fields schema={c.form} />
            <button className="button">Continue</button>
          </Form>
        )}
        <a href="/login/">Return to sign in</a>
      </section>
    );
  return (
    <section className="card narrow">
      <h1>Page unavailable</h1>
      <a href="/login/">Return to sign in</a>
    </section>
  );
}
function Chat({ slug }) {
  const { payload } = usePage();
  const feed = useRef(null);
  const [messages, setMessages] = useState([
      {
        role: "assistant",
        text: "Hello! I can help with clinic information and appointment requests.",
      },
    ]),
    [input, setInput] = useState(""),
    [contact, setContact] = useState(""),
    [handover, setHandover] = useState(false),
    [busy, setBusy] = useState(false),
    [booking, setBooking] = useState(false);
  useEffect(() => {
    if (feed.current) feed.current.scrollTop = feed.current.scrollHeight;
  }, [messages]);
  async function send(data) {
    if (busy) return;
    setBusy(true);
    if (!data.handover) {
      setMessages((m) => [...m, { role: "user", text: data.message }]);
      setInput("");
    }
    try {
      const r = await api(`/book/${slug}/chat/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": payload.csrf_token,
        },
        body: JSON.stringify(data),
      });
      if (r.redirect)
        throw Error("Your session expired. Reload and try again.");
      setMessages((m) => [...m, { role: "assistant", text: r.answer }]);
      if (r.action === "handover") setHandover(true);
      if (r.action === "booking") setBooking(true);
      if (data.handover) setHandover(false);
    } catch (e) {
      setMessages((m) => [...m, { role: "assistant", text: e.message }]);
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="card chat-widget">
      <div className="section-heading">
        <h2>Vital CareBot</h2>
        <span className="pill">Clinic assistant</span>
      </div>
      <p className="fine">
        Ask about approved clinic information. Please do not share medical
        details here.
      </p>
      <div ref={feed} className="chat-messages" aria-live="polite">
        {messages.map((m, i) => (
          <p className={"chat-bubble " + m.role} dir="auto" key={i}>
            {m.text}
          </p>
        ))}
        {booking && (
          <a className="button secondary" href="#id_branch">
            Choose appointment details ↑
          </a>
        )}
      </div>
      <form
        className="chat-form"
        onSubmit={(e) => {
          e.preventDefault();
          if (input.trim()) void send({ message: input.trim() });
        }}
      >
        <label className="sr-only" htmlFor="chat-input">
          Your message
        </label>
        <input
          id="chat-input"
          maxLength={500}
          placeholder="Ask a clinic question…"
          required
          value={input}
          onChange={(e) => setInput(e.target.value)}
        />
        <button className="button" disabled={busy}>
          Send
        </button>
      </form>
      {handover && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (contact.trim())
              void send({
                message: "Please contact me",
                handover: true,
                contact: contact.trim(),
              });
          }}
        >
          <label htmlFor="handover-contact">Your preferred contact</label>
          <input
            id="handover-contact"
            maxLength={180}
            value={contact}
            onChange={(e) => setContact(e.target.value)}
            required
          />
          <button className="button secondary" disabled={busy}>
            Ask reception to contact me
          </button>
        </form>
      )}
    </section>
  );
}
