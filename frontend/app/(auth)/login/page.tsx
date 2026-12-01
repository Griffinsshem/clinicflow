import { Suspense } from "react";

import { LoginForm } from "@/components/auth/LoginForm";
import { hasSessionEndedNotice } from "@/lib/session";

export const metadata = { title: "Sign in · ClinicFlow" };

export default async function LoginPage() {
  const sessionEnded = await hasSessionEndedNotice();

  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight text-ink">
        Sign in
      </h1>
      <p className="mt-1 mb-6 text-ink-muted">
        Continue to your clinic dashboard.
      </p>
      <Suspense>
        <LoginForm sessionEnded={sessionEnded} />
      </Suspense>
    </>
  );
}
