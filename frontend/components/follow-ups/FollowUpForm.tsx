"use client";

import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { ApiError, api } from "@/lib/client";
import { formatDate, formatTime } from "@/lib/format";
import { typeLabel } from "@/lib/labels";
import { todayValue } from "@/lib/scheduling";
import type { Appointment, FollowUp, Patient } from "@/types/api";

function defaultDate(): string {
  const date = new Date();
  date.setDate(date.getDate() + 14);
  // Local date: toISOString() is UTC and can be a day off late at night.
  return todayValue(date);
}

/**
 * Add or edit a follow-up.
 *
 * - From a patient's page: pass `patient`, and optionally `visits` (their
 *   past appointments) so the follow-up can be linked to the visit it
 *   came from.
 * - From the follow-ups page: pass `patients` instead, and a patient
 *   picker is shown.
 * - To edit: pass `followUp`. The patient and linked visit are fixed;
 *   the date and reason can change.
 * - After a no-show: pass `patient` and `missedVisit`. The follow-up is
 *   linked to the missed visit, due today, with a call-back reason.
 */
export function FollowUpForm({
  patient,
  patients,
  visits,
  followUp,
  missedVisit,
  onSaved,
  onCancel,
}: {
  patient?: Pick<Patient, "id" | "full_name">;
  patients?: Patient[];
  visits?: Appointment[];
  followUp?: FollowUp;
  missedVisit?: Appointment;
  onSaved: (followUp: FollowUp) => void;
  onCancel: () => void;
}) {
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [message, setMessage] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const isEdit = Boolean(followUp);
  const fixedPatientName = followUp?.patient?.full_name ?? patient?.full_name;
  // Visits a follow-up can come from: ones that happened.
  const linkableVisits = (visits ?? []).filter((visit) => visit.status === "completed");
  const missedReason = missedVisit
    ? `Missed the ${formatDate(missedVisit.scheduled_at)} ${formatTime(missedVisit.scheduled_at)} visit: call to rebook`
    : undefined;

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setErrors({});
    setMessage(null);

    const form = new FormData(event.currentTarget);
    const followUpDate = form.get("follow_up_date");
    const reason = String(form.get("reason") ?? "").trim();

    try {
      if (followUp) {
        const result = await api.patch<FollowUp>(`/follow-ups/${followUp.id}`, {
          follow_up_date: followUpDate,
          reason,
        });
        onSaved(result.data);
      } else {
        const patientId = patient?.id ?? Number(form.get("patient_id"));
        const visitId = missedVisit?.id ?? form.get("appointment_id");
        const result = await api.post<FollowUp>("/follow-ups", {
          patient_id: patientId,
          follow_up_date: followUpDate,
          reason,
          ...(visitId ? { appointment_id: Number(visitId) } : {}),
        });
        onSaved(result.data);
      }
    } catch (error) {
      if (error instanceof ApiError) {
        setErrors(error.fieldErrors);
        if (!Object.keys(error.fieldErrors).length) setMessage(error.message);
      } else {
        setMessage("Something went wrong. Please try again.");
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {message && (
        <div
          role="alert"
          className="rounded-md border border-brick/25 bg-brick-soft px-3 py-2 text-sm text-brick"
        >
          {message}
        </div>
      )}

      {fixedPatientName ? (
        <div>
          <p className="text-sm font-medium text-ink">Patient</p>
          <p className="mt-1 text-ink-muted">{fixedPatientName}</p>
        </div>
      ) : (
        <Field label="Patient" error={errors.patient_id} required>
          {(props) => (
            <select {...props} name="patient_id" required defaultValue="">
              <option value="" disabled>
                Choose a patient
              </option>
              {(patients ?? []).map((option) => (
                <option key={option.id} value={option.id}>
                  {option.full_name}
                  {option.phone ? ` · ${option.phone}` : ""}
                </option>
              ))}
            </select>
          )}
        </Field>
      )}

      {missedVisit && (
        <div>
          <p className="text-sm font-medium text-ink">Missed visit</p>
          <p className="mt-1 text-ink-muted">
            {formatDate(missedVisit.scheduled_at)}, {formatTime(missedVisit.scheduled_at)}{" "}
            {"·"} {typeLabel(missedVisit.appointment_type)}
          </p>
        </div>
      )}

      {!isEdit && !missedVisit && linkableVisits.length > 0 && (
        <Field
          label="From visit"
          error={errors.appointment_id}
          hint="Optional. Links this follow-up to the visit it came out of."
        >
          {(props) => (
            <select {...props} name="appointment_id" defaultValue="">
              <option value="">Not linked to a visit</option>
              {linkableVisits.map((visit) => (
                <option key={visit.id} value={visit.id}>
                  {formatDate(visit.scheduled_at)} {"·"}{" "}
                  {typeLabel(visit.appointment_type)}
                </option>
              ))}
            </select>
          )}
        </Field>
      )}

      <Field label="Follow up by" error={errors.follow_up_date} required>
        {(props) => (
          <input
            {...props}
            name="follow_up_date"
            type="date"
            required
            // Not when editing: an overdue follow-up's date is already in
            // the past, and a min would block saving just a new reason.
            min={isEdit ? undefined : todayValue()}
            defaultValue={
              followUp?.follow_up_date ?? (missedVisit ? todayValue() : defaultDate())
            }
          />
        )}
      </Field>

      <Field
        label="Reason"
        error={errors.reason}
        hint="What needs checking when they come back."
        required
      >
        {(props) => (
          <input
            {...props}
            name="reason"
            required
            minLength={3}
            maxLength={500}
            placeholder="Review blood pressure readings"
            defaultValue={followUp?.reason ?? missedReason}
          />
        )}
      </Field>

      <div className="flex justify-end gap-2 pt-1">
        <Button type="button" onClick={onCancel} disabled={saving}>
          Cancel
        </Button>
        <Button type="submit" variant="primary" loading={saving}>
          {isEdit ? "Save changes" : "Add follow-up"}
        </Button>
      </div>
    </form>
  );
}
