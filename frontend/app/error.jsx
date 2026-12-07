"use client";
export default function ErrorPage({ reset }) {
  return (
    <main className="public-main">
      <section className="card narrow">
        <h1>Unable to load this screen</h1>
        <p>Please retry. No changes have been confirmed.</p>
        <button className="button" onClick={reset}>
          Try again
        </button>
      </section>
    </main>
  );
}
