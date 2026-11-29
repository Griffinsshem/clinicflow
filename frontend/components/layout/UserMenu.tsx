"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import type { Session } from "@/types/api";

export function UserMenu({ session }: { session: Session }) {
  const router = useRouter();
  const [signingOut, setSigningOut] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const isDemo = session.user.is_demo;

  async function signOut() {
    setSigningOut(true);
    await fetch("/api/auth/logout", { method: "POST" });
    router.refresh();
    router.push("/");
  }

  return (
    <div className="flex items-center gap-3">
      <div className="hidden sm:block text-right leading-tight">
        <p className="text-sm font-medium text-ink">{session.user.full_name}</p>
        <p className="text-xs text-ink-muted">{session.clinic.name}</p>
      </div>
      <Button
        size="sm"
        // A demo clinic can't be reopened, so leaving it is confirmed.
        onClick={isDemo ? () => setConfirming(true) : signOut}
        loading={signingOut}
      >
        {isDemo ? "Leave demo" : "Sign out"}
      </Button>

      {isDemo && (
        <ConfirmDialog
          open={confirming}
          title="Leave the demo?"
          description="This demo clinic can't be reopened after you leave. You can start a fresh one from the home page at any time."
          confirmLabel="Leave demo"
          cancelLabel="Stay"
          onConfirm={signOut}
          onCancel={() => setConfirming(false)}
        />
      )}
    </div>
  );
}
