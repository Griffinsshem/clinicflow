"use client";

import { useState } from "react";

import { AppointmentForm } from "@/components/appointments/AppointmentForm";
import { FollowUpForm } from "@/components/follow-ups/FollowUpForm";
import { ActionMenu, type ActionMenuItem } from "@/components/ui/ActionMenu";
import { Button } from "@/components/ui/Button";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { Modal } from "@/components/ui/Modal";
import { ApiError, api } from "@/lib/client";
import { formatDate, formatTime } from "@/lib/format";
import { STATUS_ACTIONS, STATUS_DONE } from "@/lib/labels";
import { statusAllowedNow } from "@/lib/scheduling";
import { useToast } from "@/providers/ToastProvider";
import type { Appointment, AppointmentStatus } from "@/types/api";

/**
 * Where each status can go next. "primary" is the one-click button for
 * the expected next step; everything else lives in the "..." menu.
 *
 * A no-show has no status primary: it stays on record, and its row
 * offers Rebook (a new appointment) and a call-back follow-up instead.
 * "Mark completed" remains for a no-show recorded by mistake.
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
  no_show: { primary: null, others: ["completed"] },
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
  const [rebooking, setRebooking] = useState(false);
  const [callingBack, setCallingBack] = useState(false);
  const isNoShow = appointment.status === "no_show";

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
    ...(isNoShow
      ? [{ label: "Add call-back follow-up", onSelect: () => setCallingBack(true) }]
      : []),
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

  if (!primary && !isNoShow && items.length === 0) return null;

  const patientName = appointment.patient?.full_name ?? "this patient";
  const patient = {
    id: appointment.patient_id,
    full_name: appointment.patient?.full_name ?? "Patient",
  };
  const when = `${formatDate(appointment.scheduled_at)} at ${formatTime(appointment.scheduled_at)}`;

  return (
    <div className="flex items-center gap-1">
      {isNoShow && (
        <Button size="sm" disabled={working !== null} onClick={() => setRebooking(true)}>
          Rebook
        </Button>
      )}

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

      {isNoShow && (
        <>
          {/* A new appointment: the missed one stays on the record. */}
          <Modal
            open={rebooking}
            onClose={() => setRebooking(false)}
            title={`Rebook ${patientName}`}
          >
            {rebooking && (
              <AppointmentForm
                patient={patient}
                defaultType={appointment.appointment_type}
                onSaved={() => {
                  setRebooking(false);
                  toast("New appointment booked.");
                  onChanged();
                }}
                onCancel={() => setRebooking(false)}
              />
            )}
          </Modal>

          <Modal
            open={callingBack}
            onClose={() => setCallingBack(false)}
            title="Add call-back follow-up"
          >
            {callingBack && (
              <FollowUpForm
                patient={patient}
                missedVisit={appointment}
                onSaved={() => {
                  setCallingBack(false);
                  toast("Follow-up added.");
                  onChanged();
                }}
                onCancel={() => setCallingBack(false)}
              />
            )}
          </Modal>
        </>
      )}
    </div>
  );
}
