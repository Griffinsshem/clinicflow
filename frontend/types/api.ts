export type UserRole = "admin" | "staff";

export type Gender = "male" | "female" | "other" | "undisclosed";

export type AppointmentStatus =
  | "scheduled"
  | "confirmed"
  | "completed"
  | "cancelled"
  | "no_show";

export type AppointmentType =
  | "consultation"
  | "check_up"
  | "follow_up"
  | "other";

export type FollowUpStatus = "upcoming" | "completed";

export interface Clinic {
  id: number;
  name: string;
}

export interface User {
  id: number;
  clinic_id: number;
  full_name: string;
  email: string;
  role: UserRole;
  created_at: string;
  /** True for the throwaway accounts behind "Explore the demo". */
  is_demo: boolean;
}

export interface Patient {
  id: number;
  clinic_id: number;
  full_name: string;
  date_of_birth: string | null;
  gender: Gender | null;
  phone: string | null;
  email: string | null;
  created_at: string;
  /** Present on the patient list only: latest completed visit. */
  last_visit_at?: string | null;
  /** Present on the patient list only: next scheduled or confirmed visit. */
  next_visit_at?: string | null;
}

export interface PatientSummary {
  id: number;
  full_name: string;
  phone: string | null;
}

export interface Appointment {
  id: number;
  clinic_id: number;
  patient_id: number;
  scheduled_at: string;
  appointment_type: AppointmentType;
  status: AppointmentStatus;
  notes: string | null;
  created_at: string;
  patient?: PatientSummary;
}

export interface FollowUp {
  id: number;
  clinic_id: number;
  patient_id: number;
  appointment_id: number | null;
  follow_up_date: string;
  reason: string;
  status: FollowUpStatus;
  /** False when the patient already has a visit booked (see booked_for). */
  is_overdue: boolean;
  is_due_today: boolean;
  /** The patient's next booked visit, for an open follow-up; else null. */
  booked_for: string | null;
  completed_at: string | null;
  completed_by: { id: number; full_name: string } | null;
  created_at: string;
  patient?: PatientSummary;
}

export interface GroupedFollowUps {
  overdue: FollowUp[];
  due_today: FollowUp[];
  upcoming: FollowUp[];
  /** Open, but the patient already has a visit booked. */
  booked: FollowUp[];
  completed: FollowUp[];
}

export interface DashboardMetrics {
  total_patients: number;
  appointments_today: number;
  upcoming_appointments: number;
  follow_ups_overdue: number;
  follow_ups_due_today: number;
  follow_ups_needing_attention: number;
}

export interface DashboardData {
  metrics: DashboardMetrics;
  today_schedule: Appointment[];
  weekly_activity: { date: string; count: number }[];
  attention_follow_ups: FollowUp[];
}

export interface PaginationMeta {
  page: number;
  limit: number;
  total: number;
  pages: number;
}

export type ApiSuccess<T> = {
  success: true;
  data: T;
  message?: string;
  meta?: PaginationMeta;
};

export type ApiFailure = {
  success: false;
  message: string;
  errors?: Record<string, string>;
};

export type ApiResponse<T> = ApiSuccess<T> | ApiFailure;

export interface AuthPayload {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
  clinic?: Clinic;
}

export interface Session {
  user: User;
  clinic: Clinic;
}
