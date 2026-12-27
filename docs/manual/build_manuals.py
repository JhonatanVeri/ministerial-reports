"""Builds the three user manuals (pastor, zonal pastor, administrator) as PDF files.

Usage (from the repo root, with the backend virtualenv):
    backend/.venv/Scripts/python docs/manual/build_manuals.py <screenshots folder> <output folder>

The screenshots come from docs/manual/capture.py. The PDFs are not committed (see CLAUDE.md): build them
when the screens change and hand them out from the output folder.
"""

import sys
from datetime import date
from pathlib import Path

from PIL import Image as PilImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "backend" / "app" / "assets"
SHOTS = Path(sys.argv[1])
OUT = Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)


NAVY = colors.HexColor("#1b2a4a")
SOFT = colors.HexColor("#eef1f7")
AMBER = colors.HexColor("#fff4d6")
BASE = ParagraphStyle("base", fontName="Times-Roman", fontSize=11.5, leading=16, spaceAfter=5)
H1 = ParagraphStyle("h1", parent=BASE, fontName="Times-Bold", fontSize=20, leading=24, textColor=NAVY, spaceBefore=6, spaceAfter=8)
H2 = ParagraphStyle("h2", parent=BASE, fontName="Times-Bold", fontSize=14, leading=18, textColor=NAVY, spaceBefore=8, spaceAfter=4)
CAPTION = ParagraphStyle("cap", parent=BASE, fontSize=9.5, leading=12, textColor=colors.HexColor("#5a6275"), alignment=TA_CENTER)
BULLET = ParagraphStyle("bullet", parent=BASE, leftIndent=14, bulletIndent=2, spaceAfter=2)
TIPSTYLE = ParagraphStyle("tip", parent=BASE, fontSize=10.5, leading=14, spaceAfter=0)
COVER_T = ParagraphStyle("covt", parent=H1, fontSize=30, leading=36, alignment=TA_CENTER, spaceAfter=12)
COVER_S = ParagraphStyle("covs", parent=BASE, fontSize=15, leading=20, alignment=TA_CENTER, textColor=colors.HexColor("#3d4660"))

W, H = A4
MAX_W, MAX_H = W - 4 * cm, 12.5 * cm


def picture(name):
    path = SHOTS / f"{name}.png"
    with PilImage.open(path) as im:
        w, h = im.size
        if h > w * 2.0:  # very tall captures keep their top part
            im.crop((0, 0, w, int(w * 2.0))).save(path.with_suffix(".crop.png"))
            path, h = path.with_suffix(".crop.png"), int(w * 2.0)
    scale = min(MAX_W / w, MAX_H / h)
    img = Image(str(path), width=w * scale, height=h * scale)
    img.hAlign = "CENTER"
    frame = Table([[img]], colWidths=[w * scale + 6])
    frame.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#c9cfdd")),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    frame.hAlign = "CENTER"
    return frame


def tip(text, kind="Consejo"):
    box = Table([[Paragraph(f"<b>{kind}:</b> {text}", TIPSTYLE)]], colWidths=[MAX_W])
    box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), AMBER if kind != "Consejo" else SOFT),
                ("LEFTPADDING", (0, 0), (-1, -1), 9),
                ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return box


def footer(title):
    def draw(canvas, doc):
        canvas.saveState()
        canvas.setFont("Times-Roman", 9)
        canvas.setFillColor(colors.HexColor("#6b7390"))
        canvas.drawString(2 * cm, 1.2 * cm, f"ICC Distrito Nororiente · {title}")
        canvas.drawRightString(W - 2 * cm, 1.2 * cm, f"Página {doc.page}")
        canvas.restoreState()

    return draw


def build(filename, title, subtitle, intro, steps):
    story = [Spacer(1, 3 * cm)]
    logo = Image(str(ASSETS / "logo-row.png"), width=11 * cm, height=11 * cm * 120 / 540)
    logo.hAlign = "CENTER"
    flag = Image(str(ASSETS / "flag.png"), width=4.2 * cm, height=4.2 * cm * 468 / 420)
    flag.hAlign = "CENTER"
    story += [flag, Spacer(1, 0.8 * cm), logo, Spacer(1, 1.4 * cm), Paragraph(title, COVER_T), Paragraph(subtitle, COVER_S), Spacer(1, 1.6 * cm)]
    story += [Paragraph(intro, ParagraphStyle("ci", parent=BASE, alignment=TA_CENTER, fontSize=12.5, leading=18))]
    story += [Spacer(1, 3 * cm), Paragraph(f"Edición de {date.today().strftime('%d/%m/%Y')} · Sistema de Informes Ministeriales", CAPTION), PageBreak()]
    for n, step in enumerate(steps, 1):
        head, paras, image, caption, extras = step
        block = [Paragraph(f"{n}. {head}", H2)]
        for para in paras:
            block.append(Paragraph(para, BASE) if not para.startswith("•") else Paragraph(para[1:].strip(), BULLET, bulletText="•"))
        if image:
            shown = [Spacer(1, 4), picture(image)]
            if caption:
                shown += [Spacer(1, 3), Paragraph(caption, CAPTION)]
            block.append(KeepTogether(shown))
        for kind, text in extras:
            block += [Spacer(1, 5), tip(text, kind)]
        block.append(Spacer(1, 10))
        # a heading never stays alone at the bottom of a page
        story.append(KeepTogether(block[:3] if len(block) > 3 else block))
        story += block[3:]
    doc = SimpleDocTemplate(
        str(OUT / filename), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=2 * cm, title=title, author="ICC Distrito Nororiente"
    )
    doc.build(story, onFirstPage=lambda c, d: None, onLaterPages=footer(title))
    print("built", filename)


ENTER = (
    "Entrar al sistema",
    [
        "Abre <b>reportes-icc-nororiente.vercel.app</b> en el navegador del celular o del computador. Escribe tu correo y tu contraseña y pulsa «Ingresar».",
        "• <b>Primera vez:</b> te llega un correo de invitación. Abre el enlace, crea tu contraseña (mínimo 10 caracteres, con letras y números o símbolos) y listo. El enlace sirve una sola vez y vence en 48 horas; si venció, pide que te reenvíen la invitación.",
        "• <b>Código por correo:</b> si el Distrito lo activó para tu rol, después de la contraseña te llega un código de 6 dígitos al correo. Escríbelo en la tarjeta que aparece y entrarás.",
        "• <b>Olvidé mi contraseña:</b> pulsa «¿Olvidaste tu contraseña?», escribe tu correo y abre el enlace que te llega (vence en 45 minutos).",
    ],
    "login",
    "Pantalla de ingreso.",
    [
        ("Importante", "Los correos del sistema a veces llegan a <b>Spam</b>. Si no lo ves, búscalo ahí, ábrelo y pulsa «No es spam»: así tus próximos correos llegarán a la bandeja de entrada y verás el logo."),
        ("Consejo", "Cada cuenta permite una sola sesión abierta: si entras en otro equipo, se cierra la anterior. Tras 5 contraseñas equivocadas la cuenta se bloquea 15 minutos."),
    ],
)

HELP = (
    "Ayuda dentro del sistema",
    [
        "El botón redondo con «?» (abajo a la derecha) abre las preguntas frecuentes y te permite repetir el tutorial paso a paso cuando quieras.",
        "Tu nombre (arriba a la derecha) abre <b>Mi perfil</b>: ahí cambias tus datos y tu contraseña, y ves cuándo fue tu último ingreso. También ahí cierras sesión.",
    ],
    "pastor-profile",
    "Mi perfil.",
    [("Consejo", "Si usas un equipo que no es tuyo, cierra la sesión al terminar. Antes de cerrar, verifica que no tengas cambios sin subir: se borrarían de ese equipo.")],
)

PASTOR = [
    ENTER,
    (
        "Tu pantalla de inicio: «Informes»",
        [
            "Aquí entregas el informe mensual de tu iglesia. Arriba eliges el <b>mes</b>; debajo aparece una tarjeta con lo que falta:",
            "• <b>Amarilla:</b> falta crear o entregar el informe. Te dice qué falta (por ejemplo, registrar un culto o que los diezmos no coinciden con los donantes) y la fecha de vencimiento.",
            "• <b>Verde:</b> el informe ya fue enviado o recibido.",
            "Abajo está la lista de tus informes con su estado: <b>Borrador</b> (aún no enviado), <b>Enviado</b> (el pastor zonal no lo ha recibido), <b>Recibido</b> y <b>Con observaciones</b> (te lo devolvieron para corregir).",
            "<b>En el celular</b> tienes abajo una barra con Informes, Directorio y Meses anteriores. Dentro de un informe, el botón de los tres puntos muestra las descargas en Excel y PDF.",
        ],
        "pastor-home",
        "Inicio con la tarjeta de «lo que falta».",
        [("Consejo", "La fecha límite normal es el día 5 del mes siguiente. Se puede enviar tarde; queda marcado con los días de retraso.")],
    ),
    (
        "Crear el informe del mes",
        [
            "Elige el mes y pulsa <b>«Nuevo informe»</b> para empezar en blanco, o <b>«Nuevo copiando el anterior»</b> (aparece si ya existe el informe del mes anterior) para ahorrar digitación: copia los donantes y los gastos del mes anterior (los cultos se escriben cada mes).",
        ],
        "pastor-todo",
        "Los dos botones para crear el informe.",
        [("Importante", "Si copias el mes anterior, <b>revisa los valores</b>: los montos vienen del mes pasado y casi siempre cambian.")],
    ),
    (
        "Datos generales",
        [
            "Es la primera parte del informe: pastor, lugar y los movimientos de personas del mes (convertidos, reintegrados, bautizados, miembros activos e inactivos, etc.). Si no hubo, déjalos en 0.",
        ],
        "pastor-sec-data",
        "Datos generales del informe.",
        [],
    ),
    (
        "Cultos",
        [
            "Agrega <b>un renglón por cada culto</b> con «Agregar culto»: fecha, tipo (domingo o entre semana), adultos, niños, diezmos y ofrendas. Debajo de cada valor ves el monto escrito en pesos para evitar errores de ceros.",
            "La <b>ofrenda especial dominical</b> se escribe aparte, al final de esta sección.",
        ],
        "pastor-sec-services",
        "Sección de cultos.",
        [("Consejo", "Con «+ Comprobante» adjuntas la foto o el PDF de cada culto. Guarda el informe antes de adjuntar.")],
    ),
    (
        "Donantes",
        [
            "Anota quién diezmó: <b>nombre, cédula y valor</b>. La suma de los donantes debe ser igual a los diezmos de los cultos; el sistema te lo dice con un cuadro verde («coinciden») o rojo.",
            "Si la persona ya está en tu <b>Directorio</b>, al escribir su nombre la cédula se completa sola.",
            "«Ofrendas varias» debe ser igual a las ofrendas del mes (incluida la especial dominical).",
        ],
        "pastor-sec-donors",
        "Donantes y ofrendas varias.",
        [("Importante", "Los datos personales se tratan según la Ley 1581 de 2012: solo los ven el pastor de la iglesia y el pastor zonal de la zona.")],
    ),
    (
        "Gastos",
        [
            "Registra cada gasto con su concepto y valor, y adjunta el comprobante con «+ Comprobante» (fotos o PDF de hasta 4 MB, máximo 5 por renglón; las fotos grandes se reducen solas). Al final revisa el <b>balance del mes anterior</b>: si no coincide con el cierre de ese mes, el sistema lo avisa y ofrece usar el valor correcto. Sin internet, lo que escribas queda en el equipo; al volver la conexión, abre el informe y guárdalo.",
            "Si el pastor zonal creó rubros especiales (por ejemplo un fondo solidario), aparecen como renglones ya preparados, marcados «Rubro de la zona»: escribe solo el valor (puede ser cero), no se pueden renombrar ni quitar.",
        ],
        "pastor-sec-expenses",
        "Gastos del mes.",
        [],
    ),
    (
        "Resumen",
        [
            "Los totales, el balance en caja y los <b>dineros a enviar</b> (porcentaje del Distrito, Fondo E. Finca y demás) se calculan solos cuando guardas. No escribas nada aquí: solo revísalo.",
        ],
        "pastor-sec-summary",
        "Resumen calculado.",
        [],
    ),
    (
        "Guardar y enviar",
        [
            "Al final están los botones: <b>Guardar</b>, <b>Enviar al pastor zonal</b> y las descargas en <b>Excel</b> y <b>PDF</b> (con el mismo formato de la plantilla oficial).",
            "Guarda cuantas veces quieras. Cuando todo cuadre, pulsa «Enviar al pastor zonal». Para poder enviar necesitas al menos un culto, que los donantes sumen los diezmos y que las ofrendas varias coincidan.",
            "Si te equivocas después de enviar: si aún no lo han recibido, corrige y se refleja solo; si ya lo recibieron, corrige y pulsa <b>«Enviar actualización»</b>.",
        ],
        "pastor-actions",
        "Botones de guardar, enviar y descargar.",
        [("Consejo", "El indicador «Todo guardado» / «Cambios sin guardar» junto a los botones te dice si falta guardar.")],
    ),
    (
        "Si se cae el internet",
        [
            "Si el informe ya estaba abierto, <b>sigue escribiendo</b>: lo que escribes queda guardado en el equipo y se envía solo cuando vuelve la conexión. Arriba verás una franja amarilla «Sin conexión».",
            "También puedes <b>abrir de nuevo</b> los informes y la lista que viste antes: se muestra la última copia guardada en el equipo, con su fecha.",
            "Lo que necesita internet: crear un informe nuevo, enviarlo al pastor zonal y descargar el Excel o PDF.",
        ],
        None,
        None,
        [("Importante", "No cierres sesión mientras tengas cambios sin subir: el sistema te avisa, porque esos cambios se borrarían del equipo.")],
    ),
    (
        "Si el pastor zonal te devuelve el informe",
        [
            "Te llega un aviso en la campana (arriba) y el informe queda en estado <b>«Con observaciones»</b>. Ábrelo: arriba aparecen las observaciones del pastor zonal.",
            "Corrige lo que pide, pulsa <b>«Ya la atendí»</b> en cada observación y vuelve a enviar el informe.",
        ],
        None,
        None,
        [],
    ),
    (
        "Meses anteriores, Accesos y Directorio",
        [
            "• <b>Meses anteriores:</b> para meses previos al sistema. Escribes solo los totales (diezmos, ofrendas y gastos) de cada mes y los guardas.",
            "• <b>Accesos:</b> si llegaste hace poco a la iglesia y no ves informes anteriores, aquí eliges el mes y pides autorización al pastor zonal.",
            "• <b>Directorio:</b> las personas que diezman en tu iglesia (nombre, cédula, dirección). Las ve tu iglesia y, solo para consulta, el pastor zonal. Puedes agregar, editar, activar o desactivar personas, suprimir sus datos si te lo piden (los informes ya hechos conservan lo que dicen) y descargar la lista en Excel.",
        ],
        "pastor-directory",
        "Directorio de la iglesia.",
        [],
    ),
    HELP,
    (
        "Si algo no funciona",
        [
            "• <b>«No me deja enviar»:</b> revisa que haya al menos un culto y que donantes y ofrendas coincidan (la tarjeta amarilla del inicio te lo dice).",
            "• <b>«Hay una versión nueva»:</b> pulsa «Actualizar»; lo que estés escribiendo queda guardado en tu equipo.",
            "• <b>«Mi sesión se cerró»:</b> entraste en otro equipo, o pasaron 12 horas. Vuelve a ingresar.",
            "• <b>«La cuenta está bloqueada»:</b> espera 15 minutos o pide al administrador que la desbloquee.",
            "• <b>«No llega el correo»:</b> revisa Spam y marca «No es spam».",
            "• <b>Otra cosa:</b> escribe al correo de soporte del Distrito: iccdistritonororientesoporte@gmail.com",
        ],
        None,
        None,
        [],
    ),
]

ZONAL = [
    ENTER,
    (
        "Preparar tu zona (la primera vez)",
        [
            "En <b>Administración > Iglesias</b> creas cada iglesia con «Nueva iglesia» y le <b>invitas a su pastor</b> con «Invitar pastor»: recibirá un correo para crear su contraseña. Cada iglesia tiene botones para <b>Editar</b>, <b>Cambiar pastor</b> y <b>Desactivar</b>. También puedes cambiar el nombre de la zona.",
        ],
        "zonal-churches",
        "Administración: iglesias de tu zona.",
        [],
    ),
    (
        "Pastores",
        [
            "La pestaña <b>Pastores</b> lista a los pastores de tu zona con su iglesia y teléfono. Puedes buscar, editar sus datos, desactivar o reactivar cuentas (activa «Ver desactivados» para encontrarlas) y reenviar invitaciones que no llegaron.",
        ],
        "zonal-pastors",
        "Pastores de la zona.",
        [("Consejo", "Si un pastor no recibió su invitación, pídele que revise Spam y luego reenvíala desde aquí.")],
    ),
    (
        "Parámetros",
        [
            "En <b>Parámetros</b> ves los valores que usa el sistema para calcular los dineros a enviar: <b>Porcentaje Distrito (10 %)</b>, <b>Fondo E. Finca (1 %)</b> y el <b>día límite (5)</b>. Aparecen como «Valor inicial del sistema».",
            "Para cambiar uno, pulsa <b>«Cambiar»</b>: el formulario de abajo se llena con el valor actual; ajusta el valor y elige <b>desde qué mes</b> aplica. Los meses anteriores no se modifican. Puedes aplicarlo a toda la zona o a una iglesia.",
            "Abajo están los <b>rubros de gastos</b> (por ejemplo, un fondo solidario): con «Nuevo rubro» agregas un gasto que debe salir en los informes de toda la zona o de algunas iglesias.",
        ],
        "zonal-parameters",
        "Parámetros de la zona.",
        [("Importante", "Revisa los parámetros antes del primer informe del año. Un cambio de porcentaje no se puede aplicar hacia atrás sobre meses ya recibidos.")],
    ),
    (
        "Mi zona: recibir o devolver informes",
        [
            "Aquí revisas lo que envían los pastores. Elige el <b>mes</b>: ves cada iglesia con su estado, los días de retraso y los botones de acción.",
            "• <b>Marcar como recibido:</b> da por bueno el informe y lo suma al consolidado. Solo después de recibirlo puedes abrirlo.",
            "• <b>Devolver:</b> lo regresas al pastor con tus observaciones para que lo corrija y lo envíe de nuevo.",
            "El <b>Consolidado de la zona</b> suma solo los informes que ya recibiste.",
        ],
        "zonal-overview",
        "Estado de las iglesias de la zona en el mes.",
        [("Consejo", "El sistema envía recordatorios automáticos a los pastores que no han entregado; tú no tienes que escribirles.")],
    ),
    (
        "Tablero y descargas",
        [
            "El <b>Tablero</b> compara meses e iglesias (diezmos, ofrendas, retrasos). Desde allí descargas el <b>consolidado de la zona en Excel o PDF</b>.",
        ],
        "zonal-dashboard",
        "Tablero de la zona.",
        [],
    ),
    (
        "Directorio y Accesos",
        [
            "• <b>Directorio:</b> puedes consultar, <b>solo en lectura</b>, las personas de cada iglesia de tu zona (elige la iglesia arriba) y descargar la lista en Excel. Agregar o editar personas lo hace el pastor de cada iglesia.",
            "• <b>Accesos:</b> cuando un pastor nuevo pide ver informes anteriores, aquí ves quién lo pide y lo apruebas o rechazas. En los comprobantes de un informe, «Conservar» evita que pasen al archivo (por ejemplo durante una revisión).",
        ],
        "zonal-directory",
        "Directorio de una iglesia (solo lectura).",
        [],
    ),
    (
        "Google Drive y seguridad",
        [
            "La conexión con <b>Google Drive</b> (archivo de comprobantes y respaldos) y el <b>código por correo</b> al ingresar los configura el <b>administrador</b>; tú solo ves el estado en Parámetros. Si dice «sin configurar», pídeselo.",
        ],
        None,
        None,
        [],
    ),
    HELP,
    (
        "Si algo no funciona",
        [
            "• <b>No puedo abrir un informe enviado:</b> primero pulsa «Marcar como recibido» en «Mi zona».",
            "• <b>Un pastor no puede entrar:</b> revisa en «Pastores» que su cuenta esté activa; si está bloqueada, espera 15 minutos o pide al administrador que la desbloquee.",
            "• <b>Otra cosa:</b> escribe al correo de soporte del Distrito: iccdistritonororientesoporte@gmail.com",
        ],
        None,
        None,
        [],
    ),
]

ADMIN = [
    ENTER,
    (
        "Qué hace el administrador",
        [
            "Preparas las <b>zonas</b> y sus pastores zonales, ayudas con las <b>cuentas</b> y vigilas que el sistema funcione. <b>No ves informes ni directorios</b>: esos datos son solo de los pastores y del pastor zonal.",
        ],
        None,
        None,
        [],
    ),
    (
        "Zonas",
        [
            "En <b>Administración > Zonas</b> creas cada zona con «Nueva zona» e invitas a su pastor zonal con «Invitar pastor zonal» (recibe un correo para crear su contraseña). Cada zona tiene botones para <b>Cambiar nombre</b>, <b>Google Drive</b>, <b>Cambiar pastor zonal</b>, <b>Terminar periodo</b> y <b>Desactivar</b>.",
        ],
        "admin-zones",
        "Zonas y sus pastores zonales.",
        [],
    ),
    (
        "Cuentas",
        [
            "La pestaña <b>Cuentas</b> te sirve para ayudar a cualquier usuario: <b>desbloquear</b> una cuenta bloqueada, <b>reenviar invitaciones</b>, <b>editar datos</b> y <b>desactivar o reactivar</b> cuentas. Puedes filtrar por rol.",
        ],
        "admin-accounts",
        "Cuentas de usuarios.",
        [],
    ),
    (
        "Conectar Google Drive de una zona",
        [
            "El botón <b>Google Drive</b> de cada zona conecta la carpeta donde se archivan los comprobantes antiguos. El formulario pide el <b>token de Google</b> y el <b>ID de la carpeta</b>; los pasos para obtenerlos están en la guía de despliegue del proyecto, sección «Google Drive archive».",
        ],
        None,
        None,
        [("Importante", "El token es como una contraseña: pégalo solo en este formulario. No lo envíes por WhatsApp ni por correo.")],
    ),
    (
        "Imágenes del ingreso",
        [
            "La pestaña <b>Imágenes del ingreso</b> cambia el fondo y la galería de la pantalla de inicio de sesión (hasta 12 imágenes; se muestran 4 que van rotando). Acepta JPG, PNG o WebP y se ajustan solas de tamaño.",
        ],
        None,
        None,
        [],
    ),
    (
        "Seguridad: código por correo",
        [
            "Aquí decides <b>a quién se le pide un código de 6 dígitos</b> por correo después de la contraseña: administrador, pastores zonales y/o pastores de iglesia. No necesitan instalar nada.",
        ],
        "admin-security",
        "Código por correo según el rol.",
        [("Importante", "Si el correo del sistema deja de funcionar y nadie puede entrar, quien administra el servidor puede apagar esta exigencia con el comando <b>python -m app.cli two-factor-off</b>.")],
    ),
    (
        "Estado del sistema",
        [
            "Muestra si funcionan la <b>base de datos</b>, el <b>correo</b>, los <b>archivos</b> (comprobantes y fotos), la <b>clave de seguridad</b> y la <b>copia de seguridad</b>. «Bien» es verde; «Revisar» es rojo y dice qué falta.",
            "Con «Enviarme un correo de prueba» confirmas que los correos están saliendo. La copia de seguridad se hace sola una vez al día; si pasan 2 días sin copia, se pone en rojo.",
        ],
        "admin-system",
        "Ejemplo: aquí el correo y los archivos aparecían sin configurar.",
        [("Consejo", "Revisa esta pantalla cada semana. Guarda la clave de las copias de seguridad en un lugar seguro y distinto al servidor.")],
    ),
    (
        "Actividad",
        [
            "Es el registro de lo que pasa en el sistema (ingresos, invitaciones, cambios de seguridad, copias). Úsalo para entender qué ocurrió cuando alguien reporta un problema.",
        ],
        "admin-activity",
        "Registro de actividad.",
        [],
    ),
    HELP,
]

build("Manual-Pastor-de-Iglesia.pdf", "Manual del pastor de iglesia", "Cómo entregar el informe mensual paso a paso", "Para el pastor o encargado de cada iglesia del Distrito Nororiente. Se lee en unos 15 minutos y se consulta cuando haga falta.", PASTOR)
build("Manual-Pastor-Zonal.pdf", "Manual del pastor zonal", "Preparar la zona, recibir informes y entender el consolidado", "Para el pastor zonal: administra las iglesias y pastores de su zona y revisa lo que envían.", ZONAL)
build("Manual-Administrador.pdf", "Manual del administrador", "Zonas, cuentas, seguridad y estado del sistema", "Para quien da soporte al sistema: prepara las zonas, ayuda con las cuentas y vigila que todo funcione.", ADMIN)
