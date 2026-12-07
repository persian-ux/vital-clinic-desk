export function safePath(path) {
  if (
    typeof path !== "string" ||
    !path.startsWith("/") ||
    path.startsWith("//") ||
    /[\\\u0000-\u001f]/.test(path)
  )
    throw new Error("Invalid navigation target.");
  const parsed = new URL(path, "http://clinic.local");
  if (parsed.origin !== "http://clinic.local")
    throw new Error("Invalid navigation target.");
  return parsed.pathname + parsed.search;
}
export const apiPath = (path) => "/api/clinic" + safePath(path);
export async function api(path, options = {}) {
  const response = await fetch(apiPath(path), {
    credentials: "same-origin",
    cache: "no-store",
    ...options,
  });
  const data = await response
    .json()
    .catch(() => ({ error: "The server returned an unexpected response." }));
  if (!response.ok)
    throw new Error(data.error || "The request could not be completed.");
  return data;
}
