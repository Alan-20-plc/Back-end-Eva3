# BuildCorp Enterprise — Arquitectura Distribuida Desacoplada

Plataforma de gestión de activos, herramientas, contratistas, préstamos y mantenimientos para **BuildCorp Enterprise**, refactorizada desde un monolito Django hacia una **arquitectura distribuida desacoplada** lista para AWS.

## Arquitectura del Sistema

- **Backend API RESTful (`/buildcorp_core`, `/gestion_activos`)**: Django 6 + Django REST Framework + SimpleJWT (`Bearer` tokens), CORS (`django-cors-headers`), Gunicorn y soporte nativo para **Amazon RDS (PostgreSQL)** y **Amazon S3 (`django-storages`)**.
- **Frontend Desacoplado (`/frontend`)**: Aplicación estática HTML5 + Bootstrap 5 + JavaScript (`frontend/js/api.js`) que consume el backend 100% vía JSON, lista para ejecutarse en una instancia EC2 independiente o detrás de **Amazon API Gateway**.

---

## 1. Instalación Local (Desarrollo)

1. Clonar el repositorio y entrar al directorio del proyecto:
   ```bash
   cd "Back end Eva3"
   ```
2. Crear y activar entorno virtual e instalar dependencias:
   ```bash
   python -m venv venv
   # Windows PowerShell:
   .\venv\Scripts\Activate.ps1
   # Linux / macOS:
   source venv/bin/activate

   pip install -r requirements.txt
   ```
3. Configurar variables de entorno:
   ```bash
   cp .env.example .env
   ```
   Edita `.env` con tu `SECRET_KEY`. Si no defines `DB_HOST`, Django utilizará `db.sqlite3` automáticamente para desarrollo local.
4. Ejecutar migraciones y verificar el proyecto:
   ```bash
   python manage.py migrate
   python manage.py check
   ```
5. Levantar ambos servidores en terminales separadas:
   - **Backend (puerto 8000)**:
     ```bash
     python manage.py runserver 8000
     ```
   - **Frontend estático (puerto 5500)**:
     ```bash
     cd frontend
     python -m http.server 5500
     ```
   Luego abre `http://127.0.0.1:5500/login.html` en tu navegador.

---

## 2. Variables de Entorno (RDS, S3 y Seguridad)

Todas las credenciales se cargan mediante `python-decouple` desde `.env` o variables de entorno del sistema (sin secretos hardcodeados).

| Variable | Descripción | Ejemplo |
|---|---|---|
| `SECRET_KEY` | Clave secreta criptográfica de Django | `django-insecure-...` (usar clave segura en prod) |
| `DEBUG` | Modo depuración (`False` en producción) | `False` |
| `ALLOWED_HOSTS` | Hosts permitidos separados por coma | `api.buildcorp.cl,54.x.x.x` |
| `CORS_ALLOWED_ORIGINS` | Orígenes permitidos para el Frontend | `http://54.y.y.y,https://app.buildcorp.cl` |
| `DB_HOST` | Endpoint de **Amazon RDS PostgreSQL** (vacío = SQLite local) | `buildcorp-db.xxx.us-east-1.rds.amazonaws.com` |
| `DB_NAME` | Nombre de la base de datos RDS | `buildcorp_db` |
| `DB_USER` | Usuario de PostgreSQL | `postgres` |
| `DB_PASSWORD` | Contraseña de PostgreSQL | `******` |
| `DB_PORT` | Puerto PostgreSQL | `5432` |
| `DB_SSLMODE` | Modo SSL requerido por RDS | `require` |
| `AWS_STORAGE_BUCKET_NAME` | Nombre del bucket **Amazon S3** (activa `django-storages` con SSE-S3 y `AWS_DEFAULT_ACL=None`) | `buildcorp-activos-media` |
| `AWS_S3_REGION_NAME` | Región AWS del bucket S3 | `us-east-1` |
| `AWS_ACCESS_KEY_ID` | Credencial IAM (opcional si la EC2 usa IAM Role) | `AKIA...` |
| `AWS_SECRET_ACCESS_KEY` | Secreto IAM (opcional si la EC2 usa IAM Role) | `******` |

---

## 3. Despliegue en AWS (2 Instancias EC2)

### Instancia EC2 #1 — Backend Django (Gunicorn + Nginx)
1. Instalar Python 3, `pip`, `venv` y `nginx`.
2. Clonar repositorio, crear `.env` apuntando a **Amazon RDS** (`DB_HOST=...`, `DB_SSLMODE=require`) y **Amazon S3** (`AWS_STORAGE_BUCKET_NAME=...`), e incluir la IP/dominio de la EC2 #2 en `CORS_ALLOWED_ORIGINS`.
3. Ejecutar migraciones y recolectar estáticos:
   ```bash
   python manage.py migrate
   python manage.py collectstatic --noinput
   ```
4. Iniciar Gunicorn (idealmente como servicio `systemd`):
   ```bash
   gunicorn buildcorp_core.wsgi:application --bind 0.0.0.0:8000 --workers 3
   ```
5. Configurar Nginx como reverse proxy hacia `127.0.0.1:8000` (y/o exponer a través de **Amazon API Gateway** con rate limiting).

### Instancia EC2 #2 — Frontend Desacoplado (Nginx)
1. Copiar únicamente la carpeta `frontend/` al servidor (ej. `/var/www/buildcorp-frontend/`).
2. En `frontend/js/api.js`, actualizar la constante `API_BASE_URL` con la URL de **Amazon API Gateway** o de la EC2 Backend:
   ```javascript
   const API_BASE_URL = 'https://tu-api-id.execute-api.us-east-1.amazonaws.com/prod';
   ```
3. Configurar Nginx para servir archivos estáticos desde `/var/www/buildcorp-frontend/` en el puerto `80` / `443`.

---

## 4. Tabla de Endpoints de la API REST

Todos los endpoints CRUD requieren cabecera `Authorization: Bearer <access_token>`.

| Método | Endpoint | Acceso | Descripción |
|---|---|---|---|
| `POST` | `/api/registro/` | Público (`AllowAny`) | Registro de usuario (hasher PBKDF2 de Django) |
| `POST` | `/api/token/` | Público | Login JWT: retorna `access` y `refresh` |
| `POST` | `/api/token/refresh/` | Público | Renueva el token `access` usando `refresh` |
| `GET, POST` | `/api/herramientas/` | `IsAuthenticated` | Listar y crear herramientas |
| `GET, PUT, PATCH, DELETE` | `/api/herramientas/{id}/` | `IsAuthenticated` | Detalle, actualización y eliminación de herramienta |
| `GET, POST` | `/api/contratistas/` | `IsAuthenticated` | Listar y crear contratistas |
| `GET, PUT, PATCH, DELETE` | `/api/contratistas/{id}/` | `IsAuthenticated` | Detalle, actualización y eliminación de contratista |
| `GET, POST` | `/api/prestamos/` | `IsAuthenticated` | Listar y crear préstamos (valida morosidad/disponibilidad y cambia herramienta a `EN_USO`) |
| `GET, PUT, PATCH, DELETE` | `/api/prestamos/{id}/` | `IsAuthenticated` | Detalle, actualización y eliminación de préstamo |
| `POST` | `/api/prestamos/{id}/devolver/` | `IsAuthenticated` | Registra devolución, firma digital, libera herramienta a `DISPONIBLE` y actualiza morosidad |
| `GET, POST` | `/api/mantenimientos/` | `IsAuthenticated` | Listar y agendar mantenimientos |
| `GET, PUT, PATCH, DELETE` | `/api/mantenimientos/{id}/` | `IsAuthenticated` | Detalle, completar (`PATCH fecha_fin`) y eliminar mantenimiento |
| `GET` | `/api/docs/` | Público | Documentación interactiva Swagger UI (`drf-yasg`) |
