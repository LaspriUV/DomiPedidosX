# Sprint 3 · Emanuel

Base: `main`, commit `da12165bbecd50cd0c3e0523d6571d03b59d7202`. Rama local preparada: `emmanuel/sprint-3`. Alcance: las cuatro historias asignadas a Emanuel en las capturas. Las historias de otros integrantes no se declaran terminadas por esta entrega.

## 1. Historias y aceptación

| Historia | Resultado |
| --- | --- |
| **HU-B12 · Editar inventario** | Edita cantidad, mínimo, máximo y estado en la pantalla existente. Persiste en PostgreSQL y muestra fecha/hora del cambio. Avisa cuando cantidad ≤ mínimo. Rechaza negativos, fracciones, mínimos mayores al máximo y cantidades superiores al máximo. Producto y sede permanecen fijos. Una versión antigua del formulario no sobrescribe ventas o ajustes posteriores: recibe 409 y permite revisar el registro. |
| **HU-B15 · Notificar stock bajo** | Aviso y contador en el panel. En Notificaciones aparecen producto, sede, cantidad y mínimo, con acceso a Inventario. La alerta desaparece al superar el mínimo. Excluye inventarios y productos inactivos. Actualiza cada 30 segundos, al recuperar foco y ante cambios de inventario de otra pestaña. Un fallo de consulta no se muestra como inventario normal. |
| **HU-E11 · Fuera de cobertura** | Comprueba las coordenadas de entrega con las zonas de la sede. Fuera de zona, informa y deshabilita Confirmar. El servidor rechaza también el POST directo, sin crear pedido ni descontar inventario. Cambiar la dirección invalida las coordenadas anteriores. Permite usar ubicación actual o introducir coordenadas. Guarda dirección y punto con el pedido. |
| **HU-E13 · Capacidad alcanzada** | Informa y bloquea cuando la sede está llena. Ofrece otra sede abierta de la misma ciudad con cobertura comprobada y capacidad disponible, y permite abrir su menú. Conserva el carrito de la sede anterior. Si no hay alternativa, lo indica. Revalida al confirmar bajo bloqueo: dos solicitudes por el último cupo producen una creación y un rechazo. |

La fecha de B12 se registra automáticamente al modificar el inventario; las filas antiguas no reciben fechas inventadas. No se programan cambios futuros. Se conserva la regla de `main`: **stock bajo = cantidad ≤ mínimo**. Reabastecer hasta el mismo mínimo mantiene la alerta.

## 2. Dependencias que faltaban en main

Inventario, permisos y API de alertas ya existían. Faltaban las reglas para E11/E13. Se agregaron en `backend/service_rules`, separado del catálogo y del despacho del equipo:

| Dependencia | Soporte incluido |
| --- | --- |
| Cobertura | Zonas circulares por sede: centro geográfico, radio en km y estado. Distancia calculada en el servidor, sin PostGIS. |
| Capacidad | Máximo de pedidos simultáneamente activos. Cuentan todos excepto Entregado y Cancelado. Cero bloquea; vacío significa sin límite. |
| Alternativas | Sedes de la misma ciudad, abiertas, con cobertura activada y comprobada para el punto, y con capacidad. El cliente revisa su menú; no se transfieren productos automáticamente. |
| Configuración | Formularios de Django Admin para Configuraciones de servicio y Zonas de cobertura. Comando demo con datos preparados. |

**Para sedes reales hay que configurar estas reglas.** La migración no inventa radios ni límites: una sede sin configuración conserva el comportamiento anterior. Activar cobertura sin zonas activas bloquea domicilios con un mensaje explícito.

No se implementan agenda de franjas, reservas futuras, geocodificación automática ni tarifas por zona. Se mantienen las tarifas de `main` (domicilio incluido). El punto es proporcionado por el cliente y debe corresponder a la dirección de entrega; no prueba su presencia física. Las coordenadas del perfil se reutilizan inicialmente para su dirección registrada y se invalidan al cambiarla.

El operador que registra un domicilio también recibe campos de coordenadas cuando el servidor los exige. Mostrador no requiere cobertura, pero respeta capacidad y horario.

Cuando el equipo integre HU-E1/E2/E3/E5/E6, el punto de sustitución es `service_rules/availability.py`: conservar el contrato y la revalidación atómica en `PedidoCreateSerializer.create`. Evitar dos contadores independientes con reglas contradictorias. Este soporte no declara completas las historias de backend de otros integrantes.

## 3. Ejecutar con Docker y Supabase en Windows

Para una instalación nueva, extrae `DomiPedidosX_Sprint3_Emanuel.zip` y entra en la carpeta `DomiPedidosX`. El ZIP contiene el proyecto completo con esta entrega. No incluye `.env`, contraseñas, dependencias instaladas ni historial Git.

Si prefieres trabajar con Git o ya tienes una copia, consulta la sección 8 para aplicar el parche en una rama propia. Abre PowerShell en la carpeta que contiene `compose.yaml`, `Dockerfile`, `backend` y `frontend`.

1. Conserva tu `.env` si existe. Si falta, copia la plantilla y ábrela:

   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```

2. En `DATABASE_URL`, usa la conexión PostgreSQL de Supabase, con `sslmode=require`: conexión directa o pooler en modo sesión según tu entorno. Codifica caracteres especiales de la contraseña para una URI. Conserva las variables acordadas por el equipo. No subas `.env` a Git. Usa una base de ensayo para los escenarios demo.

3. Construye, revisa el plan y arranca:

   ```powershell
   docker compose build
   docker compose run --rm -w /app/backend app python manage.py migrate --plan
   docker compose up -d
   docker compose logs -f app
   ```

   El arranque existente aplica `migrate` antes de Django y React. La primera ejecución añade `orders.0017_inventario_actualizado_en` y `service_rules.0001_initial`; no recrea tablas en reinicios. Ctrl+C sale del seguimiento de logs sin detener el contenedor.

4. Abre [la aplicación](http://localhost:5173) y [Django Admin](http://localhost:8000/admin/). Si necesitas una cuenta administradora:

   ```powershell
   docker compose exec -w /app/backend app python manage.py createsuperuser
   ```

5. En Admin → **Service rules**, crea una **Configuración de servicio** para la sede. Activa `Validar cobertura` e indica `Max pedidos activos`. Crea al menos una **Zona de cobertura** con sede, nombre, latitud, longitud, radio y estado activo. Para operación real, usa los datos de esa sede.

6. Detén la aplicación con `docker compose down`.

Las migraciones de esta entrega agregan una columna nullable y tres tablas, conservando inventario y pedidos. Las tablas nuevas habilitan RLS; Django accede mediante la conexión PostgreSQL del backend. No requieren borrar tablas, ejecutar SQL manual, usar `--fake` ni modificar migraciones anteriores. Ante un historial diferente en la base del equipo, compara `showmigrations` y el plan antes de integrar.

Si tu base todavía está antes de `orders.0016_horario_semanal_y_sede_activa`, ten en cuenta que esa migración **ya presente en main** activa las sedes y establece miércoles a domingo de 16:00 a 23:00. Revisa el plan y los horarios con el equipo antes de aplicarla a una base compartida. Esta entrega continúa desde esa migración y no la modifica.

## 4. Demo de las cuatro historias

En una base de ensayo con las migraciones aplicadas:

```powershell
$claveDemoS3 = Read-Host 'Elige una contraseña temporal de al menos 12 caracteres'
docker compose exec -e "DOMI_DEMO_PASSWORD=$claveDemoS3" -w /app/backend app python manage.py seed_sprint3_demo
Remove-Variable claveDemoS3
```

Repetir `seed_sprint3_demo` conserva contraseñas, cantidades y configuraciones existentes; no reinicia la demo. Este comando es independiente de `seed_demo`: el comando antiguo de main desactiva el catálogo anterior, por lo que no debe usarse para preparar estos escenarios sobre datos que quieras conservar.

| Cuenta o dato | Uso |
| --- | --- |
| `s3.operador` | Operador de Demo S3 Centro; contraseña elegida arriba. |
| `s3.cliente@example.org` | Cliente demo; la misma contraseña inicial. |
| **Demo S3 Centro** | Capacidad 5. Pizza S3 Centro: 6 unidades, mínimo 10, máximo 100. |
| **Demo S3 Saturada** | Capacidad 1 y un pedido pendiente que ocupa el cupo. |
| Punto dentro de ambas zonas | Latitud `3.451600`, longitud `-76.532000`; radio demo 4 km. |
| Punto fuera de ambas zonas | Latitud `4.711000`, longitud `-74.072000`. |

Las sedes demo atienden todos los días de 00:00 a 23:59, hora de Colombia. Puedes ajustar el horario si haces la prueba durante el minuto restante.

### B12 y B15

1. Entra con `s3.operador` → **Panel operador → Notificaciones**. Debe aparecer Pizza S3 Centro, Demo S3 Centro, cantidad 6 y mínimo 10.
2. Pulsa **Reabastecer inventario → Editar**. Modifica cantidad a `30` y guarda. Recarga: conserva 30 y muestra la fecha.
3. Vuelve a Notificaciones: desapareció la alerta. Cambia cantidad a `3` para repetir. Prueba `0`, negativos y mínimo superior al máximo. Los inválidos no se guardan.
4. Abre el mismo registro en dos pestañas. Guarda una. La segunda rechaza su versión antigua sin sobrescribir la primera; cierra y vuelve a abrir el formulario.

### E11

1. En otra sesión, entra con `s3.cliente@example.org`, selecciona **Demo S3 Centro**, agrega su pizza y pulsa **Continuar pedido**.
2. Cambia dirección e introduce el punto fuera de zona. Aparece el aviso y Confirmar queda deshabilitado.
3. Corrige dirección y coordenadas al punto de Cali. Tras verificar, Confirmar se habilita. El carrito permanece y se crea el pedido.
4. Si se deniega la ubicación actual, introduce coordenadas manualmente. La geolocalización del navegador necesita permiso y HTTPS o localhost.

### E13

1. Selecciona **Demo S3 Saturada**, agrega su pizza y continúa con dirección y coordenadas válidas.
2. Aparece capacidad alcanzada; Confirmar está deshabilitado y se ofrece **Ver menú de Demo S3 Centro** mientras tenga capacidad.
3. Pulsa la alternativa: carga su menú. Al regresar a la sede saturada, conserva su carrito.
4. Para probar ausencia de alternativas, establece capacidad 0 en Demo S3 Centro desde Admin. Reconsulta: informa que no hay otra sede disponible. Después restaura 5.
5. Cancelar o entregar el pedido de Demo S3 Saturada libera el cupo. Reconsulta o espera la actualización de 15 segundos.

## 5. Contratos de integración

`POST /api/orders/availability/`: autenticado, sin modificar datos. Entrada:

```json
{"sede":1,"direccion_entrega":"Dirección de entrega","latitud_entrega":"3.451600","longitud_entrega":"-76.532000"}
```

Las coordenadas son opcionales cuando la sede no exige cobertura. Deben venir ambas y estar en rangos válidos. Respuesta de negocio HTTP 200:

```json
{
  "disponible": false,
  "codigo": "CAPACIDAD_ALCANZADA",
  "detail": "Esta sede alcanzó su capacidad de pedidos. Intenta más tarde o elige otra sede disponible.",
  "sede": 1,
  "nombre_sede": "Centro",
  "requiere_ubicacion": true,
  "alternativas": [{"sede":2,"nombre_sede":"Norte"}]
}
```

Códigos: `DISPONIBLE`, `UBICACION_REQUERIDA`, `FUERA_DE_COBERTURA`, `COBERTURA_NO_CONFIGURADA`, `CAPACIDAD_ALCANZADA`, `FUERA_DE_HORARIO`. Entradas mal formadas: HTTP 400.

Los POST de creación en `/api/orders/` y `/api/management/orders/` revalidan bajo bloqueo de la sede. Un rechazo por las reglas nuevas devuelve **409 con la misma estructura**. El control previo de horario conserva su respuesta existente. El detalle expone `latitud_entrega` y `longitud_entrega` guardadas.

`PATCH /api/management/inventory/{id}/`: campo opcional `version`, tomado de `actualizado_en` del GET. El frontend siempre lo envía, incluso `null` para filas antiguas. Se compara bajo bloqueo y responde 409 si cambió. Consumidores anteriores sin versión conservan compatibilidad. Ventas, cancelaciones y ediciones actualizan la fecha desde el modelo.

`GET /api/management/inventory/alerts/` conserva su contrato; se muestra también `nombre_sede`. Se mantienen los permisos existentes de operador y administrador.

## 6. Pruebas automáticas

Requieren Python 3.12, Node 24 y PostgreSQL de ensayo con permiso `CREATEDB`. Exigen `DOMI_TEST_DATABASE_URL`, separada de `DATABASE_URL`. Ejemplo en PowerShell con Docker:

```powershell
$claveQA = [guid]::NewGuid().ToString('N')
docker run --rm -d --name domi-sprint3-qa -p 127.0.0.1:55432:5432 -e POSTGRES_USER=domi_test -e "POSTGRES_PASSWORD=$claveQA" postgres:17
docker exec domi-sprint3-qa pg_isready -U domi_test -d postgres
$env:DOMI_TEST_DATABASE_URL = "postgresql://domi_test:${claveQA}@127.0.0.1:55432/postgres?sslmode=disable"
python -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
$env:DOMI_PYTHON = (Resolve-Path backend/.venv/Scripts/python.exe).Path
& $env:DOMI_PYTHON backend/manage.py test service_rules orders.tests.test_inventory orders.tests.test_sprint2 --settings=config.test_settings --noinput
cd frontend
npm ci
npm test
npm run test:components -- tests/components/sprint3-cliente.test.jsx tests/components/sprint3-inventario.test.jsx tests/components/pedidos-cliente.test.jsx tests/components/pedido-operador.test.jsx tests/components/app-session.test.jsx
$env:DOMI_E2E_WEB_PORT = '5174'
npm run test:integration
npm run build
npx playwright install chromium
npm run test:e2e -- sprint3.spec.js
cd ..
docker stop domi-sprint3-qa
```

Espera `accepting connections` antes de ejecutar las pruebas. Integración y Playwright crean y eliminan sus propias bases temporales y levantan Django/Vite automáticamente. El puerto 5174 del ejemplo evita el 5173 de la demo.

## 7. Resultados y límites

Verificación del 2 de diciembre de 2026:

- **38 pruebas dirigidas de Django aprobadas** con PostgreSQL 17.12: inventario, stock, reglas, migración desde `main`, RLS, repetición de demo y concurrencia por el último cupo.
- **31 pruebas de componentes y 8 unitarias JavaScript aprobadas**. Compilación Vite aprobada.
- **3 recorridos de integración aprobados** con React completo en jsdom y Django/PostgreSQL reales, sin simular respuestas: login, inventario/alertas, cobertura/corrección/confirmación y capacidad/alternativa. No verifican diseño visual.
- La suite ampliada ejecuta **130 pruebas** y conserva **6 fallos y 2 errores reproducidos en una copia limpia de main** (112 pruebas): timestamps de estados; dos de categorías; dos de modificación de documento del cliente; una de CLIENTE-FINAL; y dos errores de `seed_demo` por la ciudad Cali duplicada. Se corrigió únicamente la limpieza de las pruebas antiguas de migración para que restauren el esquema actual al terminar y no afecten las siguientes pruebas. Las aserciones de negocio no se modificaron.
- La suite global de componentes conserva un fallo previo de carga en `tests/components/sprint1.test.jsx`: tiene una importación inválida de `../api.js`. Las cinco suites dirigidas de arriba funcionan.
- **Playwright pendiente de ejecución en tu equipo:** se incluyeron cuatro recorridos en 360/390 y 1366 px, pero Chromium no arrancó aquí por la restricción de sockets Unix (`Operation not permitted`). No se reportan como aprobados ni se afirma revisión visual.
- Se probó PostgreSQL local de ensayo. No se conectó a Supabase del equipo ni se ejecutó Docker aquí. El despliegue usa las migraciones y variables PostgreSQL existentes; su comprobación final requiere las credenciales y el entorno del equipo.

## 8. Integrar la entrega en Git

**Estado de publicación:** la implementación y el commit están preparados localmente. GitHub rechazó la escritura del conector con HTTP 403 (`Resource not accessible by integration`); el entorno de Git tampoco tiene una sesión autenticada. No se creó una rama remota ni un pull request, y `main` permanece sin cambios.

El ZIP permite ejecutar el proyecto sin Git. El parche `DomiPedidosX_Sprint3_Emanuel.patch` contiene los cambios frente a `main` en `da12165bbecd50cd0c3e0523d6571d03b59d7202`. Para integrarlo, descarga el parche en la carpeta superior a una copia limpia del repositorio y ejecuta desde el repositorio:

```powershell
git status
git fetch origin
git switch -c emmanuel/sprint-3 da12165bbecd50cd0c3e0523d6571d03b59d7202
git apply --check ..\DomiPedidosX_Sprint3_Emanuel.patch
git apply ..\DomiPedidosX_Sprint3_Emanuel.patch
git diff --stat
git add README.md backend docs frontend
git commit -m "Implementar HU-B12, HU-B15, HU-E11 y HU-E13 de Emanuel"
git push -u origin emmanuel/sprint-3
```

Ajusta la ruta del parche si lo guardaste en otra carpeta. Si ya existe una rama con ese nombre, elige otro nombre libre. Si tienes cambios locales, consérvalos en su rama antes de comenzar; no uses `reset --hard`. Mantén tu `.env` local. El `push` requiere iniciar sesión con tu cuenta de GitHub y tener acceso de escritura al repositorio.

Si `main` avanzó después del commit base, integra sus cambios en tu rama y repite las pruebas antes de abrir el pull request. La revisión y la fusión en `main` quedan a criterio del equipo. Después de aplicar la entrega, reconstruye el contenedor y revisa/aplica las migraciones como indica la sección 3. El comando demo y la configuración de las zonas no se ejecutan automáticamente al arrancar.
