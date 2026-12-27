import { Component, effect, inject, input, output, signal } from '@angular/core';
import { Dialogs } from '../../shared/dialogs';
import { shrink } from '../../shared/shrink';
import { spanish } from '../../shared/server-text';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { UploadQueue } from '../../core/upload-queue';
import { Attachment } from '../../core/models';
import { ImageViewer } from '../../shared/image-viewer';

/** Receipts (photo or PDF, max 4 MB) linked to one service row or one expense line. */
@Component({
  selector: 'app-receipts',
  imports: [ImageViewer],
  template: `
    @for (a of items(); track a.id) {
      <span class="chip">
        <a href="#" (click)="open($event, a)">{{ a.original_name }}</a>
        @if (isZonal()) {
          <button type="button" class="secondary" [attr.aria-pressed]="a.retain" (click)="retain(a)">
            {{ a.retain ? 'Conservado' : 'Conservar' }}
          </button>
        }
        @if (editable()) {
          <button type="button" class="secondary" (click)="remove(a)" aria-label="Eliminar comprobante">×</button>
        }
      </span>
    }
    @if (editable() && persisted()) {
      <label class="file"
        >+ Comprobante
        <input type="file" accept="image/*,application/pdf" (change)="pick($event)" hidden />
      </label>
    } @else if (editable()) {
      <small class="hint">Guarda para adjuntar comprobantes.</small>
    }
    @if (queued() > 0) {
      <small class="hint">{{ queued() }} comprobante(s) esperan conexión para subirse.</small>
    }
    @if (error()) {
      <small class="error">{{ error() }}</small>
    }
    @if (viewing(); as v) {
      <app-image-viewer [src]="v.url" [name]="v.name" (closed)="viewing.set(null)" />
    }
  `,
  styles: `
    .chip {
      display: inline-flex;
      gap: 0.3rem;
      align-items: center;
      background: #eef2f6;
      padding: 0.1rem 0.5rem;
      border-radius: 12px;
      margin-right: 0.3rem;
    }
    .file {
      display: inline-block;
      color: var(--c);
      cursor: pointer;
    }
  `,
})
export class Receipts {
  private api = inject(ApiService);
  private queue = inject(UploadQueue);
  private auth = inject(AuthService);
  private dialogs = inject(Dialogs);
  reportId = input.required<string>();
  lineType = input.required<'service' | 'expense'>();
  lineId = input.required<string>();
  all = input.required<Attachment[]>();
  editable = input(false);
  persisted = input(false);
  changed = output<void>();
  queued = signal(0);
  error = signal('');
  viewing = signal<{ url: string; name: string } | null>(null);

  constructor() {
    effect(() => {
      this.queue.changes();
      void this.queue.pending(this.reportId(), this.lineId()).then((n) => this.queued.set(n));
    });
  }

  isZonal() {
    return this.auth.user()?.role === 'zonal';
  }
  /** A pinned receipt is never moved to the archive (for example during an audit). */
  retain(a: Attachment) {
    this.api.retainAttachment(a.id, !a.retain).subscribe({
      next: () => this.changed.emit(),
      error: () => this.dialogs.error('No se pudo cambiar. Revisa tu conexión.'),
    });
  }
  items() {
    return this.all().filter((a) => a.line_id === this.lineId());
  }

  async pick(event: Event) {
    const input = event.target as HTMLInputElement;
    const picked = input.files?.[0];
    input.value = '';
    if (!picked) return;
    const file = await shrink(picked);
    if (file.size > 4 * 1024 * 1024) {
      this.error.set('El archivo supera 4 MB.');
      return;
    }
    this.error.set('');
    this.api.upload(this.reportId(), file, this.lineType(), this.lineId()).subscribe({
      next: () => this.changed.emit(),
      error: (e) => {
        if (e.status === 0) {
          // offline: keep the file on the device and send it when the connection returns
          this.queue
            .add(this.reportId(), this.lineType(), this.lineId(), file)
            .catch(() => this.error.set('No hay espacio en este dispositivo para guardar el archivo.'));
        } else {
          const detail = e.error?.detail;
          this.error.set(typeof detail === 'string' ? spanish(detail) : 'No se pudo subir el archivo.');
        }
      },
    });
  }
  async remove(a: Attachment) {
    const yes = await this.dialogs.confirm({
      title: 'Eliminar comprobante',
      message: `"${a.original_name}" se borrará y no se puede recuperar.`,
      confirmLabel: 'Eliminar',
      danger: true,
    });
    if (!yes) return;
    this.api.deleteAttachment(a.id).subscribe({
      next: () => this.changed.emit(),
      error: () => this.dialogs.error('No se pudo completar. Revisa tu conexión.'),
    });
  }
  open(event: Event, a: Attachment) {
    event.preventDefault();
    const failed = () => {
      tab?.close();
      this.dialogs.error('No se pudo abrir el comprobante. Revisa tu conexión.');
    };
    const show = (url: string) => {
      // photos open in the viewer (with zoom); PDFs keep opening in their own tab
      if (a.content_type.startsWith('image/')) this.viewing.set({ url, name: a.original_name });
      else if (tab) tab.location.href = url;
    };
    const tab = a.content_type.startsWith('image/') ? null : window.open('', '_blank');
    if (tab) tab.opener = null;
    this.api.downloadUrl(a.id).subscribe({
      next: (r) => {
        if (!r.archived) show(r.url);
        else this.api.archivedFile(a.id).subscribe({ next: (b) => show(URL.createObjectURL(b)), error: failed });
      },
      error: failed,
    });
  }
}
