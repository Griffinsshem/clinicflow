/**
 * Where to send someone after signing in, from a `?next=` value.
 *
 * `next` arrives in a URL anyone can craft, so it is only followed if it
 * stays on this site. Checking the first characters isn't enough:
 * browsers read "/\evil.com" and "/\t/evil.com" as "//evil.com", another
 * host. So the value is parsed the way a browser would parse it, against
 * a placeholder origin, and accepted only if the result is still on that
 * origin. Only the path, query and fragment are kept.
 *
 * Shared by the sign-in form (browser) and proxy.ts / route handlers
 * (server); both use the same WHATWG URL parser.
 */

export const DEFAULT_AFTER_SIGN_IN = "/dashboard";

/** Set by proxy.ts on every page request: the path being rendered. */
export const CURRENT_PATH_HEADER = "x-current-path";

const PLACEHOLDER_ORIGIN = "https://clinicflow.invalid";

// Never a destination: the sign-in pages themselves (a loop) and API
// routes (not pages).
const NOT_DESTINATIONS = ["/login", "/register", "/api"];

export function safeNextPath(
  raw: string | null | undefined,
  fallback: string = DEFAULT_AFTER_SIGN_IN,
): string {
  if (!raw || !raw.startsWith("/")) return fallback;

  let url: URL;
  try {
    url = new URL(raw, PLACEHOLDER_ORIGIN);
  } catch {
    return fallback;
  }
  if (url.origin !== PLACEHOLDER_ORIGIN) return fallback;

  const isExcluded = NOT_DESTINATIONS.some(
    (prefix) => url.pathname === prefix || url.pathname.startsWith(`${prefix}/`),
  );
  if (isExcluded) return fallback;

  return `${url.pathname}${url.search}${url.hash}`;
}

/** The sign-in URL that returns to `path` afterwards. */
export function loginUrlFor(path: string, extra: Record<string, string> = {}): string {
  const params = new URLSearchParams(extra);
  const next = safeNextPath(path, "");
  if (next && next !== DEFAULT_AFTER_SIGN_IN) params.set("next", next);
  const query = params.toString();
  return query ? `/login?${query}` : "/login";
}
