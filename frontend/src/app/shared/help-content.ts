import { Role } from '../core/models';

/** One stop of the guided tour. `path` is opened and `target` is highlighted while it is shown. */
export interface TourStep {
  title: string;
  text: string;
  how?: string[];
  path?: string;
  target?: string;
}

export interface Faq {
  topic: string;
  question: string;
  answer: string;
  roles?: Role[];
}

const link = (path: string) => `.side a[href="${path}"]`;

const END: TourStep = {
  title: 'Cuando tengas dudas',
  text: 'En «Preguntas frecuentes» están las respuestas y puedes repetir este tutorial cuando quieras.',
  path: '/help',
  target: link('/help'),
};

export const TOURS: Record<Role, TourStep[]> = {
  pastor: [
    {
      title: 'Bienvenido',
      text: 'En pocos pasos verás cómo entregar el informe mensual de tu iglesia. El menú está a la izquierda; en el celular se abre con el botón ☰.',
    },
    {
      title: '1. Crea el informe del mes',
      text: 'En «Reportes» ves tus informes y empiezas uno nuevo.',
      how: [
        'Elige el mes en «Mes del reporte».',
        'Pulsa «Nuevo reporte», o «Nuevo copiando el anterior» para no escribir todo otra vez.',
      ],
      path: '/',
      target: link('/'),
    },
    {
      title: '2. Llénalo',
      text: 'Dentro del informe completa cada sección y pulsa «Guardar».',
      how: [
        'Agrega un renglón por cada culto, con diezmos y ofrendas.',
        'Anota los donantes: deben sumar los diezmos del mes.',
        'Registra los gastos. El resumen se calcula solo al guardar.',
      ],
      path: '/',
      target: link('/'),
    },
    {
      title: '3. Adjunta y envía',
      text: 'Después de guardar puedes adjuntar fotos o PDF de los comprobantes (hasta 4 MB cada uno).',
      how: [
        'Pulsa «+ Comprobante» en el culto o gasto que corresponda.',
        'Cuando todo cuadre, pulsa «Enviar al pastor zonal».',
      ],
      path: '/',
      target: link('/'),
    },
    {
      title: '4. Atiende las observaciones',
      text: 'Si el pastor zonal devuelve el informe, te avisa la campana de arriba. Corrige, marca «Ya la atendí» y vuelve a enviarlo.',
      path: '/',
      target: '[data-bell]',
    },
    {
      title: 'Directorio de tu iglesia',
      text: 'Guarda aquí a las personas que diezman. Solo tu iglesia puede verlas.',
      path: '/directory',
      target: link('/directory'),
    },
    {
      title: 'Meses anteriores',
      text: 'Para los meses previos al sistema basta con escribir los totales.',
      path: '/historical',
      target: link('/historical'),
    },
    END,
  ],
  zonal: [
    {
      title: 'Bienvenido',
      text: 'Este recorrido muestra cómo preparar tu zona y revisar los informes. El menú está a la izquierda; en el celular se abre con el botón ☰.',
    },
    {
      title: '1. Crea las iglesias e invita a los pastores',
      text: 'En «Administración» preparas tu zona.',
      how: [
        'En la pestaña «Iglesias» pulsa «Nueva iglesia».',
        'Luego invita al pastor: recibirá un correo para crear su contraseña.',
      ],
      path: '/admin',
      target: link('/admin'),
    },
    {
      title: '2. Revisa los parámetros',
      text: 'Confirma los porcentajes del distrito y de finca, el día límite y los rubros de gastos antes del primer informe.',
      path: '/zone/parameters',
      target: link('/zone/parameters'),
    },
    {
      title: '3. Recibe los informes',
      text: 'En «Mi zona» ves quién envió y quién falta.',
      how: [
        'Pulsa «Marcar como recibido» para abrir un informe enviado.',
        'Si algo está mal, usa «Devolver con observaciones».',
        'Abajo está el consolidado de la zona.',
      ],
      path: '/zone',
      target: link('/zone'),
    },
    {
      title: '4. Sigue la zona',
      text: 'El «Tablero» compara meses e iglesias y descarga el consolidado en Excel o PDF.',
      path: '/zone/dashboard',
      target: link('/zone/dashboard'),
    },
    {
      title: 'Protege tu cuenta',
      text: 'En «Seguridad» puedes activar la verificación en dos pasos. Guarda los códigos de recuperación.',
      path: '/security',
      target: link('/security'),
    },
    END,
  ],
  admin: [
    {
      title: 'Bienvenido',
      text: 'Como administrador preparas las zonas y ayudas con las cuentas. No tienes acceso a los informes ni a los directorios.',
    },
    {
      title: '1. Crea las zonas',
      text: 'En «Administración» creas cada zona e invitas a su pastor zonal.',
      how: [
        'Pulsa «Nueva zona».',
        'Pulsa «Invitar pastor zonal»: recibirá un correo para crear su contraseña.',
        'La pestaña «Cuentas» sirve para desbloquear o reenviar invitaciones.',
      ],
      path: '/admin',
      target: link('/admin'),
    },
    {
      title: '2. Comprueba el sistema',
      text: 'En «Estado del sistema» verificas la base de datos, el correo y los archivos, y envías un correo de prueba.',
      path: '/system',
      target: link('/system'),
    },
    {
      title: '3. Protege tu cuenta',
      text: 'Activa la verificación en dos pasos en «Seguridad» y guarda los códigos de recuperación.',
      path: '/security',
      target: link('/security'),
    },
    END,
  ],
};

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
    answer: 'Vence en 48 horas y solo sirve una vez. Pide que te reenvíen la invitación.',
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
      'Si el informe ya está abierto, lo que escribas queda guardado en el equipo y se sube al volver la conexión. No cierres sesión antes: se borraría lo que no se haya subido.',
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
    question: '¿Quién puede ver los datos de los donantes?',
    answer:
      'El pastor de la iglesia y el pastor zonal de la zona. El administrador no ve informes ni directorios. Se tratan según la Ley 1581 de 2012.',
  },
];
