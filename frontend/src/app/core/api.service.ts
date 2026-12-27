import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { environment } from '../../environments/environment';
import {
  User,
  Zone,
  AccessRequest,
  Attachment,
  ReportEvent,
  Church,
  Consolidated,
  DirectoryEntry,
  Parameter,
  Rubro,
  Observation,
  Report,
  ReportDocument,
  ReportListItem,
  Account,
  ActivityEntry,
  SecurityPolicy,
  SystemCheck,
  ZonePastor,
  LoginImage,
  Analytics,
  HistoricalMonth,
} from './models';

@Injectable({ providedIn: 'root' })
export class ApiService {
  private http = inject(HttpClient);
  private url = (p: string) => `${environment.apiUrl}${p}`;

  churches(includeInactive = false) {
    return this.http.get<Church[]>(this.url('/churches'), {
      params: includeInactive ? { include_inactive: true } : {},
    });
  }
  /** Churches where the signed-in user is currently the assigned pastor. */
  myChurches() {
    return this.http.get<Church[]>(this.url('/churches'), { params: { mine: true } });
  }
  reports(params: Record<string, string> = {}) {
    return this.http.get<ReportListItem[]>(this.url('/reports'), { params });
  }
  report(id: string) {
    return this.http.get<Report>(this.url(`/reports/${id}`));
  }
  createReport(church_id: string, period: string, copy_from_previous: boolean) {
    return this.http.post<Report>(this.url('/reports'), { church_id, period, copy_from_previous });
  }
  saveReport(id: string, doc: ReportDocument, version: number) {
    return this.http.put<Report>(this.url(`/reports/${id}`), { ...doc, version });
  }
  submit(id: string) {
    return this.http.post<Report>(this.url(`/reports/${id}/submit`), {});
  }
  receive(id: string) {
    return this.http.post<Report>(this.url(`/reports/${id}/receive`), {});
  }
  returnReport(id: string, text: string, attachment_id: string | null = null) {
    return this.http.post<Observation>(this.url(`/reports/${id}/return`), { text, attachment_id });
  }
  observations(id: string) {
    return this.http.get<Observation[]>(this.url(`/reports/${id}/observations`));
  }
  overview(zoneId: string, period: string) {
    return this.http.get<ReportListItem[]>(this.url(`/zones/${zoneId}/overview`), { params: { period } });
  }
  exportFile(id: string, format: 'xlsx' | 'pdf') {
    return this.http.get(this.url(`/reports/${id}/export`), { params: { format }, responseType: 'blob' });
  }

  attachments(reportId: string) {
    return this.http.get<Attachment[]>(this.url(`/reports/${reportId}/attachments`));
  }
  upload(reportId: string, file: File, line_type: string, line_id: string) {
    const body = new FormData();
    body.append('file', file);
    body.append('line_type', line_type);
    body.append('line_id', line_id);
    return this.http.post<Attachment>(this.url(`/reports/${reportId}/attachments`), body);
  }
  downloadUrl(id: string) {
    return this.http.get<{ url: string; archived?: boolean }>(this.url(`/attachments/${id}/download`));
  }
  /** An archived receipt is served by this API, so it needs the session like any other call. */
  archivedFile(id: string) {
    return this.http.get(this.url(`/attachments/${id}/content`), { responseType: 'blob' });
  }
  retainAttachment(id: string, retain: boolean) {
    return this.http.post<Attachment>(this.url(`/attachments/${id}/retain`), { retain });
  }
  deleteAttachment(id: string) {
    return this.http.delete<void>(this.url(`/attachments/${id}`));
  }

  consolidated(zoneId: string, period: string) {
    return this.http.get<Consolidated>(this.url(`/zones/${zoneId}/consolidated`), { params: { period } });
  }
  parameters(zoneId: string) {
    return this.http.get<Parameter[]>(this.url(`/zones/${zoneId}/parameters`));
  }
  putParameter(
    zoneId: string,
    body: { key: string; value: number; round_to: number; valid_from: string; church_id?: string | null },
  ) {
    return this.http.put<Parameter>(this.url(`/zones/${zoneId}/parameters`), body);
  }
  rubros(zoneId: string) {
    return this.http.get<Rubro[]>(this.url(`/zones/${zoneId}/rubros`));
  }
  createRubro(zoneId: string, body: Record<string, unknown>) {
    return this.http.post<Rubro>(this.url(`/zones/${zoneId}/rubros`), body);
  }
  editRubro(id: string, body: Record<string, unknown>) {
    return this.http.patch<Rubro>(this.url(`/rubros/${id}`), body);
  }
  reopenRubro(id: string) {
    return this.http.post<Rubro>(this.url(`/rubros/${id}/reopen`), {});
  }
  deleteReport(id: string) {
    return this.http.delete<void>(this.url(`/reports/${id}`));
  }
  endRubro(id: string) {
    return this.http.post<Rubro>(this.url(`/rubros/${id}/end`), {});
  }
  directory(churchId: string) {
    return this.http.get<DirectoryEntry[]>(this.url(`/churches/${churchId}/directory`));
  }
  addPerson(churchId: string, body: { full_name: string; document_id: string; address?: string | null }) {
    return this.http.post<DirectoryEntry>(this.url(`/churches/${churchId}/directory`), body);
  }
  deletePerson(churchId: string, id: string) {
    return this.http.delete<void>(this.url(`/churches/${churchId}/directory/${id}`));
  }
  updatePerson(
    churchId: string,
    id: string,
    body: { full_name: string; document_id: string; address?: string | null; is_active: boolean },
  ) {
    return this.http.patch<DirectoryEntry>(this.url(`/churches/${churchId}/directory/${id}`), body);
  }

  history(id: string) {
    return this.http.get<ReportEvent[]>(this.url(`/reports/${id}/history`));
  }
  resolveObservation(reportId: string, id: string) {
    return this.http.post<Observation>(this.url(`/reports/${reportId}/observations/${id}/resolve`), {});
  }
  accessRequests() {
    return this.http.get<AccessRequest[]>(this.url('/access-requests'));
  }
  requestAccess(church_id: string, period: string) {
    return this.http.post<AccessRequest>(this.url('/access-requests'), { church_id, period });
  }
  decideAccess(id: string, approve: boolean) {
    return this.http.post<AccessRequest>(this.url(`/access-requests/${id}/decision`), { approve });
  }

  zones() {
    return this.http.get<Zone[]>(this.url('/zones'));
  }
  createZone(name: string) {
    return this.http.post<Zone>(this.url('/zones'), { name });
  }
  deactivateZone(id: string) {
    return this.http.post<Zone>(this.url(`/zones/${id}/deactivate`), {});
  }
  reactivateZone(id: string) {
    return this.http.post<Zone>(this.url(`/zones/${id}/reactivate`), {});
  }
  endZonal(id: string) {
    return this.http.post<Zone>(this.url(`/zones/${id}/zonal/end`), {});
  }
  assignZonal(zoneId: string, user_id: string) {
    return this.http.post(this.url(`/zones/${zoneId}/zonal`), { user_id });
  }
  reorderGallery(ids: string[]) {
    return this.http.put<LoginImage[]>(this.url('/login-images/order'), { ids });
  }
  replaceLoginImage(id: string, file: File) {
    const body = new FormData();
    body.append('file', file);
    return this.http.put<LoginImage>(this.url(`/login-images/${id}/file`), body);
  }
  exportDirectory(churchId: string) {
    return this.http.get(this.url(`/churches/${churchId}/directory/export`), { responseType: 'blob' });
  }
  renameZone(id: string, name: string) {
    return this.http.patch<Zone>(this.url(`/zones/${id}`), { name });
  }
  editChurch(id: string, name: string, place: string, is_active?: boolean) {
    return this.http.patch<Church>(this.url(`/churches/${id}`), { name, place, is_active });
  }
  assignPastor(churchId: string, body: { user_id: string; kind: string }) {
    return this.http.post(this.url(`/churches/${churchId}/assignments`), body);
  }
  editUser(id: string, body: { full_name: string; phone: string; email: string }) {
    return this.http.patch<User>(this.url(`/users/${id}`), body);
  }
  reactivateUser(id: string) {
    return this.http.post<User>(this.url(`/users/${id}/reactivate`), {});
  }
  createChurch(zone_id: string, name: string, place: string) {
    return this.http.post<Church>(this.url('/churches'), { zone_id, name, place });
  }
  inviteUser(body: Record<string, unknown>) {
    return this.http.post<User>(this.url('/users'), body);
  }
  securityPolicy() {
    return this.http.get<SecurityPolicy>(this.url('/system/security'));
  }
  setSecurityPolicy(policy: SecurityPolicy) {
    return this.http.put<SecurityPolicy>(this.url('/system/security'), policy);
  }
  loginImages() {
    return this.http.get<LoginImage[]>(this.url('/public/login-images'));
  }
  addLoginImage(slot: string, file: File) {
    const body = new FormData();
    body.append('slot', slot);
    body.append('file', file);
    return this.http.post<LoginImage>(this.url('/login-images'), body);
  }
  deleteLoginImage(id: string) {
    return this.http.delete<void>(this.url(`/login-images/${id}`));
  }
  accounts() {
    return this.http.get<Account[]>(this.url('/users'));
  }
  unlockUser(id: string) {
    return this.http.post<Account>(this.url(`/users/${id}/unlock`), {});
  }
  deactivateUser(id: string) {
    return this.http.post<User>(this.url(`/users/${id}/deactivate`), {});
  }
  zonePastors(zoneId: string, inactive = false) {
    return this.http.get<ZonePastor[]>(this.url(`/zones/${zoneId}/pastors`), {
      params: inactive ? { inactive: true } : {},
    });
  }
  activity() {
    return this.http.get<ActivityEntry[]>(this.url('/activity'));
  }
  exportActivity() {
    return this.http.get(this.url('/activity/export'), { responseType: 'blob' });
  }
  systemStatus() {
    return this.http.get<SystemCheck[]>(this.url('/system/status'));
  }
  testEmail() {
    return this.http.post(this.url('/system/test-email'), {});
  }
  resendInvitation(id: string) {
    return this.http.post(this.url(`/users/${id}/resend-invitation`), {});
  }

  zoneDrive(zoneId: string) {
    return this.http.get<{ configured: boolean; folder_id: string | null }>(this.url(`/zones/${zoneId}/drive`));
  }
  setZoneDrive(zoneId: string, refresh_token: string, folder_id: string) {
    return this.http.put<{ configured: boolean; folder_id: string | null }>(this.url(`/zones/${zoneId}/drive`), {
      refresh_token,
      folder_id,
    });
  }
  analytics(zoneId: string, start: string, end: string) {
    return this.http.get<Analytics>(this.url(`/zones/${zoneId}/analytics`), { params: { start, end } });
  }
  exportConsolidated(zoneId: string, period: string, format: 'xlsx' | 'pdf') {
    return this.http.get(this.url(`/zones/${zoneId}/consolidated/export`), {
      params: { period, format },
      responseType: 'blob',
    });
  }
  historical(churchId: string) {
    return this.http.get<HistoricalMonth[]>(this.url(`/churches/${churchId}/historical`));
  }
  saveHistorical(
    churchId: string,
    months: { period: string; tithes: number; offerings: number; total_expenses: number }[],
  ) {
    return this.http.put<HistoricalMonth[]>(this.url(`/churches/${churchId}/historical`), { months });
  }
  deleteHistorical(churchId: string, period: string) {
    return this.http.delete<void>(this.url(`/churches/${churchId}/historical/${period}`));
  }
}
