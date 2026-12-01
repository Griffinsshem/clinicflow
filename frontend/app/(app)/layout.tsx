import { headers } from "next/headers";
import { redirect } from "next/navigation";

import { DemoBanner } from "@/components/layout/DemoBanner";
import { Nav } from "@/components/layout/Nav";
import { SessionProvider } from "@/providers/SessionProvider";
import { ToastProvider } from "@/providers/ToastProvider";
import { UserMenu } from "@/components/layout/UserMenu";
import { ButtonLink, StatusScreen } from "@/components/ui/StatusScreen";
import { callBackend } from "@/lib/backend";
import { CURRENT_PATH_HEADER, loginUrlFor, safeNextPath } from "@/lib/safe-redirect";
import { getSessionToken } from "@/lib/session";
import type { Session } from "@/types/api";

export default async function AppLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const here = safeNextPath((await headers()).get(CURRENT_PATH_HEADER));

  const token = await getSessionToken();
  if (!token) redirect(loginUrlFor(here));

  const { status, body } = await callBackend<Session>("/auth/me", {}, token);

  // The API no longer accepts this session. The cookie has to be removed
  // before showing sign-in, or proxy.ts would send the visitor straight
  // back here, round and round; a layout can't remove cookies, so a route
  // does it. See app/api/auth/session-ended/route.ts.
  if (status === 401) {
    redirect(`/api/auth/session-ended?next=${encodeURIComponent(here)}`);
  }

  // Anything else (server asleep, down or erroring) is not the visitor's
  // fault, so they stay signed in and can try again.
  if (!body.success) {
    return (
      <StatusScreen
        eyebrow="Can't reach the server"
        title="ClinicFlow is taking a moment"
        description={
          <p>
            The server didn&rsquo;t answer just now. You&rsquo;re still signed
            in and nothing has been lost. If it has been idle, it can take up
            to a minute to wake up.
          </p>
        }
      >
        <ButtonLink href={here} variant="primary" reload>
          Try again
        </ButtonLink>
      </StatusScreen>
    );
  }

  const session = body.data;

  return (
    <SessionProvider session={session}>
    <ToastProvider>
    <div className="flex min-h-dvh">
      <Nav />

      <div className="flex flex-1 flex-col min-w-0">
        <header className="h-14 shrink-0 flex items-center justify-between gap-4 border-b border-hairline bg-surface px-4 md:px-6">
          <span className="font-semibold tracking-tight text-ink md:hidden">
            ClinicFlow
          </span>
          <div className="ml-auto">
            <UserMenu session={session} />
          </div>
        </header>

        {session.user.is_demo && <DemoBanner />}

        <main className="flex-1 px-4 py-6 pb-20 md:px-6 md:pb-8">
          <div className="mx-auto w-full max-w-5xl">{children}</div>
        </main>
      </div>
    </div>
    </ToastProvider>
    </SessionProvider>
  );
}
