import { NextResponse } from "next/server";

import { callBackend } from "@/lib/backend";
import { clientIp } from "@/lib/client-ip";
import { SESSION_ENDED_NOTICE, setSessionCookie } from "@/lib/session";
import type { AuthPayload } from "@/types/api";

export async function POST(request: Request) {
  const payload = await request.json().catch(() => null);

  const { status, body } = await callBackend<AuthPayload>(
    "/auth/login",
    { method: "POST", body: JSON.stringify(payload) },
    null,
    clientIp(request),
  );

  if (!body.success) {
    return NextResponse.json(body, { status });
  }

  await setSessionCookie(body.data.access_token, body.data.expires_in);

  const response = NextResponse.json({
    success: true,
    data: { user: body.data.user },
  });
  response.cookies.delete({ name: SESSION_ENDED_NOTICE.name, path: SESSION_ENDED_NOTICE.path });
  return response;
}
