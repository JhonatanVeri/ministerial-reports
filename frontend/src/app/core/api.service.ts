import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { environment } from '../../environments/environment';
import { Attachment, Church, Observation, Report, ReportDocument, ReportListItem } from './models';

@Injectable({ providedIn: 'root' })
export class ApiService {
  private http = inject(HttpClient);
  private url = (p: string) => `${environment.apiUrl}${p}`;

  churches() { return this.http.get<Church[]>(this.url('/churches')); }
  reports(params: Record<string, string> = {}) { return this.http.get<ReportListItem[]>(this.url('/reports'), { params }); }
  report(id: string) { return this.http.get<Report>(this.url(`/reports/${id}`)); }
  createReport(church_id: string, period: string, copy_from_previous: boolean) {
    return this.http.post<Report>(this.url('/reports'), { church_id, period, copy_from_previous });
  }
  saveReport(id: string, doc: ReportDocument, version: number) {
    return this.http.put<Report>(this.url(`/reports/${id}`), { ...doc, version });
  }
  submit(id: string) { return this.http.post<Report>(this.url(`/reports/${id}/submit`), {}); }
  receive(id: string) { return this.http.post<Report>(this.url(`/reports/${id}/receive`), {}); }
  returnReport(id: string, text: string) { return this.http.post<Observation>(this.url(`/reports/${id}/return`), { text }); }
  observations(id: string) { return this.http.get<Observation[]>(this.url(`/reports/${id}/observations`)); }
  overview(zoneId: string, period: string) {
    return this.http.get<ReportListItem[]>(this.url(`/zones/${zoneId}/overview`), { params: { period } });
  }
  exportFile(id: string, format: 'xlsx' | 'pdf') {
    return this.http.get(this.url(`/reports/${id}/export`), { params: { format }, responseType: 'blob' });
  }

  attachments(reportId: string) { return this.http.get<Attachment[]>(this.url(`/reports/${reportId}/attachments`)); }
  upload(reportId: string, file: File, line_type: string, line_id: string) {
    const body = new FormData();
    body.append('file', file);
    body.append('line_type', line_type);
    body.append('line_id', line_id);
    return this.http.post<Attachment>(this.url(`/reports/${reportId}/attachments`), body);
  }
  downloadUrl(id: string) { return this.http.get<{ url: string }>(this.url(`/attachments/${id}/download`)); }
  deleteAttachment(id: string) { return this.http.delete<void>(this.url(`/attachments/${id}`)); }
}
