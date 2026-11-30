"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { Phone, Plus } from "lucide-react";

import { FollowUpActions } from "@/components/follow-ups/FollowUpActions";
import { FollowUpForm } from "@/components/follow-ups/FollowUpForm";
import { Avatar } from "@/components/ui/Avatar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { Panel, PanelHeader } from "@/components/ui/Panel";
import { EmptyState, ErrorState, SkeletonRows } from "@/components/ui/States";
import { useApi } from "@/hooks/useApi";
import { timezoneOffsetMinutes } from "@/lib/client";
import { bookedLabel, dueLabel, formatDate } from "@/lib/format";
import { useToast } from "@/providers/ToastProvider";
import type { FollowUp, GroupedFollowUps, Patient } from "@/types/api";

function plural(count: number, one: string, many: string): string {
  return `${count} ${count === 1 ? one : many}`;
}

export default function FollowUpsPage() {
  const toast = useToast();
  const [adding, setAdding] = useState(false);

  const path = useMemo(
    () => `/follow-ups?grouped=true&tz_offset=${timezoneOffsetMinutes()}`,
    [],
  );

  const { data, loading, error, refetch } = useApi<GroupedFollowUps>(path);
  // Only needed for the patient picker, so only fetched once it's opened.
  const patientsState = useApi<Patient[]>(adding ? "/patients?limit=100" : null);

  const needingAttention = [...(data?.overdue ?? []), ...(data?.due_today ?? [])];
  const patientCount = new Set(needingAttention.map((f) => f.patient_id)).size;

  // Count follow-ups and patients separately: one patient can have
  // several follow-ups due, and "5 patients" for 5 follow-ups across 3
  // people overstates the day's calls.
  const summary =
    needingAttention.length === 0
      ? "Nothing needs attention today."
      : `${plural(needingAttention.length, "follow-up needs", "follow-ups need")} attention` +
        (patientCount === needingAttention.length
          ? "."
          : `, for ${plural(patientCount, "patient", "patients")}.`);

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink">
            Follow-ups
          </h1>
          <p className="mt-0.5 text-ink-muted">{loading ? " " : summary}</p>
        </div>
        <Button variant="primary" onClick={() => setAdding(true)}>
          <Plus className="h-4 w-4" aria-hidden="true" />
          Add follow-up
        </Button>
      </header>

      {error ? (
        <Panel>
          <ErrorState message={error} onRetry={refetch} />
        </Panel>
      ) : loading || !data ? (
        <>
          <Panel>
            <SkeletonRows rows={3} />
          </Panel>
          <Panel>
            <SkeletonRows rows={2} />
          </Panel>
        </>
      ) : (
        <>
          <Section
            title="Overdue"
            tone="brick"
            followUps={data.overdue}
            emptyTitle="Nothing overdue"
            emptyDescription="Follow-ups past their date will appear here."
            onChanged={refetch}
          />

          <Section
            title="Due today"
            tone="ochre"
            followUps={data.due_today}
            emptyTitle="Nothing due today"
            emptyDescription="Follow-ups dated today will appear here."
            onChanged={refetch}
          />

          <Section
            title="Upcoming"
            tone="neutral"
            followUps={data.upcoming}
            emptyTitle="Nothing scheduled ahead"
            emptyDescription="Use Add follow-up, or add one from a patient's page."
            onChanged={refetch}
          />

          {/* Patients who already have a visit booked: nobody needs to
              call them. Hidden when empty, as there's nothing to do. */}
          {data.booked.length > 0 && (
            <Section
              title="Booked"
              description="These patients already have a visit booked. Complete the follow-up once they've been seen."
              tone="accent"
              followUps={data.booked}
              emptyTitle=""
              emptyDescription=""
              onChanged={refetch}
            />
          )}

          {data.completed.length > 0 && (
            <Panel>
              <PanelHeader title="Recently completed" />
              <ul className="divide-y divide-hairline">
                {data.completed.map((followUp) => (
                  <li key={followUp.id} className="flex items-center gap-3 px-4 py-3">
                    <Avatar
                      name={followUp.patient?.full_name ?? "?"}
                      size="sm"
                      className="opacity-60"
                    />
                    <div className="min-w-0 flex-1">
                      <PatientLink followUp={followUp} muted />
                      <p className="truncate text-sm text-ink-subtle">{followUp.reason}</p>
                    </div>
                    <span
                      className="shrink-0 text-right text-sm text-ink-subtle tabular"
                      title={`Was due ${formatDate(followUp.follow_up_date)}`}
                    >
                      {followUp.completed_at
                        ? `Completed ${formatDate(followUp.completed_at)}`
                        : `Was due ${formatDate(followUp.follow_up_date)}`}
                      {followUp.completed_by && (
                        <span className="block text-xs">
                          by {followUp.completed_by.full_name}
                        </span>
                      )}
                    </span>
                  </li>
                ))}
              </ul>
            </Panel>
          )}
        </>
      )}

      <Modal open={adding} onClose={() => setAdding(false)} title="Add follow-up">
        {patientsState.loading ? (
          <SkeletonRows rows={3} />
        ) : (
          <FollowUpForm
            patients={patientsState.data ?? []}
            onSaved={() => {
              setAdding(false);
              toast("Follow-up added.");
              void refetch();
            }}
            onCancel={() => setAdding(false)}
          />
        )}
      </Modal>
    </div>
  );
}

function Section({
  title,
  description,
  tone,
  followUps,
  emptyTitle,
  emptyDescription,
  onChanged,
}: {
  title: string;
  description?: string;
  tone: "brick" | "ochre" | "neutral" | "accent";
  followUps: FollowUp[];
  emptyTitle: string;
  emptyDescription: string;
  onChanged: () => void;
}) {
  return (
    <Panel>
      <PanelHeader
        title={title}
        action={
          followUps.length > 0 ? (
            <span className="text-sm text-ink-muted tabular">{followUps.length}</span>
          ) : undefined
        }
      />
      {description && (
        <p className="border-b border-hairline px-4 py-2 text-sm text-ink-muted">
          {description}
        </p>
      )}

      {followUps.length === 0 ? (
        <EmptyState title={emptyTitle} description={emptyDescription} />
      ) : (
        <ul className="divide-y divide-hairline">
          {followUps.map((followUp) => (
            <li key={followUp.id} className="px-4 py-3 sm:flex sm:items-center sm:gap-4">
              <div className="flex min-w-0 flex-1 items-center gap-3">
                <Avatar name={followUp.patient?.full_name ?? "?"} size="sm" />

                <div className="min-w-0 flex-1">
                  <PatientLink followUp={followUp} />
                  <p className="truncate text-sm text-ink-muted">{followUp.reason}</p>
                  <CallLink phone={followUp.patient?.phone} />
                </div>
              </div>

              <div className="mt-2.5 flex items-center gap-2 pl-11 sm:mt-0 sm:pl-0">
                <Badge tone={tone}>
                  {followUp.booked_for ? (
                    <span title={`Was due ${formatDate(followUp.follow_up_date)}`}>
                      {bookedLabel(followUp.booked_for)}
                    </span>
                  ) : (
                    <span title={formatDate(followUp.follow_up_date)}>
                      {dueLabel(followUp.follow_up_date)}
                    </span>
                  )}
                </Badge>
                <FollowUpActions followUp={followUp} onChanged={onChanged} />
              </div>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

/**
 * This list is who to call today, so the number is right there, and on a
 * phone it dials with one tap.
 */
function CallLink({ phone }: { phone?: string | null }) {
  if (!phone) {
    return <p className="text-sm text-ink-subtle">No phone recorded</p>;
  }
  return (
    <a
      href={`tel:${phone.replace(/\s+/g, "")}`}
      className="mt-0.5 inline-flex items-center gap-1 text-sm text-accent tabular hover:underline"
    >
      <Phone className="h-3.5 w-3.5" aria-hidden="true" />
      {phone}
    </a>
  );
}

function PatientLink({
  followUp,
  muted = false,
}: {
  followUp: FollowUp;
  muted?: boolean;
}) {
  return (
    <Link
      href={`/patients/${followUp.patient_id}`}
      className={`block truncate font-medium hover:underline ${
        muted ? "text-ink-muted" : "text-ink"
      }`}
    >
      {followUp.patient?.full_name ?? "Unknown patient"}
    </Link>
  );
}
