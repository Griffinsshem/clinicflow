"use client";

import { useSyncExternalStore } from "react";


function greetingFor(hour: number): string {
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}

const DATE_FORMAT = new Intl.DateTimeFormat(undefined, {
  weekday: "long",
  day: "numeric",
  month: "long",
});

// The greeting depends on the visitor's clock and time zone, so it is
// read in the browser only. The server snapshot is null, which keeps the
// server HTML and the first client render identical (no hydration
// mismatch); the time is taken once per page load.
let clientNow: Date | null = null;
const noSubscription = () => () => {};
const readClientNow = () => (clientNow ??= new Date());
const readServerNow = () => null;

export function Greeting({ name }: { name: string }) {
  const now = useSyncExternalStore(noSubscription, readClientNow, readServerNow);

  const firstName = name.trim().split(/\s+/)[0];

  return (
    <div>
      <h1 className="text-2xl font-semibold tracking-tight text-ink">
        {now ? `${greetingFor(now.getHours())}, ${firstName}` : "\u00A0"}
      </h1>
      <p className="mt-0.5 text-ink-muted">
        {now ? DATE_FORMAT.format(now) : "\u00A0"}
      </p>
    </div>
  );
}
