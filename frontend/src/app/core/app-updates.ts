import { inject } from '@angular/core';
import { SwUpdate } from '@angular/service-worker';
import { filter } from 'rxjs';
import { Dialogs } from '../shared/dialogs';

/** Says when a newer version was published, so nobody keeps working on an old one unaware. */
export function watchForUpdates() {
  const updates = inject(SwUpdate);
  const dialogs = inject(Dialogs);
  if (!updates.isEnabled) return;
  updates.versionUpdates.pipe(filter((e) => e.type === 'VERSION_READY')).subscribe(async () => {
    const yes = await dialogs.confirm({
      title: 'Hay una versión nueva',
      message: 'Actualiza para usarla. Lo que estés escribiendo en un informe queda guardado en este equipo.',
      confirmLabel: 'Actualizar',
    });
    if (yes) location.reload();
  });
}
