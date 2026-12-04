# DomiPedidosX

DomiPedidosX es una aplicación web para gestionar pedidos y domicilios de un restaurante con múltiples sedes. Integra la experiencia del cliente con las tareas de los operadores, el personal de cocina, los repartidores y los administradores.

El proyecto se desarrolla de forma colaborativa como parte de un curso académico.

## Funcionalidades principales

- Registro de clientes, inicio de sesión, recuperación de contraseña y gestión de cuentas.
- Consulta del menú, categorías, productos y promociones por sede.
- Carrito de compras, creación de pedidos, cancelación según su estado y consulta del historial.
- Registro de pedidos por operadores y seguimiento de su preparación y entrega.
- Tablero de cocina, asignación de repartidores, notificaciones y calificación del servicio de reparto.
- Gestión de productos, inventario y personal, con permisos según el rol.
- Validación de horarios de atención, cobertura y capacidad de las sedes.
- Panel administrativo con indicadores, búsqueda de pedidos y clientes, y reportes de ventas y reparto.

## Tecnologías

- **Frontend:** React y Vite.
- **Backend:** Python, Django y Django REST Framework.
- **Base de datos:** PostgreSQL, con configuración para Supabase.
- **Autenticación:** JSON Web Tokens (JWT).
- **Entorno de ejecución:** Docker y Docker Compose.

## Organización del proyecto

- `frontend/`: interfaz web, componentes y pruebas del cliente.
- `backend/`: API, lógica de negocio, modelos, migraciones y pruebas del servidor.
- `docs/`: documentación técnica, guías de desarrollo y despliegue.
- `Dockerfile` y `compose.yaml`: configuración del entorno con Docker.
- `.env.example`: plantilla de variables de entorno.

## Ejecución local con Docker

Se requiere Git, Docker con Docker Compose y acceso a una base de datos PostgreSQL.

1. Clonar el repositorio:

   ```bash
   git clone https://github.com/juanjk25/DomiPedidosX.git
   cd DomiPedidosX
   ```

2. Copiar `.env.example` como `.env` y configurar las variables del entorno, especialmente `DATABASE_URL` y `DJANGO_SECRET_KEY`.

3. Iniciar la aplicación:

   ```bash
   docker compose up --build
   ```

Al iniciar, se aplican las migraciones a la base de datos configurada.

- **Aplicación web:** http://localhost:5173
- **API:** http://localhost:8000/api/
- **Administración de Django:** http://localhost:8000/admin/

## Documentación y colaboración

El desarrollo se organiza mediante historias de usuario y sprints. Este repositorio reúne los aportes del equipo al frontend, backend, base de datos, pruebas y documentación.
