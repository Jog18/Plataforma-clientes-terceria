# Historial de versiones

Cada versión se publica sola en Render al mezclarse a `main`. Las versiones
con número tienen etiqueta en GitHub (pestaña *Tags*).

## Sin versión todavía

- Fase 5 (Ficosa), paso F: README con las reglas de negocio de Ficosa y Arnés,
  cómo agregar usuarios de cliente y el Secret File `usuarios.json` en Render.
- Fase 5 (Ficosa), paso E: Descargar Excel también en Ficosa y Arnés, con el
  mismo formato estándar de HBPO (hoja de datos + Resumen). SERIAL = PKN;
  SCRAP = contenedores NOK; en Arnés las columnas de defecto son "RETRABAJO
  <lado>" y SCRAP queda en 0. Máximo 10,000 registros por archivo (si el rango
  es más grande, el diálogo lo explica).
- Fase 5 (Ficosa), paso D: el tablero muestra Ficosa. El administrador elige
  el cliente arriba del tablero; Ficosa tiene dos vistas, **Ficosa** (por
  contenedor: OK, NOK, % NOK, pareto de defectos, top de partes) y **Arnés**
  (retrabajo, retrabajo por lado y comentarios más frecuentes). Cada usuario de
  cliente ve solo lo suyo. El navegador recuerda la última vista elegida. El
  Excel de Ficosa llega en el paso E (por ahora el botón no aparece ahí).
- Fase 5 (Ficosa), paso C: usuarios por cliente en un archivo secreto
  `usuarios.json` (en Render, Secret File). Cada usuario ve solo sus clientes;
  el administrador de siempre (variables de entorno) sigue viendo todo.
  `crear_hash.py --usuario ficosa --cliente ficosa` genera la entrada.
- Fase 5 (Ficosa), paso B: la API elige cliente y vista con
  `?cliente=ficosa&vista=arnes`; sin parámetros sigue entregando HBPO. Nueva
  ruta `/api/clientes`. El servidor responde 403 si un usuario pide un cliente
  que no le toca. Las respuestas grandes van comprimidas (GZip).
- Fase 5 (Ficosa), paso A: el backend ya sabe limpiar las pestañas "Ficosa" y
  "Arnes" del Sheet de Ficosa (`servicios/ficosa.py`). Todavía no se ve en el
  tablero. Script `backend/scripts/probar_ficosa.py` para revisarlo contra la
  hoja real.
- Excel: el título de la gráfica de barras ya no tapa los números del eje.
- Excel: nueva hoja "Resumen" después de la de datos, con KPIs, tabla OK/Scrap,
  tabla de defectos, gráfica de dona y gráfica de barras. Todo con fórmulas
  ligadas a la fila Total.
- Diálogo de Excel: si el tablero está filtrado por mes o por año, propone ese
  rango completo en modo "Rango de días".
- "LAZER" (como lo escribe la app de captura) ahora se muestra como "LÁSER" en
  defectos, filtros, gráficas, tablas, reporte y Excel. "LASER" sin acento
  también se unifica, para que cuenten como un solo defecto.
- Diálogo de Excel: si hay un día elegido en el tablero, lo propone en automático.
- Diálogo de Excel: con "Un solo día" solo aparece el campo Día; con "Rango
  de días" aparecen Desde y Hasta.
- La descarga ahora es un Excel (.xlsx) con el formato del equipo: encabezados
  de colores, una columna por defecto, %SCRAP, piezas OK y fila Total. FECHA DE
  PRODUCCION es la fecha de producción del lote. Reemplaza al CSV.
- El día del tablero cierra a las 6:00 en lugar de medianoche: el 3er turno
  cuenta completo para el día en que empieza. Filtros, KPIs, tendencias, CSV y
  reporte usan el día de producción; el CSV agrega la columna DIA PRODUCCION.

## v1.0.0 (2026-10-06): primera versión publicada

- Fase 4: dashboard en línea en https://plataforma-qsb.onrender.com (Render,
  plan gratis, HTTPS). Configuración en `render.yaml`; las pruebas corren en
  GitHub y Render solo publica si pasan (#10).
- Logo QSB en la pantalla de inicio de sesión (#11, #12).

## Fase 3 (2026-10-02): inicio de sesión y dashboard en vivo

- Plan de seguridad (#3) y base de seguridad: configuración por variables,
  cabeceras HTTP, `crear_hash.py` (#4).
- Login de administrador: cookie firmada de 8 h, bloqueo tras 5 intentos (#5).
- Pantalla de inicio de sesión (#6).
- Dashboard con datos reales de HBPO; la tarjeta "Retrabajo por tipo" se
  cambió por la tendencia diaria (#7).
- Corrección: las horas como 8:21 se ordenaban como texto (#8).
- Botón Actualizar que fuerza una lectura nueva de la hoja (#9).

## Fase 2 (2026-09-30): backend FastAPI

- `/api/datos` y `/api/salud`, limpieza de registros, reglas de negocio HBPO
  y estandarización de números de parte; reorganización del repositorio (#2).

## Fase 1 (2026-09-30): acceso a Google Sheets

- Cuenta de servicio de solo lectura y `probar_conexion.py` (#1).
