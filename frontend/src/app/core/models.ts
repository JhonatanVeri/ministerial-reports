export type Role = 'admin' | 'zonal' | 'pastor';
export type ReportStatus = 'draft' | 'submitted' | 'received' | 'returned';

export interface User {
  id: string;
  invitation_sent?: boolean;
  email: string;
  full_name: string;
  phone: string;
  role: Role;
  is_active: boolean;
  data_notice_accepted_at?: string | null;
  last_login_at?: string | null;
  last_login_device?: string | null;
}
export interface Account extends User {
  is_locked: boolean;
  pending_invitation: boolean;
}
export interface ZonePastor {
  user_id: string;
  full_name: string;
  email: string;
  phone: string;
  church_name: string; // empty: not serving any church now
  kind: 'titular' | 'caretaker' | null;
  pending_invitation: boolean;
  is_active: boolean;
}
export interface ActivityEntry {
  at: string;
  actor: string;
  action: string;
  label: string;
  target: string;
}
export interface SecurityPolicy {
  admin: boolean;
  zonal: boolean;
  pastor: boolean;
}
export interface SystemCheck {
  name: string;
  ok: boolean;
  detail: string;
}
export interface TokenOut {
  access_token: string;
  user: User;
}
export interface Church {
  id: string;
  name: string;
  place?: string;
  is_active?: boolean;
  zone_id: string;
}
export interface Zone {
  id: string;
  name: string;
  is_active?: boolean;
  zonal_id?: string | null;
  zonal_name?: string | null;
  zonal_until?: string | null;
}

export interface Service {
  id: string;
  date: string;
  kind: 'sunday' | 'weekday';
  adults: number;
  children: number;
  tithes: number;
  offerings: number;
}
export interface Donor {
  id: string;
  directory_id?: string | null;
  full_name: string;
  document_id: string;
  amount: number;
}
export interface Expense {
  id: string;
  rubro_id?: string | null;
  name: string;
  amount: number;
  is_sent: boolean;
}

export interface ReportDocument {
  place: string;
  pastor_name: string;
  converts: number;
  reinstated: number;
  integrated: number;
  transferred: number;
  retired: number;
  baptized_water: number;
  baptized_spirit: number;
  divine_healing: number;
  lay_members: number;
  deaths: number;
  active_members: number;
  inactive_members: number;
  adherents: number;
  averages: Record<string, number>;
  previous_balance: number;
  special_sunday_offering: number;
  various_offerings: number;
  services: Service[];
  donors: Donor[];
  expenses: Expense[];
}
export interface Summary {
  tithes: number;
  offerings: number;
  total_entries: number;
  district: number;
  finca: number;
  total_expenses: number;
  cash_balance: number;
  total_to_send: number;
  donors_total: number;
  tithes_match: boolean;
  offerings_match: boolean;
  members_total: number;
  is_consistent: boolean;
  percent_lines: { name: string; amount: number }[];
  to_send: { name: string; amount: number }[];
}
export interface Report {
  id: string;
  church_id: string;
  church_name: string;
  period: string;
  status: ReportStatus;
  version: number;
  due_date: string | null;
  late_days: number;
  submitted_at: string | null;
  received_at: string | null;
  pending_update: boolean;
  editable: boolean;
  required_rubro_ids?: string[];
  carried_balance?: number | null;
  document: ReportDocument;
  summary: Summary;
}
export interface ReportListItem {
  id: string | null;
  church_id: string;
  church_name: string;
  pastor_name: string;
  period: string;
  status: ReportStatus | 'missing';
  due_date: string | null;
  late_days: number;
  submitted_at: string | null;
  pending_update: boolean;
}
export interface Observation {
  id: string;
  text: string;
  resolved: boolean;
  created_at: string;
  attachment_id: string | null;
}

export const STATUS_LABEL: Record<string, string> = {
  draft: 'Borrador',
  submitted: 'Enviado',
  received: 'Recibido',
  returned: 'Con observaciones',
  missing: 'Sin informe',
};
export const money = (v: number) => '$ ' + v.toLocaleString('es-CO');

export interface Attachment {
  id: string;
  line_type: 'service' | 'expense';
  line_id: string;
  original_name: string;
  content_type: string;
  size_bytes: number;
  retain: boolean;
}

export interface Consolidated {
  period: string;
  counts: Record<string, number>;
  totals: Record<string, number>;
  churches: ({ church_id: string; church_name: string } & Record<string, number | string>)[];
}
export interface Parameter {
  id: string;
  key: 'district_pct' | 'finca_pct' | 'deadline_day';
  value: number;
  round_to: number;
  church_id: string | null;
  valid_from: string;
  valid_to: string | null;
}
export interface Rubro {
  id: string;
  name: string;
  kind: 'percent' | 'free_amount';
  value_bp: number;
  round_to: number;
  is_sent: boolean;
  applies_to_all: boolean;
  first_period: string;
  last_period: string | null;
  church_ids: string[];
}
export interface DirectoryEntry {
  id: string;
  full_name: string;
  document_id: string;
  address: string | null;
  is_active: boolean;
}
export const PARAM_LABEL: Record<string, string> = {
  district_pct: 'Porcentaje Distrito',
  finca_pct: 'Fondo E. Finca',
  deadline_day: 'Día límite de entrega',
};

export interface ReportEvent {
  id: string;
  actor_id: string;
  event_type: string;
  payload: Record<string, unknown>;
  created_at: string;
}
export interface AccessRequest {
  id: string;
  requester_id: string;
  requester_name: string;
  church_id: string;
  period: string;
  status: 'pending' | 'approved' | 'denied';
  created_at: string;
}
export const EVENT_LABEL: Record<string, string> = {
  created: 'Informe creado',
  copy_from_previous: 'Copiado del mes anterior',
  updated: 'Cambios guardados',
  submitted: 'Enviado al pastor zonal',
  received: 'Marcado como recibido',
  returned: 'Devuelto con observaciones',
  observation_resolved: 'Observación atendida',
  attachment_added: 'Comprobante agregado',
  attachment_removed: 'Comprobante eliminado',
  attachment_deleted: 'Comprobante eliminado',
  update_sent: 'Actualización enviada',
  self_reviewed: 'Revisado por el mismo pastor zonal',
};
export const ACCESS_LABEL: Record<string, string> = { pending: 'Pendiente', approved: 'Aprobada', denied: 'Rechazada' };

export interface LoginImage {
  id: string;
  slot: 'background' | 'gallery';
  position: number;
  url: string;
}

export interface AnalyticsMonth {
  period: string;
  tithes: number;
  offerings: number;
  total_entries: number;
  total_expenses: number;
  counts: { expected: number; delivered: number; received: number; historical: number; late: number };
}
export interface AnalyticsChurch {
  church_id: string;
  church_name: string;
  reports_expected: number;
  reports_received: number;
  historical_months: number;
  late_reports: number;
  total_entries: number;
  total_expenses: number;
  avg_monthly_entries: number;
  active_members: number;
  tithe_per_member: number | null;
}
export interface Analytics {
  range: { start: string; end: string };
  kpis: {
    total_entries_total: number;
    total_expenses_total: number;
    total_to_send_total: number;
    reports_expected: number;
    reports_delivered: number;
    reports_received: number;
    late_reports: number;
    on_time_rate_bp: number | null;
    last_month?: { period: string; total_entries: number; entries_change_bp: number | null };
  };
  series: AnalyticsMonth[];
  churches: AnalyticsChurch[];
  expenses_by_rubro: { name: string; amount: number; share_bp: number }[];
}
export interface HistoricalMonth {
  period: string;
  tithes: number;
  offerings: number;
  total_entries: number;
  total_expenses: number;
}
