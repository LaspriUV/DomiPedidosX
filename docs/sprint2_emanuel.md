# Sprint 2 de Emanuel · Despliegue y pruebas

Esta entrega parte de `main` en `afdc09f`. Para la demostración en clase, ejecuta Django y React en tu computador y conecta Django a un proyecto Supabase de ensayo. El navegador habla con la API de Django. Las credenciales PostgreSQL se configuran solamente en el backend.

## 1. Conectar la copia a Supabase

1. Abre la carpeta que contiene `compose.yaml`. En Supabase, selecciona tu **proyecto de ensayo** y abre **Connect**. Copia la URI **Session pooler** en el puerto **5432** para una red IPv4. En una red con IPv6 también puedes usar la conexión directa. Usa el usuario y el host exactos que muestra el panel. [Conexiones PostgreSQL en Supabase](https://supabase.com/docs/guides/database/connecting-to-postgres)
2. En PowerShell, ejecuta `Copy-Item .env.example .env` **solo la primera vez**. Edita el archivo de la raíz y sustituye `DATABASE_URL` por la URI con tu contraseña de base de datos. Codifica los caracteres especiales de la contraseña para una URL. Conserva `sslmode=require` para Supabase. La URI tiene esta forma:

   ```dotenv
   DATABASE_URL=postgresql://postgres.REFERENCIA:CLAVE_CODIFICADA@HOST_DEL_POOLER:5432/postgres?sslmode=require
   ```

3. Genera una clave con `python -c "import secrets; print(secrets.token_urlsafe(64))"` o con tu gestor de contraseñas y guárdala como `DJANGO_SECRET_KEY`. Las direcciones de frontend y CORS de la plantilla sirven para la demo local. Mantén el archivo `.env` fuera de Git.
4. En un proyecto Supabase dedicado a esta app, desactiva la **Data API** si nadie la consume. La autorización de clientes y operadores vive en Django. Si compartes el proyecto con otros consumidores, conserva su configuración y revisa con el responsable los esquemas y permisos que la Data API expone. [Seguridad de la Data API](https://supabase.com/docs/guides/api/securing-your-api)

## 2. Arrancar la demo con Docker Desktop

Abre Docker Desktop y espera a que el motor esté activo. Desde la raíz, construye la imagen y consulta primero el plan de la base elegida:

```powershell
docker compose build
docker compose run --rm --no-deps -w /app/backend app python manage.py showmigrations orders order_entry
docker compose run --rm --no-deps -w /app/backend app python manage.py migrate --plan
```

En una base nueva verás las migraciones de Django y del equipo. Si ya tienes aplicado todo `main` hasta `orders.0011_historial_estado_pedido`, la novedad de esta entrega es `order_entry.0001_initial`. Si tu base tiene otra historia, revisa el plan antes de arrancar. El comando de arranque existente ejecuta `migrate` automáticamente.

```powershell
docker compose up -d
docker compose logs -f app
```

Al ver los servicios listos, abre la [aplicación local](http://localhost:5173) y comprueba que la [API de sedes](http://localhost:8000/api/branches/) responde. En una segunda terminal carga los datos **en la base de ensayo**:

```powershell
docker compose exec -w /app/backend app python manage.py seed_demo
docker compose exec -w /app/backend app python manage.py createsuperuser
```

**Cliente.** En la aplicación, registra una cuenta con dirección y teléfono. **Operador.** Con el superusuario entra en la [administración de Django](http://localhost:8000/admin/), crea otro usuario activo con contraseña y marca **Es personal**. En `Perfil personal` asocia ese usuario a **Operador** y a **DomiPedidos Centro**. Inicia sesión en otra ventana con esa cuenta para tomar pedidos. El superusuario administra el sistema y el operador registra la autoría de los pedidos. `docker compose down` detiene la demo. Los pedidos permanecen en Supabase.

### Alternativa con Python y Node

Usa Python 3.12 y Node 24. Desde la raíz, con el mismo `.env`, abre dos terminales. En la primera ejecuta:

```powershell
python -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
backend/.venv/Scripts/python.exe backend/manage.py migrate --plan
backend/.venv/Scripts/python.exe backend/manage.py migrate
backend/.venv/Scripts/python.exe backend/manage.py seed_demo
backend/.venv/Scripts/python.exe backend/manage.py createsuperuser
backend/.venv/Scripts/python.exe backend/manage.py runserver
```

En la segunda ejecuta `cd frontend`, `npm ci` y `npm run dev`. Abre la dirección local del puerto 5173. Para usar otra dirección de la API, copia `frontend/.env.example` a `frontend/.env`, ajusta `VITE_API_URL` (incluye `/api`) y reinicia Vite.

## 3. Demostrar las seis historias

| Historia | Recorrido y resultado esperado |
| --- | --- |
| HU-C1 · Carrito | Como cliente, elige la sede y agrega dos **Clásicas de la casa** y una **Limonada natural**. Abre **Mi pedido**. Comprueba la imagen, el nombre, el precio y la cantidad de cada línea. Con los datos demo, el subtotal es $51.000 COP. Escribe «Sin azúcar» en la limonada y recarga. El carrito de esa cuenta y sede conserva las cantidades y las indicaciones. |
| HU-C3 · Quitar un producto | Pulsa **Quitar** en la línea de la pizza. Desaparecen sus dos unidades. La limonada sigue con su indicación y el subtotal pasa a $7.000 COP. El botón **−** permite quitar una sola unidad. |
| HU-C5 · Cancelación | Pulsa **Continuar pedido**, revisa la dirección y el medio de pago simulado y confirma. En el detalle se muestra **Recibido**. Vuelve a **Mis pedidos** y abre ese mismo número. **Cancelar pedido** está disponible mientras el estado almacenado sea `Pendiente`. |
| HU-C8 · Segunda confirmación | Pulsa **Cancelar pedido** y luego **Conservar pedido**. Recarga y comprueba que sigue recibido. Repite y elige **Sí, cancelar pedido**. Ahora figura **Cancelado** incluso después de recargar. Si cocina inició la preparación con el diálogo abierto, la API rechaza la cancelación y la página actualiza el estado. |
| HU-C11 · Pedido por operador | En la sesión de operador, entra en **Panel operador → Crear pedido**. Selecciona al cliente registrado por nombre, agrega productos de tu sede y elige el pago. Prueba **Mostrador** y **Domicilio**. La segunda opción exige dirección. Al registrar aparece el número de pedido. En la sesión del cliente, ese número aparece en **Mis pedidos**. La API guarda el identificador del operador autenticado. |
| HU-H2 · Interfaz adaptable | Repite el recorrido del cliente a 360, 768 y 1366 px de ancho y el del operador a 390 px. Verifica que puedes acceder a **Mi pedido**, **Mis pedidos** y **Mi cuenta**, completar formularios y manejar los diálogos con teclado. La página no debe exigir desplazamiento horizontal. Los cortes de diseño principales son 600 y 900 px. |

**Acuerdos de implementación.** La toma de pedidos utiliza clientes registrados. Los pagos son simulados. `main` no incorpora un tarifario por zona y esta entrega usa **domicilio incluido ($0 COP)** tanto en el resumen como en el total. El carrito en borrador se guarda en el navegador por cliente y sede, agrupa por producto y permite una indicación por línea. Al confirmar, Django toma los precios del catálogo y guarda el pedido en PostgreSQL. Las capturas aportan criterios funcionales. La comparación con los mockups finales y la aprobación visual corresponden al equipo.

## 4. Probar sin tocar los datos del equipo

Para pruebas manuales en Supabase usa el proyecto de ensayo del paso 1. Para las automáticas, usa un PostgreSQL desechable. Django exige `DOMI_TEST_DATABASE_URL` y crea bases temporales con un rol que tenga `CREATEDB`. Estas instrucciones de PowerShell se ejecutan desde la raíz con el entorno Python del apartado anterior y Docker activo. El puerto 55432 debe estar libre. Pon en pausa la demo si está usando el puerto web 5173.

```powershell
$claveQA = [guid]::NewGuid().ToString('N')
docker run --rm -d --name domi-sprint2-qa -p 127.0.0.1:55432:5432 -e POSTGRES_USER=domi_test -e "POSTGRES_PASSWORD=$claveQA" postgres:17
docker exec domi-sprint2-qa pg_isready -U domi_test -d postgres
```

Espera a que aparezca `accepting connections`. En la misma terminal:

```powershell
$env:DOMI_TEST_DATABASE_URL = "postgresql://domi_test:${claveQA}@127.0.0.1:55432/postgres?sslmode=disable"
$env:DOMI_PYTHON = (Resolve-Path backend/.venv/Scripts/python.exe).Path
& $env:DOMI_PYTHON backend/manage.py test order_entry orders.tests.test_order_status orders.tests.test_kitchen_queue orders.tests.test_migrations
cd frontend
npm ci
npm test
npm run test:components -- tests/components/pedidos-cliente.test.jsx tests/components/pedido-operador.test.jsx tests/components/app-session.test.jsx
npx playwright install chromium
npm run test:e2e -- cliente-sprint2.spec.js operador-sprint2.spec.js
npm run build
cd ..
docker stop domi-sprint2-qa
```

Playwright levanta Django y Vite, crea los usuarios de prueba en una base exclusiva de esa ejecución y la elimina al cerrar. Para usar un Chrome instalado, asigna su ruta a `DOMI_CHROMIUM`. Para probar otro motor, instala con `npx playwright install webkit` o `npx playwright install firefox` y establece `DOMI_BROWSER` al nombre correspondiente antes de ejecutar la misma suite. El frontend de pruebas usa el puerto 5173 por defecto.

## 5. Publicar una demo por HTTPS

Un ejemplo en Render usa un **Web Service** para Django y un **Static Site** para React. La base continúa en Supabase. Conecta el proveedor al repositorio y a la rama que decidas publicar. Configura primero los nombres de ambos servicios para conocer sus dominios.

| Ajuste | Web Service · API | Static Site · frontend |
| --- | --- | --- |
| Directorio raíz | `backend` | `frontend` |
| Entorno | Python 3.12 en Linux | Node 24 |
| Build | `pip install -r requirements-production.txt && python manage.py collectstatic --noinput` | `npm ci && npm run build` |
| Arranque o directorio publicado | `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT` | `dist` |

En el servicio de la **API**, define `DJANGO_SETTINGS_MODULE=config.production`, `DATABASE_URL` (Supabase, con SSL), `DJANGO_SECRET_KEY` (aleatoria, al menos 50 caracteres) y `DJANGO_ALLOWED_HOSTS` (dominio de la API sin protocolo). Define `CORS_ALLOWED_ORIGINS` y `FRONTEND_URL` con el origen HTTPS exacto del frontend sin barra final. El módulo de producción configura HTTPS, cookies seguras y estáticos Django con WhiteNoise. Se espera un proxy que controle `X-Forwarded-Proto`.

Antes de habilitar tráfico, ejecuta `python manage.py migrate --plan`, revisa el destino y aplica `python manage.py migrate --noinput` una vez por despliegue. Puedes usar el paso previo al despliegue de tu proveedor cuando esté disponible, o una terminal con la misma revisión y la conexión de destino. En el **Static Site**, define `VITE_API_URL=https://TU-API/api` antes del build. Añade una regla de tipo **Rewrite** desde `/*` a `/index.html`. Así funcionan los enlaces directos a un pedido. [Django en Render](https://render.com/docs/deploy-django) · [Reescrituras de Render](https://render.com/docs/redirects-rewrites) · [Despliegue con Vite](https://vite.dev/guide/static-deploy.html)

Comprueba `https://TU-API/api/branches/`, inicia sesión desde el sitio público, realiza un pedido de ensayo y recarga su URL. Verifica `python manage.py check --deploy` en el entorno de destino. Para enviar correos de recuperación, configura las variables SMTP de `.env.example`. [Lista de despliegue de Django](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/)

## 6. Integrar la rama y revisar migraciones

- La tabla nueva `registro_entrada_pedido` pertenece a `order_entry.0001_initial`. Guarda modalidad, pago y operador creador. Su clave primaria referencia un pedido existente. Un pedido anterior puede consultarse aunque carezca de ese registro. La tabla tiene RLS activada y Django usa la conexión PostgreSQL del propietario.
- Hay una corrección puntual en `orders.0002_cliente_extension_telefonica_and_more`. La `0001` de `main` ya define extensión y referencia de dirección. La `0002` comprueba la tabla física y crea únicamente las columnas faltantes. Django omite esta operación en instalaciones que ya registraron `0002`. El despliegue usa los identificadores de migración existentes.
- Para revisar contra el último trabajo del equipo, ejecuta `git fetch origin` y `git diff --stat origin/main...HEAD` desde la copia Git. Antes de aplicar a la base compartida, comprueba el respaldo, el historial con `showmigrations` y el plan con `migrate --plan`. Si tu base presenta un historial inconsistente, compara la revisión aplicada con la del equipo antes de continuar. Los comandos de esta guía usan migraciones Django y conservan los pedidos existentes.

## Resultados de verificación

Se verificaron PostgreSQL 17.12, instalación desde cero, actualización desde `orders.0011` con un pedido previo, conservación del valor de extensión con una columna de contacto faltante, RLS de la tabla nueva y ausencia de migraciones pendientes. Pasaron 25 pruebas de Django dirigidas a pedidos, estados, cocina y migraciones, 13 pruebas de componentes (incluidas las de sesión), 8 unitarias JavaScript y la compilación de Vite.

En Chrome 158 y WebKit 27.2 pasaron los cuatro recorridos integrados por motor. Los tres de cliente cubren 360, 768 y 1366 px, el de operador cubre 390 px. Cada recorrido inició sesión en Django y usó PostgreSQL real. En Chrome también pasaron los nueve recorridos heredados del sprint 1, para un total de 13. Firefox y Edge terminaron al arrancar el proceso del navegador en este entorno Windows, antes de cargar la aplicación. Las pruebas de esos dos navegadores quedan abiertas.

La verificación se ejecutó en un servidor PostgreSQL aislado. La conexión a tu proyecto Supabase y la publicación HTTPS requieren tus credenciales y dominios. Se comprobó la recolección de estáticos de producción. El chequeo de despliegue también señala avisos del esquema OpenAPI y de las opciones HSTS para subdominios y precarga, que se deben revisar con el dominio definitivo.

La suite ampliada de Django ejecutó 84 pruebas. Pasaron 80. Los cuatro fallos de perfil de cliente y gestión de categorías también se reprodujeron en el código de `main` con PostgreSQL. En Vitest, el archivo heredado `sprint1.test.jsx` contiene una copia de un formulario con una importación inexistente y falla al cargarse. Las pruebas dirigidas de arriba permiten demostrar las historias de esta entrega por separado.
