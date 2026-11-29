import Link from "next/link";
import { ChevronRight } from "lucide-react";

import { Avatar } from "@/components/ui/Avatar";

import { ageFrom, formatDate } from "@/lib/format";
import type { Patient } from "@/types/api";

// Shared by the header and every row so the columns line up.
const COLUMNS =
  "sm:grid sm:grid-cols-[2fr_1.4fr_1fr_1fr] sm:items-center sm:gap-x-4";

/**
 * The patient list as a receptionist scans it: who, how to reach them,
 * when they were last seen and when they are next due in. Last and next
 * visit come from the list endpoint (`last_visit_at` / `next_visit_at`).
 */
export function PatientList({ patients }: { patients: Patient[] }) {
  return (
    <div>
      <div
        className={`hidden border-b border-hairline px-4 py-2 text-xs font-medium uppercase tracking-wide text-ink-subtle ${COLUMNS} sm:pl-[3.75rem] sm:pr-11`}
        aria-hidden="true"
      >
        <span>Patient</span>
        <span>Phone</span>
        <span>Last visit</span>
        <span>Next visit</span>
      </div>

      <ul className="divide-y divide-hairline">
        {patients.map((patient) => {
          const age = patient.date_of_birth ? ageFrom(patient.date_of_birth) : null;
          return (
            <li key={patient.id}>
              <Link
                href={`/patients/${patient.id}`}
                className="flex items-center gap-3 px-4 py-3 transition-colors hover:bg-ground"
              >
                <Avatar name={patient.full_name} />

                <div className={`min-w-0 flex-1 ${COLUMNS}`}>
                  <p className="truncate">
                    <span className="font-medium text-ink">{patient.full_name}</span>
                    {age !== null && (
                      <span className="ml-1.5 text-sm text-ink-muted tabular">
                        {age}
                        <span className="sr-only"> years old</span>
                      </span>
                    )}
                  </p>

                  <p className="truncate text-sm text-ink-muted tabular">
                    {patient.phone ?? "No phone recorded"}
                  </p>

                  <p className="hidden text-sm text-ink-muted tabular sm:block">
                    <span className="sr-only">Last visit: </span>
                    {patient.last_visit_at ? formatDate(patient.last_visit_at) : "—"}
                  </p>

                  {/* On phones only the next visit is shown, labelled,
                      under the phone number: it's the one people act on. */}
                  <p
                    className={`text-sm tabular ${
                      patient.next_visit_at ? "text-ink" : "text-ink-muted"
                    } ${patient.next_visit_at ? "" : "hidden sm:block"}`}
                  >
                    <span className="sm:sr-only">Next visit: </span>
                    {patient.next_visit_at ? formatDate(patient.next_visit_at) : "—"}
                  </p>
                </div>

                <ChevronRight
                  className="h-4 w-4 shrink-0 text-ink-subtle"
                  aria-hidden="true"
                />
              </Link>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
