# Desplegar DomiPedidosX en Vercel

Esta guía publica el frontend React/Vite y la API Django como **dos proyectos de Vercel** conectados al mismo repositorio. PostgreSQL se aloja por separado; estas instrucciones usan Supabase como ejemplo.

Vercel ejecuta Django como una Function de Python. El plan Hobby incluye cuotas de uso; consulta los [precios y límites actuales](https://vercel.com/pricing). La [guía oficial de Django en Vercel](https://vercel.com/docs/frameworks/full-stack/django) explica la detección del proyecto y sus límites.

## Antes de desplegar

- El repositorio debe estar en GitHub y accesible desde Vercel.
- Confirma que `backend/requirements.txt` incluya:

  ```text
  whitenoise==6.12.0
  ```

  `config.production` importa WhiteNoise y Vercel instala las dependencias desde `requirements.txt`. `requirements-production.txt` se usa para otros despliegues; no asumas que Vercel lo instala.
- Ten listo el URI PostgreSQL de producción de Supabase. En Supabase, abre **Connect** y copia el URI del **Transaction pooler** (puerto `6543`, SSL requerido). Este modo está pensado para funciones serverless que abren conexiones cortas. Evita el URI **Direct** si resuelve a IPv6 inaccesible desde la Function.
- No subas `.env`, contraseñas ni claves a GitHub. Las variables de `VITE_` se envían al navegador y no deben contener secretos.

## 1. Crear el proyecto del backend

1. En Vercel, selecciona **Add New → Project** e importa el repositorio.
2. Ponle un nombre, por ejemplo `domipedidosx-api`.
3. Configura **Root Directory** como `backend`.
4. Deja que Vercel detecte Django/Python. No configures un comando de inicio con Gunicorn: Vercel sirve Django como Function. Django define `STATIC_ROOT`, que Vercel usa para recopilar los archivos estáticos durante el despliegue.
5. Antes de desplegar, agrega estas variables en **Settings → Environment Variables**, al menos para **Production**:

   | Variable | Valor |
   | --- | --- |
   | `DJANGO_SETTINGS_MODULE` | `config.production` |
   | `DATABASE_URL` | URI PostgreSQL del Transaction pooler de Supabase, con SSL |
   | `DJANGO_SECRET_KEY` | Clave aleatoria de al menos 50 caracteres |
   | `DJANGO_ALLOWED_HOSTS` | Dominio de producción de la API, sin protocolo; por ejemplo `domipedidosx-api.vercel.app` |

   Genera una clave localmente, sin compartirla:

   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(64))"
   ```

   En la URI, codifica los caracteres especiales de la contraseña para que sea válida como URL. No incluyas `https://` ni una barra final en `DJANGO_ALLOWED_HOSTS`. Usa el dominio estable que aparece en **Settings → Domains**, no la URL temporal de un despliegue.

   La configuración de Django usa conexiones de vida corta, desactiva cursores del servidor y deshabilita las sentencias preparadas automáticas de Psycopg para ser compatible con el Transaction pooler compartido.

6. Pulsa **Deploy**. Confirma que el despliegue de la rama esperada termine en **Ready** y que su commit incluya `whitenoise` en `backend/requirements.txt`.

## 2. Aplicar las migraciones a PostgreSQL

Vercel no debe ejecutar las migraciones en cada build: aplícalas una vez, desde un entorno seguro, antes de probar la API. Configura temporalmente en tu terminal las variables de producción (`DATABASE_URL`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` y `DJANGO_SETTINGS_MODULE`) o usa el `.env` local ignorado por Git. En este repositorio Django carga `.env` desde la raíz.

Desde la carpeta `backend`, revisa el plan y confirma que apunta a la base de producción correcta:

```bash
DJANGO_SETTINGS_MODULE=config.production python manage.py migrate --plan
```

Si el plan es el esperado, aplica las migraciones:

```bash
DJANGO_SETTINGS_MODULE=config.production python manage.py migrate --noinput
```

No ejecutes estos comandos contra una base compartida sin revisar primero el plan y coordinarlo con su responsable.

## 3. Probar el backend

Abre la ruta de API:

```text
https://domipedidosx-api.vercel.app/api/branches/
```

Sustituye el dominio por el que aparezca en **Settings → Domains** si es diferente. La ruta debería responder con JSON y estado `200`. También puedes revisar `https://TU-DOMINIO-API/api/docs/`.

La raíz `https://TU-DOMINIO-API/` no tiene una vista definida en Django y puede devolver `404`; eso no demuestra por sí solo que la API esté caída.

## 4. Crear el proyecto del frontend

1. En Vercel, crea otro proyecto e importa el mismo repositorio.
2. Ponle un nombre, por ejemplo `domipedidosx-web`.
3. Configura:

   | Ajuste | Valor |
   | --- | --- |
   | Root Directory | `frontend` |
   | Framework Preset | `Vite` |
   | Install Command | `npm ci` |
   | Build Command | `npm run build` |
   | Output Directory | `dist` |

4. Antes del primer despliegue, agrega en **Environment Variables** para **Production**:

   | Variable | Valor |
   | --- | --- |
   | `VITE_API_URL` | `https://domipedidosx-api.vercel.app/api` |

   Reemplaza el dominio por el real si difiere. Esta variable es pública: define a qué API llama el navegador. Si cambias su valor, vuelve a desplegar el frontend para reconstruirlo.

5. Pulsa **Deploy** y copia el dominio de producción del frontend desde **Settings → Domains**.

La aplicación administra algunas rutas en el navegador. Prueba abrir y recargar una ruta interna directamente. Si Vercel devuelve `404` para esas rutas, configura un rewrite de `/(.*)` a `/` en el proyecto frontend.

## 5. Permitir que el frontend llame a Django

En el proyecto **del backend**, abre **Settings → Environment Variables** y agrega o actualiza, para **Production**:

| Variable | Valor |
| --- | --- |
| `CORS_ALLOWED_ORIGINS` | Origen HTTPS del frontend, por ejemplo `https://domipedidosx-web.vercel.app` |
| `FRONTEND_URL` | El mismo origen HTTPS del frontend |

Usa el dominio estable que aparece en Vercel, sin barra final. Si hay varios orígenes permitidos, sepáralos por coma. Guarda los cambios y vuelve a desplegar el backend. No agregues el dominio del frontend a `DJANGO_ALLOWED_HOSTS`: esa variable acepta el host de la API.

## 6. Verificación final

1. Confirma que ambos proyectos muestran un despliegue **Ready** en la rama prevista.
2. Abre `https://TU-DOMINIO-API/api/branches/` y confirma una respuesta JSON.
3. Abre el dominio del frontend e inicia sesión o carga una página que consulte la API.
4. Si el navegador muestra un error de CORS, verifica `CORS_ALLOWED_ORIGINS` y `FRONTEND_URL` en el backend. Luego redepliega el backend.

### Errores frecuentes

| Mensaje o síntoma | Qué revisar |
| --- | --- |
| `No module named 'whitenoise'` | Confirma WhiteNoise en `backend/requirements.txt` y que el commit con ese cambio sea el usado por el despliegue. |
| `Invalid HTTP_HOST header` o `DisallowedHost` | Añade el dominio estable de la API a `DJANGO_ALLOWED_HOSTS`, sin protocolo, y redepliega. |
| `EMAXCONNSESSION` o `max clients reached` | Usa el URI del Transaction pooler de Supabase en `DATABASE_URL` y confirma que el despliegue use la configuración actual de conexiones cortas. Revisa también los clientes activos en Supabase. |
| `Cannot assign requested address` con una IP IPv6 | Reemplaza el URI Direct de PostgreSQL por el URI del Transaction pooler IPv4 de Supabase en `DATABASE_URL`. |
| Error de tabla inexistente | Revisa que aplicaste las migraciones a la base indicada por `DATABASE_URL`. |
| `404` en `/` | Es normal si no hay una ruta raíz de Django. Prueba `/api/branches/`. |
| El frontend no puede llamar a la API | Comprueba `VITE_API_URL`, `CORS_ALLOWED_ORIGINS` y `FRONTEND_URL`; redepliega los proyectos tras cambiar sus variables. |

Al consultar los logs, verifica que pertenecen al despliegue más reciente y a la URL que estás probando. Los logs de URLs temporales o despliegues anteriores pueden mostrar errores ya corregidos.
