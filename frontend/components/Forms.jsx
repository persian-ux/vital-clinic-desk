"use client";
import { createContext, useContext, useState } from "react";
import { api, apiPath } from "../lib/api.mjs";
export const PageContext = createContext(null);
export const usePage = () => useContext(PageContext);
export function Form({
  children,
  action,
  method = "post",
  className = "data-form",
  confirm,
  ...props
}) {
  const { payload, accept, currentPath } = usePage();
  const [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  async function submit(event) {
    event.preventDefault();
    if (busy || (confirm && !window.confirm(confirm))) return;
    const form = event.currentTarget;
    const data = new FormData(form, event.nativeEvent.submitter);
    setBusy(true);
    setError("");
    try {
      if (method.toLowerCase() === "get") {
        const query = new URLSearchParams();
        for (const [k, v] of data)
          if (typeof v === "string") query.append(k, v);
        window.location.assign(
          (action || window.location.pathname) + "?" + query,
        );
        return;
      }
      data.set("csrfmiddlewaretoken", payload.csrf_token);
      await accept(
        await api(action || currentPath, {
          method: "POST",
          headers: { "X-CSRFToken": payload.csrf_token },
          body: data,
        }),
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <form
      {...props}
      method={method}
      className={className}
      onSubmit={submit}
      aria-busy={busy}
    >
      {error && (
        <div className="notice error" role="alert">
          {error}
        </div>
      )}
      <fieldset disabled={busy} className="form-fields">
        {children}
      </fieldset>
      {busy && (
        <p role="status" className="fine">
          Saving…
        </p>
      )}
    </form>
  );
}
export function Fields({ schema }) {
  if (!schema) return null;
  return (
    <>
      {schema.errors.map((e, i) => (
        <div className="notice error" role="alert" key={i}>
          {e}
        </div>
      ))}
      {schema.fields.map((field) => (
        <Field field={field} key={field.name} />
      ))}
    </>
  );
}
function Field({ field: f }) {
  const common = {
    ...f.attrs,
    name: f.name,
    id: f.id,
    required: f.required,
    disabled: f.disabled,
    "aria-invalid": f.errors.length ? true : undefined,
    "aria-describedby": f.help || f.errors.length ? f.id + "_help" : undefined,
  };
  let control;
  if (f.type === "select")
    control = (
      <select
        {...common}
        multiple={f.multiple}
        defaultValue={
          f.multiple
            ? f.value || []
            : Array.isArray(f.value)
              ? f.value[0]
              : f.value || ""
        }
      >
        {f.choices.map((c, i) => (
          <option value={c.value} key={i}>
            {c.group ? c.group + " — " : ""}
            {c.label}
          </option>
        ))}
      </select>
    );
  else if (f.type === "textarea")
    control = <textarea {...common} defaultValue={f.value ?? ""} />;
  else if (f.type === "checkbox")
    control = <input {...common} type="checkbox" defaultChecked={!!f.value} />;
  else if (f.type === "file") control = <input {...common} type="file" />;
  else
    control = <input {...common} type={f.type} defaultValue={f.value ?? ""} />;
  if (f.type === "hidden") return control;
  return (
    <div className={"field " + (f.type === "checkbox" ? "checkbox-field" : "")}>
      {f.type === "checkbox" ? (
        <label htmlFor={f.id}>
          {control} {f.label}
        </label>
      ) : (
        <>
          <label htmlFor={f.id}>
            {f.label}
            {f.required ? " *" : ""}
          </label>
          {control}
        </>
      )}
      <div id={f.id + "_help"}>
        {f.help && <p className="helptext">{f.help}</p>}
        {f.errors.map((e, i) => (
          <p className="field-error" role="alert" key={i}>
            {e}
          </p>
        ))}
      </div>
    </div>
  );
}
export function Select({ name, label, choices, value, empty, ...props }) {
  return (
    <label>
      {label}
      <select
        name={name}
        aria-label={label}
        defaultValue={value ?? ""}
        {...props}
      >
        {empty !== undefined && <option value="">{empty}</option>}
        {choices.map((choice, i) => (
          <option key={i} value={Array.isArray(choice) ? choice[0] : choice.pk}>
            {Array.isArray(choice) ? choice[1] : choice.name}
          </option>
        ))}
      </select>
    </label>
  );
}
export function Download({ href, children, className = "button secondary" }) {
  return (
    <a href={apiPath(href)} className={className}>
      {children}
    </a>
  );
}
export function SlotFinder({ endpoint }) {
  const [slots, setSlots] = useState([]),
    [message, setMessage] = useState(""),
    [busy, setBusy] = useState(false),
    [selected, setSelected] = useState("");
  async function find(event) {
    const form = event.currentTarget.closest("form");
    const start = form.elements.namedItem("start");
    const query = new URLSearchParams();
    for (const key of ["branch", "doctor", "service", "room"]) {
      const value = form.elements.namedItem(key)?.value;
      if (value) query.set(key, value);
    }
    query.set("date", start?.value.slice(0, 10) || "");
    setBusy(true);
    setMessage("Checking available times…");
    setSlots([]);
    try {
      const data = await api(endpoint + "?" + query);
      if (data.redirect)
        throw new Error("Your session has expired. Reload to sign in.");
      setSlots(data.slots || []);
      setMessage(
        data.slots?.length
          ? ""
          : "No available times. Try another date or clinician.",
      );
    } catch (e) {
      setMessage(e.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="slot-helper">
      <button
        type="button"
        className="button secondary"
        disabled={busy}
        onClick={find}
      >
        Find available times
      </button>
      <div id="slot-results" aria-live="polite">
        {message}
        {slots.map((s) => (
          <button
            key={s.value}
            type="button"
            className={selected === s.value ? "selected" : ""}
            onClick={(e) => {
              e.currentTarget
                .closest("form")
                .elements.namedItem("start").value = s.value.slice(0, 16);
              setSelected(s.value);
            }}
          >
            {s.label}
          </button>
        ))}
      </div>
    </div>
  );
}
