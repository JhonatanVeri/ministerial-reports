import { Role } from '../core/models';

/** One stop of the guided tour. `path` is opened and `target` is lit up while it is shown. */
export interface TourStep {
  title: string;
  text: string;
  path?: string;
  target?: string;
}

export interface Faq {
  topic: string;
  question: string;
  answer: string;
  roles?: Role[];
}

/** A menu entry: the first stop of each section. */
const section = (path: string, title: string, text: string): TourStep => ({
  title,
  text,
  path,
  target: `.side a[href="${path}"]`,
});

/** Something inside the section that is open. */
const inside = (path: string, name: string, title: string, text: string): TourStep => ({
  title,
  text,
  path,
  target: `[data-tour="${name}"]`,
});

const END: TourStep = {
  title: 'Cuando tengas dudas',
  text: 'Este botón abre las preguntas frecuentes, y desde ahí puedes repetir el tutorial.',
  target: '.help-fab',
};

const MENU = 'El menú está a la izquierda; en el celular se abre con el botón ☰.';

export const TOURS: Record<Role, TourStep[]> = {
  pastor: [
    { title: 'Bienvenido', text: `Te muestro, paso a paso, dónde está cada cosa. ${MENU}` },
    section('/', 'Sección «Informes»', 'Aquí entregas el informe mensual de tu iglesia.'),
    inside('/', 'month', 'Elige el mes', 'Escoge de qué mes es el informe que vas a hacer.'),
    inside(
      '/',
      'new-report',
      'Crea el informe',
      'Pulsa aquí para empezar. Si ya tienes el informe del mes anterior, aparece un botón para copiarlo y no escribir todo otra vez. Dentro del informe te seguiré guiando.',
    ),
    inside('/', 'report-list', 'Tus informes', 'Aquí ves el estado de cada uno y lo abres con «Abrir».'),
    {
      title: 'Avisos',
      text: 'La campana te avisa cuando el pastor zonal te devuelve un informe con observaciones.',
      path: '/',
      target: '[data-bell]',
    },
    section('/historical', 'Sección «Meses anteriores»', 'Para los meses previos al sistema.'),
    inside(
      '/historical',
      'historical-save',
      'Guarda los totales',
      'Escribe solo los totales de cada mes y pulsa aquí.',
    ),
    section('/access', 'Sección «Accesos»', 'Si eres nuevo, aquí pides ver informes anteriores.'),
    inside('/access', 'request-access', 'Pide el acceso', 'Elige el mes y envía la solicitud al pastor zonal.'),
    section(
      '/directory',
      'Sección «Directorio»',
      'Las personas que diezman. Las ven tu iglesia y, solo para consulta, el pastor zonal.',
    ),
    inside('/directory', 'add-person', 'Agrega una persona', 'Con su nombre y cédula; la dirección es opcional.'),
    END,
  ],
  zonal: [
    { title: 'Bienvenido', text: `Te muestro cómo preparar tu zona y revisar los informes. ${MENU}` },
    section('/admin', 'Sección «Administración»', 'Aquí preparas las iglesias y los pastores de tu zona.'),
    inside('/admin', 'new-church', 'Crea cada iglesia', 'Empieza por aquí.'),
    inside('/admin', 'invite-pastor', 'Invita al pastor', 'Recibirá un correo para crear su contraseña.'),
    inside('/admin', 'tabs', 'Pestañas', 'Cambia entre iglesias, pastores e imágenes de la pantalla de ingreso.'),
    section('/zone/parameters', 'Sección «Parámetros»', 'Revísalos antes del primer informe.'),
    inside(
      '/zone/parameters',
      'save-param',
      'Porcentajes y fecha límite',
      'Elige el parámetro, el valor y desde qué mes aplica, y guarda.',
    ),
    inside('/zone/parameters', 'new-rubro', 'Rubros de gastos', 'Agrega gastos que deban salir en los informes.'),
    section('/zone', 'Sección «Mi zona»', 'Aquí revisas lo que envían los pastores.'),
    inside(
      '/zone',
      'overview',
      'Recibe o devuelve',
      'Pulsa «Marcar como recibido» para abrir un informe, o devuélvelo con observaciones.',
    ),
    inside('/zone', 'consolidated', 'Consolidado', 'La suma de los informes que ya recibiste.'),
    section('/zone/dashboard', 'Sección «Tablero»', 'Compara meses e iglesias.'),
    inside('/zone/dashboard', 'dash-export', 'Descargar', 'El consolidado en Excel o PDF.'),
    END,
  ],
  admin: [
    {
      title: 'Bienvenido',
      text: `Como administrador preparas las zonas y ayudas con las cuentas; no ves informes ni directorios. ${MENU}`,
    },
    section('/admin', 'Sección «Administración»', 'Aquí creas las zonas y sus pastores zonales.'),
    inside('/admin', 'new-zone', 'Crea la zona', 'Empieza por aquí.'),
    inside('/admin', 'invite-zonal', 'Invita al pastor zonal', 'Recibirá un correo para crear su contraseña.'),
    inside('/admin', 'tabs', 'Pestañas', 'En «Cuentas» desbloqueas o reenvías invitaciones.'),
    section('/system', 'Sección «Estado del sistema»', 'Comprueba la base de datos, el correo y los archivos.'),
    inside('/system', 'send-test', 'Correo de prueba', 'Confirma que los correos están llegando.'),
    section('/security', 'Sección «Seguridad»', 'Decide quién recibe un código por correo al ingresar.'),
    inside('/security', 'two-factor', 'Código por correo', 'Actívalo para los roles que quieras proteger más.'),
    END,
  ],
};

/** Shown the first time someone opens a report they can edit. */
export const REPORT_TOUR: TourStep[] = [
  { title: 'Así se llena el informe', text: 'Primero los datos generales, arriba; luego estas partes.' },
  {
    title: 'Cultos',
    text: 'Agrega un renglón por cada culto, con su asistencia, diezmos y ofrendas.',
    target: '[data-tour="r-services"]',
  },
  {
    title: 'Donantes',
    text: 'Anota quién diezmó. La suma debe ser igual a los diezmos del mes.',
    target: '[data-tour="r-donors"]',
  },
  { title: 'Gastos', text: 'Registra los gastos del mes.', target: '[data-tour="r-expenses"]' },
  {
    title: 'Resumen',
    text: 'Los totales y los dineros a enviar se calculan solos al guardar.',
    target: '[data-tour="r-summary"]',
  },
  {
    title: 'Guarda',
    text: 'Guarda primero; después podrás adjuntar fotos o PDF de los comprobantes.',
    target: '[data-tour="r-save"]',
  },
  { title: 'Envía', text: 'Cuando todo cuadre, envíalo al pastor zonal.', target: '[data-tour="r-send"]' },
];

const FIELD: Role[] = ['pastor', 'zonal'];
const MANAGERS: Role[] = ['admin', 'zonal'];

export const FAQS: Faq[] = [
  {
    topic: 'Mi cuenta',
    question: 'Olvidé mi contraseña. ¿Qué hago?',
    answer:
      'En la pantalla de ingreso pulsa «¿Olvidaste tu contraseña?» y escribe tu correo. El enlace vence en 45 minutos. Revisa también el spam.',
  },
  {
    topic: 'Mi cuenta',
    question: '¿Cómo cambio mi contraseña o mis datos?',
    answer:
      'Abre tu nombre, arriba a la derecha, y entra en «Mi perfil». La contraseña necesita mínimo 10 caracteres, con letras y números o símbolos.',
  },
  {
    topic: 'Mi cuenta',
    question: '¿Por qué se cerró mi sesión?',
    answer:
      'Cada cuenta permite una sola sesión abierta: al entrar en otro equipo se cierra la anterior. La sesión también vence después de 12 horas.',
  },
  {
    topic: 'Mi cuenta',
    question: 'Mi cuenta aparece bloqueada.',
    answer:
      'Después de 5 intentos fallidos se bloquea por 15 minutos. Espera, o pide al administrador que la desbloquee.',
  },
  {
    topic: 'Mi cuenta',
    question: 'El enlace de activación no funciona.',
    answer:
      'Vence en 48 horas, solo sirve una vez y deja de servir si corrigen tu correo. Pide que te reenvíen la invitación.',
  },
  {
    topic: 'Informes',
    question: '¿Qué significa cada estado?',
    answer:
      'Borrador: aún no se ha enviado. Enviado: el pastor zonal todavía no lo marca como recibido. Recibido: ya lo recibió. Con observaciones: lo devolvió para corregir.',
    roles: FIELD,
  },
  {
    topic: 'Informes',
    question: '¿Por qué no me deja enviar el informe?',
    answer:
      'Debe tener al menos un culto, los donantes deben sumar los diezmos y «Ofrendas varias» debe ser igual a las ofrendas del mes, incluida la especial dominical.',
    roles: FIELD,
  },
  {
    topic: 'Informes',
    question: '¿Puedo corregir un informe que ya envié?',
    answer:
      'Sí. Si aún no lo han recibido, el cambio se refleja solo. Si ya lo recibieron, corrígelo y pulsa «Enviar actualización».',
    roles: FIELD,
  },
  {
    topic: 'Informes',
    question: '¿Qué pasa si envío tarde?',
    answer: 'Se puede enviar igual; queda marcado con los días de retraso.',
    roles: FIELD,
  },
  {
    topic: 'Informes',
    question: '¿Cómo adjunto un comprobante?',
    answer:
      'Guarda el informe y pulsa «+ Comprobante» en el culto o gasto. Acepta fotos y PDF de hasta 4 MB, máximo 5 por renglón.',
    roles: FIELD,
  },
  {
    topic: 'Informes',
    question: '¿Puedo trabajar sin internet?',
    answer:
      'Sí, en parte. Si el informe ya estaba abierto, lo que escribas queda guardado en el equipo. Si lo dejas abierto se sube al volver la conexión; si lo cerraste, ábrelo y pulsa «Guardar» (la lista lo marca como «cambios sin subir»). También puedes volver a abrir los informes que viste antes. Crear un informe nuevo, enviarlo y descargarlo sí necesita internet. Si mientras tanto el informe cambió en otro equipo, al abrirlo te preguntará si descartas lo que escribiste aquí. No cierres sesión con cambios sin subir: se borrarían.',
    roles: FIELD,
  },
  {
    topic: 'Informes',
    question: '¿Por qué no puedo quitar un gasto?',
    answer:
      'Los que dicen «Rubro de la zona» los definió el pastor zonal: solo se escribe el valor, que puede quedar en cero.',
    roles: FIELD,
  },
  {
    topic: 'Informes',
    question: 'Soy nuevo y no veo los informes anteriores.',
    answer: 'Entra en «Accesos», elige el mes y pide autorización al pastor zonal.',
    roles: ['pastor'],
  },
  {
    topic: 'Zona',
    question: '¿Por qué no puedo abrir un informe enviado?',
    answer: 'Primero pulsa «Marcar como recibido» en «Mi zona».',
    roles: ['zonal'],
  },
  {
    topic: 'Zona',
    question: '¿Un cambio de porcentaje afecta los meses anteriores?',
    answer:
      'El cambio aplica desde el mes que indiques. No se puede poner hacia atrás sobre meses que ya tienen informes recibidos.',
    roles: ['zonal'],
  },
  {
    topic: 'Zona',
    question: 'Un pastor no recibió la invitación.',
    answer: 'Pídele revisar el spam. Puedes reenviarla desde «Administración», en la pestaña de pastores o de cuentas.',
    roles: MANAGERS,
  },
  {
    topic: 'Privacidad',
    question: '¿Qué hago si aparece «Hay una versión nueva»?',
    answer: 'Pulsa «Actualizar». Lo que estés escribiendo en un informe queda guardado en tu equipo.',
    roles: ['pastor', 'zonal', 'admin'],
  },
  {
    topic: 'Privacidad',
    question: '¿Cómo borro los datos de una persona?',
    answer:
      'En «Directorio», pulsa «Suprimir» en su renglón. Los informes ya hechos conservan lo que dicen; si solo quieres que no aparezca, desactívala.',
    roles: ['pastor'],
  },
  {
    topic: 'Privacidad',
    question: '¿Quién puede ver los datos de los donantes?',
    answer:
      'El pastor de la iglesia y el pastor zonal de la zona. El administrador no ve informes ni directorios. Se tratan según la Ley 1581 de 2012.',
  },
];
