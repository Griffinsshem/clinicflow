import { NextResponse, type NextRequest } from "next/server";

import { callBackend } from "@/lib/backend";
import { loginUrlFor, safeNextPath } from "@/lib/safe-redirect";
import { endDeadSession, getSessionToken } from "@/lib/session";
import type { Session } from "@/types/api";

/**
 * Where the app sends someone whose session the API has stopped
 * accepting (expired, or its clinic or user is gone).
 *
 * The cookie has to go before the sign-in page: proxy.ts sends anyone
 * with a session cookie away from /login, so a dead cookie used to bounce
 * between /login and /dashboard until the browser gave up ("too many
 * redirects"). A Server Component can't delete cookies, so the app
 * layout redirects here and this route does it.
 *
 * It's a plain GET (a redirect target), so anyone can link to it. It only
 * clears the cookie after asking the API: a session that still works,
 * or one the API can't check right now, is left alone and the visitor
 * goes on to `next`. A link from another site can't sign anyone out.
 */
/**
 * A redirect with a relative Location. Built from request.url, the target
 * would carry the address the server listens on, which isn't always the
 * one the browser used (and the cookie belongs to the browser's).
 */
function redirectTo(path: string): NextResponse {
  return new NextResponse(null, { status: 307, headers: { Location: path } });
}

export async function GET(request: NextRequest) {
  const next = safeNextPath(request.nextUrl.searchParams.get("next"));
  const token = await getSessionToken();

  if (token) {
    const { status } = await callBackend<Session>("/auth/me", {}, token);
    if (status !== 401) {
      return redirectTo(next);
    }
  }

  // No cookie at all: it was already removed (by the data proxy, which
  // also leaves the note) or never existed. Just go to sign-in.
  if (token) await endDeadSession();
  return redirectTo(loginUrlFor(next));
}
