import { cookies } from "next/headers";
import "server-only";


export const SESSION_COOKIE = "clinicflow_session";

/**
 * A one-off note for the sign-in page: "your session has ended". Set when
 * a dead session cookie is removed, sent only to /login, gone after five
 * minutes or a successful sign-in. A cookie rather than a URL parameter
 * because the removal can happen in a prefetch the visitor never sees,
 * and the note must still reach the page they do see.
 */
export const SESSION_ENDED_NOTICE = {
  name: "clinicflow_notice",
  value: "session-ended",
  path: "/login",
  maxAge: 5 * 60,
} as const;

/**
 * The API stopped accepting this session: remove the cookie and leave
 * the sign-in page its note. Used by every route that finds out (the data
 * proxy and /api/auth/session-ended), so the note appears however the
 * visitor arrives at sign-in.
 */
export async function endDeadSession() {
  const cookieStore = await cookies();
  cookieStore.delete(SESSION_COOKIE);
  cookieStore.set(SESSION_ENDED_NOTICE.name, SESSION_ENDED_NOTICE.value, {
    path: SESSION_ENDED_NOTICE.path,
    maxAge: SESSION_ENDED_NOTICE.maxAge,
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
  });
}

export async function hasSessionEndedNotice(): Promise<boolean> {
  const cookieStore = await cookies();
  return cookieStore.get(SESSION_ENDED_NOTICE.name)?.value === SESSION_ENDED_NOTICE.value;
}

export async function setSessionCookie(token: string, expiresIn: number) {
  const cookieStore = await cookies();

  cookieStore.set(SESSION_COOKIE, token, {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/",
    maxAge: expiresIn,
  });
}

export async function clearSessionCookie() {
  const cookieStore = await cookies();
  cookieStore.delete(SESSION_COOKIE);
}

export async function getSessionToken(): Promise<string | null> {
  const cookieStore = await cookies();
  return cookieStore.get(SESSION_COOKIE)?.value ?? null;
}
