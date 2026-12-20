import { Component, computed, input } from '@angular/core';

/** The same rules the server applies (at least 10, not only letters nor only numbers). */
export function passwordChecks(password: string) {
  return [
    { ok: password.length >= 10, text: 'Mínimo 10 caracteres' },
    { ok: /\p{L}/u.test(password), text: 'Al menos una letra' },
    { ok: /[^\p{L}]/u.test(password), text: 'Al menos un número o un símbolo' },
  ];
}

export const passwordProblem = (password: string) => {
  const missing = passwordChecks(password).filter((c) => !c.ok);
  return missing.length ? `Falta: ${missing.map((c) => c.text.toLowerCase()).join(' y ')}.` : null;
};

const LEVELS = ['Muy débil', 'Débil', 'Aceptable', 'Buena', 'Fuerte'];

/** 0 to 4. Meeting the rules is "Aceptable"; length and variety add to it. */
export function passwordStrength(password: string): number {
  if (!password) return 0;
  const common = /^(.)\1+$|123456|abcdef|qwerty|password|contrase/i.test(password);
  if (passwordProblem(password)) return password.length >= 6 && !common ? 1 : 0;
  if (common) return 1;
  const variety = [/\p{Ll}/u, /\p{Lu}/u, /\d/, /[^\p{L}\d]/u].filter((r) => r.test(password)).length;
  return 2 + (password.length >= 14 || variety === 4 ? 1 : 0) + (password.length >= 12 && variety >= 3 ? 1 : 0);
}

@Component({
  selector: 'app-password-rules',
  template: `
    <div class="pw-rules" aria-live="polite">
      <div class="meter" [attr.data-level]="level()"><i></i><i></i><i></i><i></i></div>
      <p class="level">
        Seguridad: <strong>{{ password() ? label() : 'sin escribir' }}</strong>
      </p>
      <ul>
        @for (c of checks(); track c.text) {
          <li [class.ok]="c.ok">{{ c.ok ? '✓' : '○' }} {{ c.text }}</li>
        }
      </ul>
    </div>
  `,
})
export class PasswordRules {
  password = input.required<string>();
  checks = computed(() => passwordChecks(this.password()));
  level = computed(() => passwordStrength(this.password()));
  label = computed(() => LEVELS[this.level()]);
}
