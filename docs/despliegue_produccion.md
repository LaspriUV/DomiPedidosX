# DomiPedidosX — Guía de Despliegue en Producción (HU-H5)

Este documento describe la arquitectura de producción, los archivos de automatización incluidos en el repositorio y los pasos para desplegar **DomiPedidosX** de forma pública mediante **Render**, **Vercel** (opcional para frontend) y **Supabase (PostgreSQL)**.

---

## 1. Arquitectura de Producción

```mermaid
flowchart LR
    U["Usuario (Navegador Web / Móvil)"] -->|HTTPS| FE["Frontend (React + Vite)<br/>Render Static Site o Vercel"]
    FE -->|HTTPS JSON + JWT| BE["Backend API (Django + Gunicorn + WhiteNoise)<br/>Render Web Service"]
    BE -->|SSL/TLS| DB[("Base de Datos PostgreSQL<br/>Supabase")]
    BE -->|SMTP TLS| MAIL["Servidor SMTP<br/>(Correos HU-A7, HU-G2, HU-G4)"]
```

### Archivos de Infraestructura y Automatización Incluidos
| Archivo | Propósito |
|---|---|
| `render.yaml` | Blueprint de Render que aprovisiona automáticamente el Web Service del backend y el Static Site del frontend con migraciones pre-despliegue y health check (`/api/health/`). |
| `backend/config/production.py` | Configuración endurecida para producción (`DEBUG=False`, HTTPS obligatorio, `SECURE_HSTS_SECONDS`, cookies seguras y estáticos con WhiteNoise). |
| `backend/requirements-production.txt` | Dependencias de producción (`gunicorn`, `whitenoise`, además de `requirements.txt`). |
| `frontend/vercel.json` | Reglas de reescritura SPA (`/* -> /index.html`) para despliegue alternativo del frontend en Vercel. |
| `.github/workflows/ci.yml` | Pipeline de Integración Continua en GitHub Actions que ejecuta migraciones, chequeos Django, pruebas unitarias y funcionales contra PostgreSQL 17 con cobertura y compilación de producción de React. |

---

## 2. Variables de Entorno Requeridas

### Backend (`domipedidosx-api` en Render)
| Variable | Ejemplo / Valor | Descripción |
|---|---|---|
| `DJANGO_SETTINGS_MODULE` | `config.production` | Activa la configuración segura de producción. |
| `DJANGO_DEBUG` | `false` | Desactiva trazas de depuración en producción. |
| `DJANGO_SECRET_KEY` | *(clave aleatoria >= 50 caracteres)* | Generada automáticamente por Render o con `python -c "import secrets; print(secrets.token_urlsafe(64))"`. |
| `DATABASE_URL` | `postgresql://postgres.<ref>:<pass>@<host>:5432/postgres?sslmode=require` | URI de **Session Pooler** de Supabase (IPv4 compatible). |
| `DJANGO_ALLOWED_HOSTS` | `domipedidosx-api.onrender.com` | Dominio público del backend (sin `https://`). |
| `CORS_ALLOWED_ORIGINS` | `https://domipedidosx-web.onrender.com` | Origen HTTPS exacto del frontend (sin `/` final). |
| `FRONTEND_URL` | `https://domipedidosx-web.onrender.com` | URL usada para enlaces de recuperación de contraseña. |
| `EMAIL_BACKEND` | `django.core.mail.backends.smtp.EmailBackend` | Backend SMTP real para correos de pedidos y repartidores. |
| `EMAIL_HOST` | `smtp.gmail.com` / proveedor SMTP | Host del servidor de correo. |
| `EMAIL_PORT` | `587` | Puerto STARTTLS. |
| `EMAIL_HOST_USER` | `notificaciones@tudominio.com` | Cuenta SMTP emisora. |
| `EMAIL_HOST_PASSWORD` | *(App Password / API Key)* | Secreto SMTP (nunca subir al repositorio). |
| `DEFAULT_FROM_EMAIL` | `DomiPedidosX <notificaciones@tudominio.com>` | Remitente visible en los correos. |

### Frontend (`domipedidosx-web` en Render o Vercel)
| Variable | Ejemplo / Valor | Descripción |
|---|---|---|
| `VITE_API_URL` | `https://domipedidosx-api.onrender.com/api` | URL base pública de la API Django (incluye `/api`). |

---

## 3. Pasos de Despliegue Automatizado con Blueprint (`render.yaml`)

1. **Preparar Supabase:**
   * Crea o abre el proyecto de producción en [Supabase](https://supabase.com/).
   * Ve a **Connect → Session Pooler (puerto 5432)** y copia la URI de PostgreSQL con `sslmode=require`.
2. **Desplegar en Render (1 clic mediante `render.yaml`):**
   * Inicia sesión en [Render](https://render.com/).
   * Selecciona **New → Blueprint** y conecta el repositorio `juanjk25/DomiPedidosX` (rama `main`).
   * Render detectará `render.yaml` y creará automáticamente ambos servicios:
     * **`domipedidosx-api`** (Web Service Python 3.12 con `gunicorn`, `collectstatic` y `preDeployCommand: python manage.py migrate --noinput`).
     * **`domipedidosx-web`** (Static Site Node 24 con `npm ci && npm run build` y rewrite SPA).
   * Completa las variables marcadas `sync: false` (`DATABASE_URL`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `FRONTEND_URL`, `VITE_API_URL` y credenciales SMTP).
   * Presiona **Apply** para iniciar el despliegue automático.
3. **Alternativa de Frontend en Vercel:**
   * En [Vercel](https://vercel.com/), importa el repositorio, selecciona Root Directory `frontend`, configura `VITE_API_URL=https://domipedidosx-api.onrender.com/api` y despliega. `frontend/vercel.json` asegura que todas las rutas SPA funcionen al recargar.

---

## 4. Verificación Post-Despliegue

Una vez los servicios figuren como **Live**:
1. **Salud del Backend y Base de Datos:**
   * Abrir `https://<TU-API>/api/health/` → debe retornar `200 OK` con `{"status": "ok", "database": "ok"}`.
2. **Documentación OpenAPI / Swagger:**
   * Abrir `https://<TU-API>/api/docs/` o consultar `https://<TU-API>/api/branches/`.
3. **Chequeo de seguridad de Django en producción:**
   ```bash
   DJANGO_SETTINGS_MODULE=config.production python manage.py check --deploy
   ```
4. **Datos iniciales (solo primera vez en base vacía):**
   ```bash
   python manage.py seed_demo
   python manage.py createsuperuser
   ```
5. **Validación en Frontend público:**
   * Abrir la URL HTTPS del frontend, registrar/iniciar sesión, cargar menú, crear pedido y recargar una ruta interna (ej. `/mi-cuenta`) para confirmar que el rewrite SPA responde sin `404`.

---

## 5. Integración Continua (GitHub Actions)

Cada `push` o `Pull Request` hacia `main`, `develop` o ramas `sprint-*` dispara automáticamente el flujo `.github/workflows/ci.yml`:
* Levanta un servicio **PostgreSQL 17** limpio.
* Ejecuta `manage.py check` y `manage.py makemigrations --check --dry-run`.
* Corre la suite de pruebas unitarias y funcionales del backend midiendo cobertura con `coverage`.
* Ejecuta pruebas unitarias y compilación de producción (`npm run build`) del frontend.
