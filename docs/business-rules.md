# Reglas de negocio

Documento de dominio (en español, para el cliente). Lo marcado como **[por confirmar]** está
abierto en [`client-questionnaire.md`](client-questionnaire.md) y debe permanecer configurable.

## Alcance

- Sistema de reportes mensuales de las iglesias de la **zona sur** del Distrito Nororiente de la
  Iglesia Cristiana Cuadrangular de Colombia (~25 iglesias, pueden ser más).
- Diseñado para escalar a otras zonas y al distrito.
- Un reporte corresponde a **una iglesia y un mes**.

## Roles

| Rol | Qué puede hacer |
| --- | --- |
| Administrador (superadministrador) | Crea zonas, iglesias y cuentas de pastor zonal. Es transferible; probablemente del distrito. |
| Pastor zonal | Ve solo las iglesias de su zona, parametriza, revisa reportes y devuelve observaciones. **No modifica reportes.** |
| Pastor | Titular de una iglesia (uno por iglesia) o encargado de una iglesia vacante. |

- Si una iglesia queda sin pastor, el zonal se asigna a sí mismo o designa un encargado. Si el zonal
  presenta el reporte, se revisa a sí mismo y el sistema lo marca como tal.
- Un pastor puede pasar a una iglesia de otra zona; cambia su zonal. Los reportes pertenecen a la
  iglesia, no al pastor.
- Periodo del zonal: ~3 años con reelección de 3 (depende del estatuto). Se guardan fechas, no se
  codifica la regla. Al cambiar de zonal se crea una cuenta nueva y la anterior se desactiva.

## Flujo del reporte

`Borrador → Enviado → Recibido`, con `Devuelto` (observaciones del zonal).

- El zonal ve los enviados como listado y solo abre un reporte cuando lo marca como **recibido**.
- Puede devolver con observaciones, también sobre documentos adjuntos. El reporte devuelto vuelve a
  quedar editable.
- Si el pastor modifica un reporte ya recibido, debe **reenviarlo** y el zonal recibe aviso. Si aún
  no estaba recibido, la actualización se refleja sola.
- Todo cambio queda en el historial.
- Fecha límite parametrizable (ideal: antes del día 5 del mes siguiente). El retraso se muestra con
  marca visible y conteo de días; no bloquea el envío.

## Contenido del reporte

Cara 1: datos de la iglesia, miembros y movimientos (convertidos, reintegrados, bautizados,
defunciones…), asistencia por fecha (adultos, niños, diezmos, ofrendas), ofrenda especial dominical,
promedios, gastos y balance. "Dineros a enviar": distrito, finca, ofrenda misionera, seguridad
social del pastor, reserva de prestaciones, otros.

### Cálculos

- Entradas = diezmos + ofrendas. **Balance en caja** = balance anterior + entradas − gastos.
- El balance de un mes pasa solo como balance anterior del siguiente (el primero se digita a mano).
- Porcentaje al distrito y a finca: del ejemplo oficial se deduce 10 % y 1 % de las entradas con
  redondeo hacia abajo (a miles y a centenas). **[por confirmar]** Por eso son parámetros con
  vigencia por fecha y redondeo configurable.
- Total de miembros: calculado por el sistema. **[por confirmar la fórmula]**

### Validaciones

- Los donantes con nombre deben sumar los diezmos; "Varios" corresponde a las ofrendas. Si no
  cuadra, el sistema advierte y no permite enviar. **[por confirmar si aplica solo a diezmos]**

## Parametrización

- Los parámetros (porcentajes, fecha límite, rubros) los edita el zonal, tienen **vigencia por
  fecha** (el reporte de febrero conserva lo vigente en febrero) y admiten **excepción por iglesia**.
- Rubros: el pastor escribe sus gastos libremente; el zonal puede agregar rubros permanentes, por un
  mes o por n meses, para todas las iglesias o algunas, como porcentaje o monto libre, marcando si
  "se envía".

## Datos personales

- Cada iglesia es independiente: **no hay tabla global de personas**. Una persona puede diezmar en
  dos iglesias y ninguna ve la otra.
- El directorio pertenece a la iglesia. El zonal ve solo a quienes diezmaron ese mes.
- Pastor nuevo: ve directorio y rubros (sueldo sin valor) pero no reportes anteriores ni precarga del
  mes anterior; puede solicitar al zonal ver uno o dos reportes previos.
- Aviso en pantalla sobre datos sensibles y Ley 1581 de 2012. La autorización de los diezmadores se
  gestiona fuera del sistema.

## Comprobantes

Foto o PDF ligados a un ingreso o egreso. El pastor puede eliminar un archivo equivocado y se borra
de inmediato (queda constancia en el historial). Archivo a largo plazo en Google Drive por zona
(pendiente). Plazo de retención **[por confirmar]**.
