# Plataforma Clientes Tercería

Dashboard de calidad en tiempo real para clientes de inspección de tercería.
Hoy muestra **HBPO** y **Ficosa** (con sus vistas Ficosa y Arnés), leyendo en
vivo (solo lectura) la hoja de Google Sheets que llena la app de captura de
cada cliente. La información de cada cliente está separada: cada usuario de
cliente ve solo lo suyo y el administrador elige el cliente arriba del tablero.

## Estado

| Fase | Qué | Estado |
|---|---|---|
| 1 | Acceso a Google Sheets con cuenta de servicio | Listo |
| 2 | Backend FastAPI (`/api/datos`) | Listo |
| 3 | Inicio de sesión (admin), seguridad y dashboard que consume `/api/datos` | Listo |
| 4 | Despliegue en Render: https://plataforma-qsb.onrender.com | Listo |
| 5 | Segundo cliente, Ficosa (vistas Ficosa y Arnés, usuarios por cliente, Excel) | Listo |

El detalle de cada fase y de la seguridad está en `docs/plan-preliminar.md`;
el despliegue en `docs/fase4-render.md`. Qué cambió en cada versión: `CHANGELOG.md`.

Futuro: base de datos con pantalla para administrar usuarios, registro de
entradas e histórico de Grammer. La estructura del backend ya deja el lugar
para cada uno.

## Estructura

```
backend/
  app/
    main.py            crea la app, registra routers, sirve /frontend
    config.py          configuración por variables de entorno / .env
    clientes.py        catálogo de clientes y sus vistas (HBPO; Ficosa: Ficosa y Arnés)
    dependencias.py    Depends: usuario con sesión, cliente permitido, fuente
    usuarios.py        usuarios: admin del .env + usuarios de cliente de usuarios.json
    esquemas.py        modelos Pydantic (login, usuario)
    seguridad/
      contrasenas.py   hash y verificación Argon2id
      sesiones.py      cookie de sesión firmada
      intentos.py      límite de intentos fallidos de login
      cabeceras.py     cabeceras HTTP de seguridad (CSP, HSTS, no-store...)
    routers/
      auth.py          POST /api/login, POST /api/logout, GET /api/yo
      datos.py         GET /api/salud (pública); con sesión: /api/clientes, /api/datos, /api/excel
    fuentes/gsheets.py lectura de Google Sheets con caché
    servicios/
      inspeccion.py    limpieza de registros y reglas de negocio HBPO
      partes.py        estandarización de números de parte
      ficosa.py        limpieza y reglas de negocio de Ficosa y Arnés
      excel.py         descarga en Excel (formato estándar para todos los clientes)
  scripts/
    probar_conexion.py prueba rápida de acceso a la hoja
    probar_ficosa.py   totales de Ficosa y Arnés leídos de la hoja real
    servidor_demo.py   dashboard con datos inventados, sin llave de Google
    crear_hash.py      genera el hash del admin, la SECRET_KEY y entradas de usuarios.json
  tests/               pruebas automáticas (pytest backend/tests)
  credenciales.json    llave del robot (NO se sube, está en .gitignore)
  usuarios.json        usuarios de cliente con su hash (NO se sube, está en .gitignore)
  usuarios.ejemplo.json  plantilla de usuarios.json (sin contraseñas reales)
frontend/
  index.html           dashboard (KPIs, pareto, tendencias, turnos, partes, detalle)
  login.html           pantalla de inicio de sesión
  css/base.css         colores y componentes compartidos (del dashboard original)
  css/dashboard.css, css/login.css
  img/logo-qsb.jpg     logo de la pantalla de inicio de sesión
  js/dashboard.js      pide /api/datos y calcula todo en el navegador (sin innerHTML)
  js/login.js          envía el login a /api/login y pasa al dashboard
docs/
  plan-preliminar.md   plan por fases y diseño de la seguridad
  fase4-render.md      por qué Render y cómo se publicó
  referencia/dashboard-original-grammer.html   dashboard original con datos fijos
CHANGELOG.md           historial de versiones
requirements.txt
requirements-dev.txt   lo de arriba más pytest, para correr las pruebas
.env.ejemplo
.python-version        versión de Python (3.13), la usan Render y GitHub
render.yaml            configuración del servicio en Render
.github/workflows/pruebas.yml   corre las pruebas en cada PR y en main
```

## Correr en local (Git Bash)

```bash
python -m venv venv            # solo la primera vez
source venv/Scripts/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --app-dir backend
```

- http://127.0.0.1:8000/: pantalla de inicio de sesión (usuario y contraseña
  del `.env`); después, el dashboard.
- http://127.0.0.1:8000/api/salud: el servidor está vivo.
- http://127.0.0.1:8000/docs: documentación interactiva.
- http://127.0.0.1:8000/api/clientes: clientes y vistas que puede ver el usuario.
- http://127.0.0.1:8000/api/datos: registros limpios de la hoja (necesita sesión).
  Sin parámetros entrega HBPO; `?cliente=ficosa` y `?cliente=ficosa&vista=arnes`
  entregan Ficosa. Si el usuario pide un cliente que no le toca, responde 403.
  Con `?refrescar=1` (lo usa el botón Actualizar) se lee la hoja de nuevo en
  vez de usar la copia de 5 min, con un mínimo de `REFRESCO_MINIMO_SEGUNDOS`
  (10 por defecto) entre lecturas para no agotar la cuota de Google.

Requiere la llave en `backend/credenciales.json` y que la hoja esté compartida
como Lector con el correo de la cuenta de servicio.

## Reglas de negocio HBPO

- Scrap = PIEZAS NOK
- Retrabajo = PIEZAS INSP. (todo lo inspeccionado es pieza retrabajada)
- OK = PIEZAS INSP. − PIEZAS NOK
- El ID de inspección es texto hexadecimal (`e21c0dc4`); nunca se convierte a número.
- Números de parte: mayúsculas sin espacios, sin `P` inicial, `8` al inicio si
  empieza con `MB`/`MC`, y se corta después de `BCS`. Excepciones en
  `CORRECCIONES` de `servicios/partes.py`.
- Día de producción: de 6:00 a 5:59 del día siguiente. Turnos: 1ro 6:00–14:00,
  2do 14:00–21:00, 3ro 21:30–6:00. Lo capturado antes de las 6:00 cuenta para el
  día anterior, así el 3er turno queda completo en el día en que empieza. El
  tablero agrupa y filtra por este día (`dia_produccion`); las tablas muestran la
  fecha y hora reales de captura.
- Descarga en Excel (`/api/excel`, `servicios/excel.py`): formato del equipo con
  encabezados de colores, filtros, una columna por defecto y fila Total. Se eligen
  los registros por día del tablero; las columnas FECHA y HORA son de captura y
  FECHA DE PRODUCCION es la fecha en que se produjo el lote, tal como viene en la
  hoja.

## Reglas de negocio Ficosa

El Sheet de Ficosa (`FICOSA_SHEET_ID`) se lee con la misma llave del robot.
Ahí cada fila es un escaneo, así que los conteos salen de contar filas
(`servicios/ficosa.py`).

- **Vista Ficosa** (pestaña "Ficosa"): cada fila es un contenedor
  (`UNIDADES_POR_FILA`, por si después se cuenta por pieza). STATUS vacío u
  `OK` = OK; `NOK` = NOK (en pantalla se llama NOK). % NOK = NOK ÷
  inspeccionados.
- ISSUE es el defecto: mayúsculas, correcciones en `CORRECCIONES_DEFECTO`
  (`PIEL NARANJA` → `PIEL DE NARANJA`, `RAYON` → `RAYÓN`...); si trae varios
  separados por coma, cuenta uno para cada defecto.
- Número de parte: mayúsculas sin espacios; si viene vacío se toma del SCAN QR
  (entre el 3er y 4to `_`); si tampoco, `SIN PARTE`. Excepciones en
  `CORRECCIONES_PARTE`. Las partes sin letra (`8MB8574109B9`) se dejan como
  número aparte.
- **Vista Arnés** (pestaña "Arnes"): cada fila es un arnés. STATUS vacío = OK;
  `OK RETRABAJO` = se retrabajó y quedó bien. La hora viene en 12 h
  (`6:47:43 a.m.`) y se pasa a 24 h. La causa viene en COMENTARIOS.
- Turnos y día de producción igual que HBPO (`1°` se muestra como `1ro`). Si la
  HORA viene vacía, el registro cuenta para la FECHA tal como viene.
- Excel: el mismo formato estándar de HBPO. SERIAL = PKN; SCRAP = contenedores
  NOK; en Arnés las columnas de defecto son `RETRABAJO <lado>` y SCRAP queda en
  0. Máximo `EXCEL_MAX_FILAS` (10,000) registros por archivo para no agotar la
  memoria de Render.
- La pestaña "Export" es control de la app y se ignora.

## Usuarios por cliente

- El administrador sale de `ADMIN_USUARIO` y `ADMIN_HASH` (variables de
  entorno) y ve todos los clientes con un selector.
- Los usuarios de cliente viven en el archivo `usuarios.json` (ruta en
  `USUARIOS_ARCHIVO`; en local `backend/usuarios.json`, en Render el Secret
  File `/etc/secrets/usuarios.json`). Cada uno solo ve sus clientes; la
  separación la hace el servidor (403), no la pantalla.
- Para agregar un usuario:
  `python backend/scripts/crear_hash.py --usuario ficosa --cliente ficosa`
  pide la contraseña e imprime una línea JSON. Esa línea va completa dentro de
  `{"usuarios": [ ... ]}` (ver `backend/usuarios.ejemplo.json`; varias entradas
  se separan con coma). El servidor relee el archivo cuando cambia; en Render,
  al guardar el Secret File el servicio se vuelve a publicar.

## Pruebas

```bash
pip install -r requirements-dev.txt
pytest backend/tests
```

## Configuración

Todo tiene valor por defecto. Para cambiar algo, copia `.env.ejemplo` como `.env`.
En Render, la llave será un *Secret File* y su ruta va en `CREDENCIALES`.

### Seguridad

- `ENTORNO=produccion` (en Render) apaga `/docs`, activa HSTS y exige
  `SECRET_KEY`, `ADMIN_USUARIO` y `ADMIN_HASH`; si falta alguno, el servidor
  no arranca. En desarrollo todo es opcional.
- `python backend/scripts/crear_hash.py` genera el hash Argon2id del admin;
  `--secret-key` genera la llave de las cookies. La contraseña nunca se escribe
  en un archivo.
- Todas las respuestas llevan cabeceras de seguridad y `/api/*` no se guarda
  en caché del navegador.
- Login: sesión en cookie firmada (HttpOnly, SameSite=Strict, Secure en
  producción) que dura `SESION_HORAS`. Tras `INTENTOS_MAXIMOS` fallos por IP
  o por usuario, el login se bloquea `BLOQUEO_MINUTOS`. Cambiar la contraseña
  del admin o la `SECRET_KEY` cierra todas las sesiones.
- Detalle en `docs/plan-preliminar.md`, sección 5.

## Publicar en Render (Fase 4)

El servicio se describe en `render.yaml`. Render publica solo desde `main` y
únicamente cuando las pruebas de GitHub pasan.

1. Genera secretos nuevos en tu máquina (no reutilices los del `.env`):
   `python backend/scripts/crear_hash.py --secret-key` y
   `python backend/scripts/crear_hash.py` (hash de la contraseña del admin).
2. En render.com (cuenta personal), *New → Blueprint*, elige este
   repositorio. Render pide `SECRET_KEY`, `ADMIN_USUARIO` y `ADMIN_HASH`
   (el hash se pega sin comillas).
3. En el servicio, *Environment → Secret Files*, sube la llave del robot con
   el nombre `credenciales.json` (queda en `/etc/secrets/credenciales.json`).
   Para los usuarios de cliente, agrega otro Secret File `usuarios.json` con el
   contenido de tu `backend/usuarios.json` (`USUARIOS_ARCHIVO` ya viene en
   `render.yaml`; si no aparece en *Environment*, agrégala con el valor
   `/etc/secrets/usuarios.json`).
4. Revisa `https://<servicio>.onrender.com/api/salud` y entra con el login.

Plan gratuito: el servicio se duerme tras 15 min sin visitas y la siguiente
visita tarda unos 30 a 60 s en despertar. Para evitarlo, cambiar a *Starter*.

## Versiones y cómo regresar a una anterior

Cada cambio entra a `main` por un PR, y `main` es lo que Render publica. Así
nada se pierde: cada versión queda guardada en GitHub. Las versiones
importantes llevan etiqueta (`v1.0.0`, `v1.1.0`, ...) y se anotan en
`CHANGELOG.md`.

Para regresar, de lo más rápido a lo más permanente:

1. **Render, botón Rollback** (segundos): en el servicio, *Events* o
   *Deploys*, elige un despliegue anterior y pulsa *Rollback*. El sitio
   vuelve a esa versión de inmediato, pero el código en GitHub no cambia;
   además, Render desactiva la publicación automática hasta que la vuelvas a
   encender.
2. **GitHub, botón Revert del PR** (minutos): abre el PR que causó el
   problema y pulsa *Revert*. GitHub crea un PR que deshace ese cambio; al
   mezclarlo, Render publica la versión corregida. Es la forma recomendada
   porque el historial queda claro.
3. **Ver o descargar una versión etiquetada**: en GitHub, *Tags*, o en Git
   Bash `git checkout v1.0.0` para verla en tu máquina (y `git checkout main`
   para volver).
