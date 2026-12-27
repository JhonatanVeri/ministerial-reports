/** Messages the API sends in English that a person may get to read. */
const SPANISH: Record<string, string> = {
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

export const spanish = (text: string) => SPANISH[text] ?? text;
