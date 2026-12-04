# DomiPedidosX · Sprint 4 de Emanuel

Entrega preparada el **3 de diciembre de 2026**. Base: rama `emmanuel/sprint-3`, commit **`4ca1308ca9f3b999e10d30a5ac3acf5778e058c5`**. El proyecto completo conserva el trabajo de esa rama y añade las cinco historias asignadas a Emanuel. No se publicó ningún cambio en GitHub.

## 1. Qué incluye

| Historia | Implementación | Comprobación del criterio funcional |
| --- | --- | --- |
| HU-D6 · Interfaz de seguimiento para el cliente | Línea de tiempo, horas registradas, etapa actual, contador de ETA, avisos de desconexión, reconexión automática y actualización periódica de respaldo. | Los eventos cambian la etapa; el contador utiliza la hora del servidor; al recuperar conexión se carga el estado vigente. Entregado y Cancelado terminan el seguimiento. |
| HU-F1 · Indicadores clave del dashboard | Cuatro tarjetas: pedidos, ventas, tiempo promedio y cancelaciones. Fecha y sede seleccionables. | Cálculos del servidor sobre pedidos reales de la jornada, con importes históricos y tratamiento explícito de tiempos ausentes. |
| HU-F2 · Ocupación de cocina por sede | Selector de sede, porcentaje, barra, pendientes, preparando y capacidad configurada. | El porcentaje cambia con la sede; solo cuentan los estados Pendiente y Preparando. |
| HU-F3 · Búsqueda avanzada de pedidos | Filtros combinables de fechas, sede, estado, repartidor y zona; número de pedido adicional, paginación y detalle. | El servidor aplica todos los filtros simultáneamente y rechaza combinaciones inválidas. |
| HU-F4 · Búsqueda y consulta de clientes | Búsqueda por nombre, teléfono o correo; datos generales e historial paginado con detalle de cada pedido. | El historial pertenece al cliente seleccionado e incluye todos los estados. Se contemplan clientes sin pedidos. |

Se añadió soporte mínimo de backend porque la rama base no exponía los contratos necesarios para estas pantallas. Se reutilizan el catálogo, los pedidos, los estados, los roles y las zonas existentes. El cálculo dinámico avanzado de ETA de HU-E7, el GPS/mapa, las promociones y los reportes de otros integrantes conservan su alcance propio.

Hay estilos adaptables, etiquetas accesibles, foco visible, controles de al menos 44 px en las nuevas secciones, tablas desplazables con teclado y diálogo de detalle con cierre mediante Escape. La aprobación humana de usabilidad en móvil y web del DoD de D6 sigue pendiente: el navegador automatizado no pudo arrancar en el entorno de ejecución. No se declara esa aprobación como realizada.

## 2. Descargar y ejecutar con Docker en Windows

### Preparar la carpeta y la conexión

1. Extrae `DomiPedidosX_Sprint4_Emanuel.zip` en una carpeta nueva. Dentro encontrarás `DomiPedidosX`.
2. Abre Docker Desktop y espera a que esté listo.
3. Abre PowerShell **en la carpeta que contiene `compose.yaml`**, no en `backend` ni en `frontend`.
4. Si ya tienes un `.env` funcional del sprint 3, cópialo a esta carpeta. Si no lo tienes, ejecuta una sola vez:

```powershell
Copy-Item .env.example .env
notepad .env
```

Configura `DATABASE_URL` con la conexión PostgreSQL autorizada para este proyecto. El ZIP contiene una plantilla, no las credenciales del equipo:

```dotenv
DATABASE_URL=postgresql://USUARIO:CONTRASENA@HOST:5432/BASE?sslmode=require
DJANGO_SECRET_KEY=una-clave-local-larga-y-aleatoria
DJANGO_DEBUG=true
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,backend,app
FRONTEND_URL=http://localhost:5173
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Para Supabase, conserva la conexión que ya funciona con el backend del equipo; usa la cadena PostgreSQL directa o de sesión y sus datos reales. Los caracteres reservados de la contraseña deben ir codificados en la URI. Este proyecto usa Django y PostgreSQL, no necesita una clave `anon` en el frontend. La configuración actual exige PostgreSQL; no cambies la conexión a SQLite.

### Revisar y aplicar la migración

Desde esa misma carpeta:

```powershell
docker compose build
docker compose run --rm -w /app/backend app python manage.py migrate --plan
docker compose up -d
docker compose logs -f app
```

El comando de inicio del contenedor aplica `migrate` y después arranca Django y Vite. `Ctrl+C` sale de la consulta de logs; el contenedor continúa ejecutándose por haberse iniciado con `-d`.

Si la base ya tiene todas las migraciones del sprint 3, la única migración adicional de esta entrega es `service_rules.0002_cocina_y_reparto_sprint4`. En una base nueva también se aplican las migraciones anteriores. No ejecutes `Database_Structure.sql` después de migrar ni marques migraciones con `--fake` para ocultar un error de estructura: revisa la diferencia concreta antes de seguir.

| Acceso | Dirección |
| --- | --- |
| Aplicación | http://localhost:5173 |
| Panel administrativo de la aplicación | http://localhost:5173/administracion |
| API | http://localhost:8000/api/ |
| Administración de Django | http://localhost:8000/admin/ |

Los pedidos y la configuración persisten en la base indicada en `.env`. Reiniciar Docker no los reinicia. Para detener los servicios usa `docker compose down`.

### Configurar la capacidad de una sede existente

Puedes utilizar un superusuario que ya exista. Si necesitas crear uno:

```powershell
docker compose exec -w /app/backend app python manage.py createsuperuser
```

Entra en la Administración de Django → **Configuraciones de servicio** → selecciona la sede. Si no existe su configuración, créala y configura los valores de cobertura y admisión que correspondan a esa sede.

| Campo | Uso |
| --- | --- |
| `capacidad_cocina` | Cantidad de pedidos simultáneos que puede atender la cocina. Vacío significa sin configurar; `0` significa sin capacidad. |
| `minutos_reparto` | Tiempo orientativo de reparto cuando el pedido todavía no tiene una ETA calculada. Valor inicial: 15; rango del formulario: 1–240. |
| `max_pedidos_activos` | Límite de admisión existente del sprint 3, que incluye también los pedidos En Camino. Es independiente de la capacidad visual de cocina. |

La migración deja `capacidad_cocina` vacía para las sedes existentes. La pantalla muestra sus pedidos, pero indica que falta configurar la capacidad en lugar de inventar un porcentaje. Al configurarla, el próximo refresco calcula el porcentaje.

## 3. Datos de demostración reproducibles

La demostración es opcional. El comando crea sedes, productos, cuentas y pedidos identificados como S4 en la base configurada. No invoca el antiguo `seed_demo` ni desactiva el catálogo existente.

En PowerShell, elige una contraseña de demostración de al menos 12 caracteres:

```powershell
$claveDemoS4 = Read-Host "Contraseña de demostración S4 (mínimo 12 caracteres)"
docker compose exec -e "DOMI_DEMO_PASSWORD=$claveDemoS4" -w /app/backend app python manage.py seed_sprint4_demo
Remove-Variable claveDemoS4
```

Todas las cuentas nuevas de esta tabla usan esa contraseña:

| Usuario | Función |
| --- | --- |
| `s4.admin` | Panel administrativo de la aplicación. |
| `s4.cocina` | Tablero de cocina de Demo S4 Centro. |
| `s4.repartidor` | Aceptar pedidos y registrar entregas de Demo S4 Centro. |
| `s4.cliente@example.org` | Ana Demo S4: consulta sus cinco pedidos de ejemplo. |

`s4.admin` tiene rol administrador de la aplicación, pero no es superusuario de Django. Para modificar configuraciones en `/admin/`, utiliza el superusuario creado o una cuenta con los permisos correspondientes.

También se crea el registro **Luis Sin pedidos S4**, con correo `s4.sinpedidos@example.org` y teléfono `3004004002`, para comprobar la consulta de un cliente sin historial. Ese registro no tiene cuenta de inicio de sesión.

Para crear las cuentas `cocina_demo` y `repartidor_demo` en la sede **Sede Laureles**, configura el entorno para que `DATABASE_URL` apunte a la base deseada y ejecuta desde `backend`:

```bash
python manage.py create_demo_staff
```

El comando genera contraseñas aleatorias y las muestra una sola vez. Guárdalas de forma segura. No cambia cuentas existentes y falla si la sede Sede Laureles no existe.

Si las dos cuentas ya existen y solo necesitas renovar sus credenciales, ejecuta `python manage.py reset_demo_staff_passwords`. El comando comprueba sus roles, su sede y el perfil operativo del repartidor antes de cambiar contraseñas.

La sede **Demo S4 Centro** empieza con capacidad de cocina 4, un pedido Pendiente y uno Preparando: **2 / 4 = 50 %**. También tiene un pedido En Camino, uno Entregado y uno Cancelado. **Demo S4 Norte** empieza con capacidad 6 y sin pedidos: **0 %**. La zona de cada sede es un círculo de 4 km alrededor de latitud `3.451600`, longitud `-76.532000`.

Si los cinco pedidos se crearon en la misma fecha de Colombia y todavía no los has modificado, los indicadores de Centro para esa fecha son: **5 pedidos, $20.000 en ventas, 30 minutos de promedio y 1 cancelación**. El generador sitúa los pedidos cerrados 50 minutos antes de su ejecución; si lo ejecutas cerca de medianoche, pueden pertenecer al día anterior. La fecha mostrada en cada pedido permite comprobarlo.

El comando es repetible: conserva las contraseñas, los estados, el inventario y la configuración existentes; no restaura los escenarios ya modificados ni cambia sus fechas a hoy. Para seguir probando, puedes crear pedidos nuevos mediante el flujo de cliente o utilizar una base de ensayo nueva.

## 4. Pruebas manuales de tus historias

### HU-F1 · Indicadores

1. Inicia sesión como `s4.admin`: aparece el Panel administrativo.
2. En **Resumen**, elige la fecha de creación de la demo y la sede **Demo S4 Centro** en **Sede de los indicadores**.
3. Comprueba las cuatro cifras indicadas arriba antes de modificar los pedidos.
4. Cambia la fecha o selecciona Norte: deben cambiar las cifras; cuando no hay entregas con hora válida, el promedio muestra **Sin datos**.
5. Pulsa **Actualizar indicadores**. También se actualizan automáticamente cada 30 segundos.

### HU-F2 · Cocina

1. En el mismo resumen, selecciona **Demo S4 Centro** en **Sede de cocina**: inicialmente muestra 2 pedidos y 50 %.
2. Selecciona Norte: muestra 0 pedidos y 0 %.
3. Con un superusuario, deja vacía la capacidad de Norte en Django Admin: la pantalla debe indicar **Capacidad sin configurar**, conservando el número de pedidos.
4. Prueba capacidad `0`: indica **Sin capacidad disponible**. Restablece 6 al terminar.
5. Cambiar la fecha de los indicadores no cambia qué pedidos se cuentan en cocina: la cocina siempre muestra su situación actual.

### HU-F3 · Filtros de pedidos

1. Abre la sección **Pedidos** del panel.
2. Combina fechas de la demo + Centro + Entregado + Camilo Demo S4 + Zona S4 Centro.
3. Pulsa **Aplicar filtros**: inicialmente debe aparecer solo el pedido entregado de la demo.
4. Abre **Ver detalle**: comprueba productos, precios, total e historial; ciérralo con el botón o Escape.
5. Usa un número de pedido que no existe: debe aparecer el mensaje de consulta sin resultados.
6. Pulsa **Limpiar filtros**: vuelve a la consulta general y a la primera página. Con más de 25 resultados aparecen páginas adicionales.
7. Prueba fechas invertidas: se informa el problema y no se aplica ese rango. Los filtros se combinan; no se escoge uno ignorando los demás.

### HU-F4 · Clientes

1. Abre **Clientes** y busca `Ana Demo S4`, `3004004001` o `s4.cliente@example.org`.
2. Pulsa **Ver historial**: aparecen nombre, teléfono, correo, dirección e historial propio.
3. Abre un pedido del historial y comprueba sus productos y total.
4. Vuelve a los resultados: se conserva la búsqueda.
5. Busca a Luis por `3004004002`: su perfil aparece y su historial informa que no tiene pedidos.
6. Busca un criterio inexistente: debe informar que no hay clientes coincidentes. Un error de conexión se muestra como error con reintento, no como una lista vacía.

### HU-D6 · Seguimiento y reconexión

Usa ventanas con sesiones independientes —por ejemplo, una ventana normal y una privada— para que los roles no compartan el token de sesión.

1. Entra como `s4.cliente@example.org`, abre **Mis pedidos** y el detalle del pedido Pendiente. El generador imprime su número como **Pedido de seguimiento**.
2. Deben aparecer la línea de tiempo, **Seguimiento en vivo**, hora estimada y contador. Si la demo se generó hace mucho, es correcto que indique que ya se superó la estimación.
3. En otra sesión, entra como `s4.cocina`, busca ese mismo número y pulsa **Iniciar preparación**. El cliente debe pasar a **En preparación** sin recargar.
4. Con las herramientas del navegador, activa **Offline** para la pestaña del cliente. Se conserva la última información y aparece el aviso de falta de conexión.
5. Desde cocina pulsa **Marcar en camino**. Desactiva Offline en el cliente: recupera el estado actual y resincroniza el contador, sin comenzar de nuevo la duración anterior.
6. En una tercera sesión inicia como `s4.repartidor`, acepta ese pedido si todavía está disponible y confirma su entrega. El seguimiento del cliente termina y desaparece el contador.
7. Abre el pedido Cancelado de la demo: muestra la cancelación y el seguimiento finalizado. La cancelación de un pedido nuevo sigue disponible bajo las reglas existentes del sprint 2.
8. Si falla el canal de eventos dos veces, pero la API normal sigue disponible, debe aparecer **Actualización periódica activa**. Se consulta cada 5 segundos. **Reconectar ahora**, recuperar conexión o volver a enfocar la ventana reintentan el canal en vivo.
9. Revisa a anchos de 390 px y 1366 px: la línea de tiempo cambia de vertical a horizontal; la tabla administrativa permite desplazamiento dentro de su región. Recorre filtros, botones y detalle con Tab y Escape.

Para probar una ETA calculada por otro servicio, guarda una fecha futura en `Pedido.tiempo_estimado_entrega`. El siguiente evento debe usarla y dejar de etiquetar la estimación como orientativa. No hace falta modificar el frontend.

## 5. Reglas de cálculo y contratos

### Indicadores y búsqueda

La jornada es el intervalo entre las 00:00 de la fecha elegida y las 00:00 del día siguiente en `America/Bogota`. Los cuatro indicadores consideran **pedidos creados en esa jornada**, aunque alguno se haya entregado después. No se trata de un cierre contable por fecha de cobro.

| Dato | Regla |
| --- | --- |
| Pedidos del día | Cuenta todos los pedidos creados en la jornada, de cualquier estado. |
| Ventas totales | Suma los importes de esos pedidos que actualmente están Entregados. Cada línea usa `subtotal_linea`; si falta, usa cantidad × precio unitario aplicado. No utiliza el precio actual del catálogo. |
| Tiempo promedio | Promedio de creación → primera entrega registrada de los entregados de la jornada. Excluye fechas ausentes o anteriores a la creación e informa cuántas faltan. Sin muestras devuelve `null`. |
| Cancelaciones | Cuenta los pedidos de la jornada cuyo estado actual es Cancelado. |
| Pedidos en cocina | Pendiente + Preparando de la sede, independientemente de su fecha. Excluye En Camino, Entregado y Cancelado. |
| Porcentaje de cocina | Pedidos en cocina / `capacidad_cocina` × 100. Puede superar 100 %; la barra se limita visualmente a 100, pero el texto conserva el valor real. |
| Rango de búsqueda | Fechas inicial y final inclusivas, en hora de Colombia. Todos los filtros aplicados se combinan con AND. |
| Zona del pedido | Compara las coordenadas guardadas con los círculos de cobertura actuales de su sede. Puede coincidir con más de una zona. |

Los pedidos antiguos sin coordenadas guardadas aparecen sin zona identificada y no coinciden al filtrar por una zona. No se deduce una ubicación a partir del texto de su dirección. Cambiar después la geometría de una zona puede cambiar la clasificación de pedidos históricos, porque la rama base no guarda una versión histórica de las zonas. Se incluyen zonas inactivas en la búsqueda para permitir consultar esos pedidos.

La búsqueda de clientes admite coincidencias parciales de nombre completo, teléfono y correo. Para números, tolera espacios, `+`, guiones, puntos y paréntesis. Excluye el registro compartido `CLIENTE-FINAL`, que no representa un cliente individual con historial propio.

### API administrativa

Todas estas rutas requieren un token Bearer con rol **admin**. Personal de cocina, operadores, repartidores y clientes no obtienen acceso aunque conozcan la URL o el ID. Los recursos inexistentes devuelven 404 y los filtros inválidos devuelven 400.

| Método y ruta | Parámetros / contenido |
| --- | --- |
| `GET /api/management/search/options/` | Sedes, estados, repartidores, zonas, fecha actual y zona horaria. |
| `GET /api/management/dashboard/` | `fecha=YYYY-MM-DD` y `sede=ID` opcionales. Sin fecha usa hoy; sin sede usa todas. |
| `GET /api/management/kitchen-occupancy/` | `sede=ID` obligatorio. Devuelve conteos, capacidad, porcentaje y saturación. |
| `GET /api/management/search/orders/` | `desde`, `hasta`, `sede`, `estado`, `repartidor`, `zona`, `q`, `pagina`. `q` acepta ID, `#ID` o `DX-ID`. |
| `GET /api/management/search/orders/ID/` | Detalle, importe histórico e historial. |
| `GET /api/management/search/customers/` | `q` y `pagina`. |
| `GET /api/management/search/customers/ID/` | Datos generales del cliente. |
| `GET /api/management/search/customers/ID/orders/` | Historial propio, `pagina` opcional. |

Las consultas paginadas responden con `count`, `pagina`, `tamano_pagina` (25), `paginas` y `results`. Los importes se serializan como cadenas decimales; las fechas incluyen zona horaria.

### Seguimiento del cliente

| Método y ruta | Respuesta |
| --- | --- |
| `GET /api/orders/ID/tracking/` | Snapshot con `pedido`, `etapas`, `eta`, `origen_eta`, `finalizado`, `revision` y `hora_servidor`. |
| `GET /api/orders/ID/tracking/events/` | SSE autenticado, con eventos `snapshot` que contienen ese mismo contrato. |

Solo el usuario vinculado al cliente dueño del pedido puede consultar esas rutas. Un ID ajeno devuelve 404. Los datos enviados al cliente no exponen la identidad de los usuarios que cambiaron los estados.

El canal comprueba cambios cada segundo y envía el snapshot al detectar una revisión nueva; también lo envía cada 5 segundos para sincronizar el reloj. Cada conexión dura hasta 24 segundos y el cliente vuelve a abrirla automáticamente. La reconexión siempre entrega un snapshot completo, por lo que no depende de conservar un buffer de eventos perdido durante la desconexión. Se registran aperturas y cierres con el logger `operations.tracking`.

El frontend abre el stream mediante `fetch` con `Authorization: Bearer`; no coloca tokens en la URL. Conserva el mecanismo existente de renovación de sesión. Si no recibe datos en 12 segundos, reintenta; tras dos fallos usa consultas de snapshot cada 5 segundos. El foco de la ventana, la recuperación de conexión o el botón de reconexión vuelven a intentar SSE. Al salir del detalle se cancelan solicitudes y temporizadores.

El contador utiliza `eta - hora_servidor` y el tiempo monotónico transcurrido desde la recepción, evitando depender de que el reloj local esté bien configurado. Se actualiza cada segundo, no muestra números negativos y se detiene en estados terminales.

La prioridad de la ETA es:

1. Usar `Pedido.tiempo_estimado_entrega` si el backend ya la calculó.
2. Si falta, mostrar una estimación **orientativa**, claramente identificada: máximo tiempo de preparación de los productos + minutos de reparto configurados. En mostrador el reparto es cero.
3. La referencia es la fecha del evento de la etapa actual, o la creación del pedido si no existe ese evento. En Camino solo queda el reparto. Consultar o reconectar no mueve esa referencia.
4. Si tampoco hay datos para estimar, mostrar **Por confirmar**. En mostrador y En Camino, mostrar **Listo para recoger**. Entregado o Cancelado elimina la ETA activa.

Esta aproximación permite probar D6 sin inventar una ETA dinámica. No incorpora tráfico, GPS o carga de cocina; HU-E7 puede sustituirla escribiendo el campo de ETA existente. Los tiempos de etapas no registrados se muestran como **Sin hora registrada**.

El stream actual es síncrono: en WSGI ocupa un hilo durante cada conexión. Está verificado funcionalmente con el servidor de desarrollo, pero no se ejecutó una prueba de carga ni se preparó infraestructura distribuida. En un despliegue con proxy deben permitirse respuestas progresivas para SSE. Si el proxy almacena la respuesta completa, el cliente pasa al modo periódico. Estas consideraciones pertenecen a la integración y al despliegue del equipo.

## 6. Base de datos y archivos principales

La migración nueva añade dos columnas a `servicio_configuracion`: `capacidad_cocina` (nullable) y `minutos_reparto` (valor inicial 15). No modifica las migraciones anteriores. Una prueba migra desde el esquema del sprint 3 y verifica que conserva cobertura, límite de admisión y RLS habilitada.

| Ubicación | Responsabilidad |
| --- | --- |
| `backend/operations/queries.py`, `views.py`, `serializers.py`, `urls.py` | Lecturas administrativas, cálculos, filtros, paginación y permisos. |
| `backend/operations/tracking.py` | Snapshot, ETA orientativa y eventos del cliente. |
| `backend/operations/management/commands/seed_sprint4_demo.py` | Escenarios de demostración repetibles. |
| `backend/service_rules/models.py`, `admin.py`, `migrations/0002_cocina_y_reparto_sprint4.py` | Configuración adicional y migración. |
| `backend/config/settings.py`, `backend/orders/urls.py` | Registro de la aplicación y las rutas. |
| `frontend/src/pages/PanelAdministrativo.jsx`, `components/admin/` | F1, F2, F3 y F4. |
| `frontend/src/components/SeguimientoPedido.jsx`, `hooks/useSeguimientoPedido.js`, `utils/seguimiento.js` | D6 y reconexión. |
| `frontend/src/hooks/useConsulta.js`, `sprint4.css` | Consultas cancelables, reintentos y estilos adaptables. |
| `frontend/src/pages/PedidosCliente.jsx`, `api.js` | Integración del seguimiento y respuestas de streaming con la sesión existente. |
| `frontend/src/App.jsx`, `utils/session.js`, `pages/GestionMenu.jsx` | Inicio y navegación del administrador. |
| `backend/operations/tests/`, `frontend/tests/*/sprint4*`, `frontend/tests/unit/seguimiento.test.js` | Pruebas de las nuevas historias. |

No se añadieron paquetes a los archivos de dependencias. El proyecto completo incluye las dependencias declaradas en la rama base; Docker las instala al construir la imagen.

## 7. Verificación realizada y límites

Las comprobaciones se ejecutaron con PostgreSQL 17, Python 3.12 y Node 24. No se conectó a la base Supabase del equipo ni se inició Docker en este entorno.

| Comprobación | Resultado |
| --- | --- |
| Backend de las nuevas historias y regresión de inventario, sprint 2 y reglas del sprint 3 | **51 pruebas aprobadas**, incluidas las 13 nuevas de operaciones/migración. |
| Pruebas unitarias JavaScript | **11 aprobadas**. |
| Componentes React | **54 pruebas aprobadas** en 11 archivos; otro archivo heredado falla antes de cargar pruebas, explicado abajo. |
| Integración React + Django + PostgreSQL | **6 aprobadas**: 3 del sprint 3 y 3 del sprint 4, con tráfico real hacia la API y el stream SSE. |
| Compilación frontend | `npm run build` aprobado. |
| Modelos/migraciones | `makemigrations --check --dry-run`: sin cambios pendientes. |
| Revisión de diferencias | `git diff --check` aprobado. |
| Playwright, móvil y escritorio | Se prepararon 4 escenarios a 390 y 1366 px. No pudieron ejecutarse: Chromium terminó al arrancar con `socket() failed: Operation not permitted`. |
| Usabilidad humana / Supabase compartido / Docker real | Pendiente de comprobación en el equipo del proyecto. |

La integración verifica navegación real de React, cifras administrativas, filtros simultáneos, búsqueda e historial, cambio de estado por API de cocina recibido en SSE y recuperación tras simular desconexión. Usa jsdom para el DOM; no sustituye una inspección visual en un navegador real.

### Fallos heredados reproducidos en la base

La suite global de backend ejecutó **143 pruebas: 135 aprobadas, 6 fallos y 2 errores**. Se repitió sobre el árbol de la rama base sin estos cambios: **130 pruebas, los mismos 6 fallos y 2 errores**. No son resultados nuevos de las historias del sprint 4:

- `test_assigned_courier_transitions_en_camino_to_entregado`: espera una marca histórica En Camino que no está en su fixture.
- `test_category_requires_name_description_and_cannot_delete_with_products`: difiere la validación esperada de descripción.
- `test_customer_can_read_and_update_full_profile` y `test_customer_profile_rejects_duplicate_email_and_document`: expectativas anteriores a la restricción de cambio de documento.
- `test_deactivating_category_deactivates_all_related_products`: espera desactivación en cascada que no realiza la base.
- `test_cliente_final_exige_nombre_y_telefono`: espera campos de contacto, pero recibe la validación previa de cliente registrado junto con CLIENTE-FINAL.
- Dos errores de `orders.tests.test_seed_demo`: el generador antiguo intenta repetir el nombre único de la ciudad Cali.

En frontend, `tests/components/sprint1.test.jsx` ya contiene código de componente con una importación inválida de `../api.js`; falla al cargar, antes de ejecutar pruebas. El archivo heredado se conserva para que el equipo decida su corrección. Las 54 pruebas de los otros archivos sí se ejecutaron y aprobaron. Por tanto, **no se afirma que la suite global esté completamente verde**.

### Repetir las pruebas en tu equipo

Usa un servidor PostgreSQL de ensayo con un usuario que pueda crear bases. `DOMI_TEST_DATABASE_URL` es independiente de `DATABASE_URL`; las pruebas crean y eliminan bases de ensayo. No apuntes esa variable a la conexión compartida del proyecto.

Ejemplo opcional de servidor de ensayo local con Docker, desde PowerShell:

```powershell
$clavePgS4 = Read-Host "Contraseña para PostgreSQL de ensayo"
docker run --name domi-s4-pruebas -e POSTGRES_USER=domi_test -e "POSTGRES_PASSWORD=$clavePgS4" -e POSTGRES_DB=postgres -p 55432:5432 -d postgres:17
$env:DOMI_TEST_DATABASE_URL = "postgresql://domi_test:$([uri]::EscapeDataString($clavePgS4))@127.0.0.1:55432/postgres?sslmode=disable"
Remove-Variable clavePgS4
docker logs domi-s4-pruebas
```

Espera a que PostgreSQL indique que acepta conexiones. Para estos comandos, instala Python 3.12 y Node 24 en el equipo y ejecútalos desde la raíz del proyecto, manteniendo esa misma sesión de PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe backend\manage.py test operations.tests service_rules orders.tests.test_inventory orders.tests.test_sprint2 --settings=config.test_settings --noinput
$env:DOMI_PYTHON = (Resolve-Path .\.venv\Scripts\python.exe).Path
$env:DOMI_E2E_WEB_PORT = "5174"
Set-Location frontend
npm ci
npm test
npm run test:components -- --exclude tests/components/sprint1.test.jsx
npm run test:integration
npm run build
npx playwright install chromium
npm run test:e2e -- tests/e2e/sprint4.spec.js
Set-Location ..
```

El puerto 5174 evita interferir con la aplicación normal en 5173. La integración y Playwright crean una base temporal con nombre `test_domi_e2e_...`, levantan Django/Vite y limpian la base al finalizar. La exclusión explícita del archivo heredado sirve para ejecutar las 54 pruebas de componentes válidas; no modifica ni oculta ese archivo en la suite global. Para reproducir sus fallos, ejecuta `npm run test:components` sin la exclusión.

Para la suite global de backend usa:

```powershell
.\.venv\Scripts\python.exe backend\manage.py test orders.tests order_entry service_rules operations.tests --settings=config.test_settings --noinput
```

## 8. Archivos de entrega e incorporación a tu repositorio

- **`DomiPedidosX_Sprint4_Emanuel.zip`**: proyecto completo, incluido el trabajo previo de la rama base, nuevas implementaciones, migración, pruebas y esta guía. No incluye `.git`, `.env`, dependencias instaladas ni una copia de la base de datos.
- **`DomiPedidosX_Sprint4_Emanuel.patch`**: diferencias exactas contra el commit base indicado al principio. Sirve para incorporar la entrega en una copia Git existente.
- **`Guia_Sprint4_Emanuel.md`**: copia independiente de este documento. Dentro del ZIP también está en `docs/sprint4_emanuel.md`.

Para ejecutar y probar basta con el ZIP. Para conservar el historial Git al incorporar la entrega, utiliza el parche sobre la base exacta, con tu árbol de trabajo limpio. Estos comandos son para que los ejecutes tú; no se ejecutó ninguna publicación remota como parte de esta entrega:

```powershell
git status
git fetch origin
git switch -c emmanuel/sprint-4 4ca1308ca9f3b999e10d30a5ac3acf5778e058c5
git apply --check ..\DomiPedidosX_Sprint4_Emanuel.patch
git apply ..\DomiPedidosX_Sprint4_Emanuel.patch
git diff --stat
git add README.md backend frontend docs
git commit -m "Implementa historias de Emanuel del sprint 4"
```

La ruta del parche es un ejemplo: ajústala a donde lo descargues. Si ya existe una rama con ese nombre, elige otro nombre disponible. No ejecutes el parche encima del ZIP, porque el ZIP ya incluye esos cambios.

Después de revisar y probar, puedes publicarlo tú mismo:

```powershell
git push -u origin emmanuel/sprint-4
```

Si `emmanuel/sprint-3` recibió cambios después del commit usado como base, compara e integra esos cambios antes de fusionar tu nueva rama. El parche se ha preparado para la base exacta de esta entrega, no para cualquier revisión futura del repositorio.
