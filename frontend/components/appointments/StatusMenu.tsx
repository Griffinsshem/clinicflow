"use client";

import { useState } from "react";

import { ActionMenu, type ActionMenuItem } from "@/components/ui/ActionMenu";
import { Button } from "@/components/ui/Button";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { ApiError, api } from "@/lib/client";
import { formatDate, formatTime } from "@/lib/format";
import { STATUS_ACTIONS, STATUS_DONE } from "@/lib/labels";
import { statusAllowedNow } from "@/lib/scheduling";
import { useToast } from "@/providers/ToastProvider";
import type { Appointment, AppointmentStatus } from "@/types/api";

/**
 * Where each status can go next. "primary" is the one-click button for
 * the expected next step; everything else lives in the "..." menu.
 */
const TRANSITIONS: Record<
  AppointmentStatus,
  { primary: AppointmentStatus | null; others: AppointmentStatus[] }
> = {
  scheduled: {
    primary: "confirmed",
    others: ["completed", "no_show", "cancelled"],
  },
  confirmed: {
    primary: "completed",
    others: ["no_show", "cancelled"],
  },
  completed: { primary: null, others: [] },
  cancelled: { primary: null, others: [] },
  no_show: { primary: "scheduled", others: [] },
};

/** Asks first: a stray click shouldn't cancel someone's visit. */
const NEEDS_CONFIRMATION: ReadonlySet<AppointmentStatus> = new Set(["cancelled"]);

export function StatusMenu({
  appointment,
  onChanged,
  onEdit,
}: {
  appointment: Appointment;
  onChanged: () => void;
  /** Adds an "Edit details" item to the menu. */
  onEdit?: () => void;
}) {
  const toast = useToast();
  const [working, setWorking] = useState<AppointmentStatus | null>(null);
  const [confirming, setConfirming] = useState(false);

  // Completed and no-show mean the visit has happened, so they are not
  // offered for a future visit; the API would refuse them anyway.
  const transitions = TRANSITIONS[appointment.status];
  const available = [transitions.primary, ...transitions.others].filter(
    (status): status is AppointmentStatus =>
      status !== null && statusAllowedNow(appointment, status),
  );

  // The expected next step, if it's allowed now. When it isn't (a
  // confirmed visit that hasn't happened yet can't be completed), there
  // is no one-click button: Cancel is never promoted into its place.
  const primary =
    transitions.primary && available.includes(transitions.primary)
      ? transitions.primary
      : null;

  async function setStatus(status: AppointmentStatus) {
    setWorking(status);
    try {
      await api.patch(`/appointments/${appointment.id}`, { status });
      toast(STATUS_DONE[status]);
      onChanged();
    } catch (error) {
      toast(
        error instanceof ApiError
          ? error.message
          : "Couldn't update the appointment.",
        "error",
      );
    } finally {
      setWorking(null);
    }
  }

  function choose(status: AppointmentStatus) {
    if (NEEDS_CONFIRMATION.has(status)) setConfirming(true);
    else void setStatus(status);
  }

  const items: ActionMenuItem[] = [
    ...(onEdit ? [{ label: "Edit details", onSelect: onEdit }] : []),
    ...available
      .filter((status) => status !== primary)
      .map((status) => ({
        label: NEEDS_CONFIRMATION.has(status)
          ? `${STATUS_ACTIONS[status]}…`
          : STATUS_ACTIONS[status],
        onSelect: () => choose(status),
        destructive: status === "cancelled",
      })),
  ];

  if (!primary && items.length === 0) return null;

  const patientName = appointment.patient?.full_name ?? "this patient";
  const when = `${formatDate(appointment.scheduled_at)} at ${formatTime(appointment.scheduled_at)}`;

  return (
    <div className="flex items-center gap-1">
      {primary && (
        <Button
          size="sm"
          loading={working === primary}
          disabled={working !== null}
          onClick={() => choose(primary)}
        >
          {STATUS_ACTIONS[primary]}
        </Button>
      )}

      <ActionMenu
        items={items}
        label={`More actions for ${patientName}'s appointment`}
        disabled={working !== null}
      />

      <ConfirmDialog
        open={confirming}
        title={`Cancel ${patientName}'s appointment?`}
        description={`The visit on ${when} will be marked cancelled. This can't be undone; to see them again, book a new appointment.`}
        confirmLabel="Cancel appointment"
        cancelLabel="Keep appointment"
        onConfirm={async () => {
          setConfirming(false);
          await setStatus("cancelled");
        }}
        onCancel={() => setConfirming(false)}
      />
    </div>
  );
}
