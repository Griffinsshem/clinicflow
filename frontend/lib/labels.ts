/**
 * The words the UI uses for appointment types and statuses, in one place.
 *
 * Before this, labels were generated from the API values ("check_up" ->
 * "Check up") in some places and hand-written ("Check-up") in others, so
 * the same thing read differently on different screens. Status buttons
 * also showed the status name ("Confirmed") rather than the action
 * ("Confirm"), so a button read like a badge.
 */

import type { AppointmentStatus, AppointmentType } from "@/types/api";

export const APPOINTMENT_TYPE_LABELS: Record<AppointmentType, string> = {
  consultation: "Consultation",
  check_up: "Check-up",
  follow_up: "Follow-up",
  other: "Other",
};

export const APPOINTMENT_TYPES = Object.keys(
  APPOINTMENT_TYPE_LABELS,
) as AppointmentType[];

/** What an appointment *is*: used on badges and in filters. */
export const STATUS_LABELS: Record<AppointmentStatus, string> = {
  scheduled: "Scheduled",
  confirmed: "Confirmed",
  completed: "Completed",
  cancelled: "Cancelled",
  no_show: "No-show",
};

/** What a button *does* when it moves an appointment to that status. */
export const STATUS_ACTIONS: Record<AppointmentStatus, string> = {
  scheduled: "Mark scheduled",
  confirmed: "Confirm",
  completed: "Mark completed",
  cancelled: "Cancel appointment",
  no_show: "Mark no-show",
};

/** Toast shown after the change. */
export const STATUS_DONE: Record<AppointmentStatus, string> = {
  scheduled: "Marked scheduled.",
  confirmed: "Appointment confirmed.",
  completed: "Marked completed.",
  cancelled: "Appointment cancelled.",
  no_show: "Marked as a no-show.",
};

export function typeLabel(type: string): string {
  return APPOINTMENT_TYPE_LABELS[type as AppointmentType] ?? type;
}
