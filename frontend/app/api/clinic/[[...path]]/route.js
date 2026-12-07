import { NextResponse } from "next/server";
export const runtime = "nodejs";
export const dynamic = "force-dynamic";
const MAX_BODY = 6 * 1024 * 1024;
const error = (message, status) =>
  NextResponse.json(
    { error: message },
    {
      status,
      headers: {
        "Cache-Control": "no-store, private",
        "X-Content-Type-Options": "nosniff",
      },
    },
  );

async function proxyRequest(request, { params }) {
  const { path = [] } = await params;
  if (path.some((p) => p === "." || p === ".." || /[\\/\u0000-\u001f]/.test(p)))
    return error("Invalid path.", 400);
  let backend, app;
  try {
    backend = new URL(process.env.BACKEND_ORIGIN || "http://127.0.0.1:8000");
    app = new URL(process.env.APP_ORIGIN || "http://localhost:3000");
    if (
      !["http:", "https:"].includes(backend.protocol) ||
      !["http:", "https:"].includes(app.protocol) ||
      backend.username ||
      backend.password ||
      backend.pathname !== "/" ||
      app.pathname !== "/"
    )
      throw Error();
  } catch {
    return error("Server origin configuration is invalid.", 503);
  }
  const webhook = path.join("/") === "webhooks/whatsapp";
  const unsafe = !["GET", "HEAD", "OPTIONS"].includes(request.method);
  if (unsafe && !webhook && request.headers.get("origin") !== app.origin)
    return error("Request origin is not allowed.", 403);
  if (!["GET", "POST", "HEAD", "OPTIONS"].includes(request.method))
    return error("Method not allowed.", 405);
  if (Number(request.headers.get("content-length")) > MAX_BODY)
    return error("Maximum request size is 6 MB.", 413);
  let body;
  if (unsafe && request.body) {
    const reader = request.body.getReader();
    const chunks = [];
    let size = 0;
    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        size += value.length;
        if (size > MAX_BODY) {
          await reader.cancel();
          return error("Maximum request size is 6 MB.", 413);
        }
        chunks.push(value);
      }
      body = Buffer.concat(chunks);
    } catch {
      return error("Could not read the request.", 400);
    }
  }
  const target = new URL(
    "/" + path.map(encodeURIComponent).join("/") + (path.length ? "/" : ""),
    backend,
  );
  target.search = new URL(request.url).search;
  const headers = new Headers();
  for (const key of [
    "cookie",
    "content-type",
    "x-csrftoken",
    "origin",
    "referer",
    "x-hub-signature-256",
  ]) {
    const value = request.headers.get(key);
    if (value) headers.set(key, value);
  }
  headers.set("accept", "application/vnd.vital.page+json");
  headers.set("host", app.host);
  headers.set("x-forwarded-proto", app.protocol.slice(0, -1));
  // Never forward arbitrary client IP headers unless the deployment explicitly
  // trusts an ingress which overwrites them and blocks direct access to Next.
  headers.set(
    "x-real-ip",
    process.env.TRUST_PROXY === "true"
      ? request.headers.get("x-real-ip") || "127.0.0.1"
      : "127.0.0.1",
  );
  try {
    const upstream = await fetch(target, {
      method: request.method,
      headers,
      body,
      cache: "no-store",
      redirect: "manual",
      signal: AbortSignal.timeout(30000),
    });
    const outgoing = new Headers({
      "Cache-Control": "no-store, private, max-age=0",
      "X-Content-Type-Options": "nosniff",
      "X-Frame-Options": "DENY",
      "Referrer-Policy": "no-referrer",
      "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    });
    for (const key of [
      "content-type",
      "content-disposition",
      "retry-after",
      "x-request-id",
      "allow",
    ]) {
      if (upstream.headers.has(key))
        outgoing.set(key, upstream.headers.get(key));
    }
    for (const cookie of upstream.headers.getSetCookie())
      outgoing.append("set-cookie", cookie);
    if (upstream.status >= 300 && upstream.status < 400) {
      const location = upstream.headers.get("location") || "/";
      if (
        !location.startsWith("/") ||
        location.startsWith("//") ||
        location.includes("\\")
      )
        return error("Invalid server redirect.", 502);
      return NextResponse.json({ redirect: location }, { headers: outgoing });
    }
    return new Response(upstream.body, {
      status: upstream.status,
      headers: outgoing,
    });
  } catch {
    return error(
      "The clinic server is unavailable. Please retry shortly.",
      502,
    );
  }
}
export {
  proxyRequest as GET,
  proxyRequest as POST,
  proxyRequest as HEAD,
  proxyRequest as OPTIONS,
};
