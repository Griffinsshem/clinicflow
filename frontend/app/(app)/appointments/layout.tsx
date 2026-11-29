import type { Metadata } from "next";

// The page itself is a client component, which can't export metadata,
// so the tab title is set here.
export const metadata: Metadata = { title: "Appointments · ClinicFlow" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
