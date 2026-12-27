/** Messages the API sends in English that a person may get to read. */
const SPANISH: Record<string, string> = {
  'Only JPG, PNG, WEBP or PDF files are accepted': 'Solo se aceptan archivos JPG, PNG, WEBP o PDF.',
  'Reports cannot be created for future months': 'No se pueden crear informes de meses futuros.',
  "A donor is not in this church's directory": 'Un donante no está en el directorio de esta iglesia.',
  'Unknown expense category': 'Ese rubro de gastos no existe.',
  'That receipt is not part of this report': 'Ese comprobante no es de este informe.',
  'This receipt was archived': 'Este comprobante ya fue archivado.',
  'You cannot change this report': 'No puedes cambiar este informe.',
  'A church with that name already exists in the zone': 'Ya hay una iglesia con ese nombre en la zona.',
  'A zone with that name already exists': 'Ya hay una zona con ese nombre.',
  'That email is already registered': 'Ese correo ya está registrado.',
  'Deactivate the churches of the zone first': 'Primero desactiva las iglesias de la zona.',
  'The zone has no zonal pastor right now': 'La zona no tiene pastor zonal ahora.',
  'The zone is inactive; reactivate it first': 'La zona está inactiva; reactívala primero.',
  'That account is deactivated; reactivate it first': 'Esa cuenta está desactivada; reactívala primero.',
  'The church is inactive; reactivate it first': 'La iglesia está inactiva; reactívala primero.',
  "That document is already in this church's directory": 'Esa cédula ya está en el directorio.',
  'That account is already active': 'Esa cuenta ya está activa.',
  'The rubro is already running': 'Ese rubro ya se está aplicando.',
  'Historical totals are only for months before the current one':
    'Los meses anteriores son solo los previos al actual.',
  'Only a report that was never sent can be deleted': 'Solo se puede eliminar un informe que nunca se envió.',
  'That month is out of range': 'Ese mes está fuera de rango.',
  'Add at least one meeting date': 'Agrega al menos un culto con su fecha.',
  'A report for that month already exists': 'Ya existe un informe de ese mes.',
  'A month appears more than once': 'Hay un mes repetido.',
  'Current password is incorrect': 'La contraseña actual no es correcta.',
  'The rubro already ended': 'Ese rubro ya había terminado.',
  'Every meeting date must belong to the report month': 'Las fechas de los cultos deben ser del mes del informe.',
  'That month already has a historical total; remove it first':
    'Ese mes ya tiene un total en «Meses anteriores»; quítalo primero.',
  'A required expense category is missing': 'Falta un rubro de la zona. Recarga el informe.',
  'You were not in charge of this church that month; ask the zonal pastor for access':
    'No estabas a cargo de la iglesia ese mes; pide acceso al pastor zonal.',
  'Invalid or expired link': 'El enlace no es válido, ya se usó o venció.',
  'Invalid code': 'El código no es válido.',
  'Invalid password or code': 'Contraseña o código incorrectos.',
  'No pending invitation for that user': 'Esa persona no tiene una invitación pendiente.',
  'Only JPEG, PNG or WebP pictures are accepted': 'Solo se aceptan imágenes JPG, PNG o WebP.',
  'Only sent reports can be received': 'Solo se pueden recibir informes enviados.',
  'Only sent reports can be returned': 'Solo se pueden devolver informes enviados.',
  'That file is not a valid picture': 'Ese archivo no es una imagen válida.',
  'That month is too old': 'Ese mes es demasiado antiguo.',
  'That pastor belongs to another zone': 'Ese pastor pertenece a otra zona.',
  'The amounts add up to more than the system can hold': 'Las cifras suman más de lo que el sistema admite.',
  'The church already has a titular pastor': 'La iglesia ya tiene un pastor titular.',
  'The e-mail could not be sent': 'No se pudo enviar el correo.',
  'The file is empty': 'El archivo está vacío.',
  'The report was already sent': 'El informe ya fue enviado.',
  'The request was already decided': 'La solicitud ya fue respondida.',
  'There are received reports from that month on': 'Ya hay informes recibidos desde ese mes: elige uno posterior.',
  'You cannot edit this report': 'No puedes editar este informe.',
  'You are not assigned to this church': 'No estás asignado a esta iglesia.',
};

/** Messages that carry a number or a month. */
const PATTERNS: [RegExp, (value: string) => string][] = [
  [/^The file is larger than (\d+) MB$/, (mb) => `El archivo supera ${mb} MB.`],
  [/^At most (\d+) files per item$/, (n) => `Máximo ${n} comprobantes por renglón.`],
  [/^(\d{4}-\d{2}) already has a full report/, (m) => `${m} ya tiene un informe completo; edita ese informe.`],
];

export const spanish = (text: string) => {
  if (SPANISH[text]) return SPANISH[text];
  for (const [pattern, say] of PATTERNS) {
    const found = pattern.exec(text);
    if (found) return say(found[1]);
  }
  return text;
};
