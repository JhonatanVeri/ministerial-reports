import { HttpClient } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { tap } from 'rxjs';
import { environment } from '../../environments/environment';
import { claimDeviceData, hasUnsentWork, wipeDeviceData } from './device-data';
import { TokenOut, User } from './models';
import { Dialogs } from '../shared/dialogs';

const KEY = 'mr.session';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private http = inject(HttpClient);
  private router = inject(Router);
  private dialogs = inject(Dialogs);
  private state = signal<{ token: string; user: User } | null>(this.restore());

  readonly user = computed(() => this.state()?.user ?? null);
  readonly token = computed(() => this.state()?.token ?? null);
  readonly isLoggedIn = computed(() => this.state() !== null);

  private restore() {
    try {
      return JSON.parse(localStorage.getItem(KEY) ?? 'null');
    } catch {
      return null;
    }
  }
  private store(out: TokenOut) {
    const value = { token: out.access_token, user: out.user };
    this.state.set(value);
    localStorage.setItem(KEY, JSON.stringify(value));
    void claimDeviceData(out.user.id);
  }

  login(email: string, password: string, code?: string) {
    return this.http.post<TokenOut>(`${environment.apiUrl}/auth/login`, { email, password, code: code || null });
  }
  twoFactorSetup() {
    return this.http.post<{ secret: string; uri: string }>(`${environment.apiUrl}/auth/2fa/setup`, {});
  }
  twoFactorEnable(code: string) {
    return this.http.post<{ recovery_codes: string[] }>(`${environment.apiUrl}/auth/2fa/enable`, { code });
  }
  newRecoveryCodes(password: string, code: string) {
    return this.http.post<{ recovery_codes: string[] }>(`${environment.apiUrl}/auth/2fa/recovery-codes`, {
      password,
      code,
    });
  }
  twoFactorDisable(password: string, code: string) {
    return this.http.post<void>(`${environment.apiUrl}/auth/2fa/disable`, { password, code });
  }
  accept(out: TokenOut) {
    this.store(out);
  }
  acceptInvitation(token: string, new_password: string) {
    return this.http.post<TokenOut>(`${environment.apiUrl}/auth/invitation/accept`, { token, new_password });
  }
  forgot(email: string) {
    return this.http.post(`${environment.apiUrl}/auth/forgot-password`, { email });
  }
  reset(token: string, new_password: string) {
    return this.http.post(`${environment.apiUrl}/auth/reset-password`, { token, new_password });
  }

  updateProfile(full_name: string, phone: string) {
    return this.http.patch<User>(`${environment.apiUrl}/auth/me`, { full_name, phone }).pipe(
      tap((user) => {
        const current = this.state();
        if (current) this.store({ access_token: current.token, user });
      }),
    );
  }
  /** The server closes the session on success, so the caller sends the person to sign in again. */
  changePassword(current_password: string, new_password: string) {
    return this.http.post<void>(`${environment.apiUrl}/auth/change-password`, { current_password, new_password });
  }

  acceptDataNotice() {
    return this.http.post<User>(`${environment.apiUrl}/auth/accept-data-notice`, {}).pipe(
      tap((user) => {
        const current = this.state();
        if (current) this.store({ access_token: current.token, user });
      }),
    );
  }

  /** Clears the local session; called on logout and when the server answers 401. */
  clear() {
    this.state.set(null);
    localStorage.removeItem(KEY);
    this.router.navigateByUrl('/login');
  }
  async logout() {
    // Signing out removes what is kept on this device; warn before unsent work is lost.
    if (await hasUnsentWork()) {
      const yes = await this.dialogs.confirm({
        title: 'Hay cambios sin subir',
        message: 'Si cierras sesión se borran de este equipo los cambios y comprobantes que no se han subido.',
        confirmLabel: 'Cerrar y borrar',
        danger: true,
      });
      if (!yes) return;
    }
    await wipeDeviceData();
    this.http
      .post(`${environment.apiUrl}/auth/logout`, {})
      .subscribe({ complete: () => this.clear(), error: () => this.clear() });
  }
}
