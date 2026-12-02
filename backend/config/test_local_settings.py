"""
Configuración auxiliar para ejecutar pruebas unitarias y funcionales en local
sin requerir un servidor PostgreSQL ni conectarse a la base compartida.
Para pruebas con PostgreSQL real (CI / QA), usar config.test_settings.
"""
import os

os.environ.setdefault("DOMI_TEST_DATABASE_URL", "postgresql://local:local@127.0.0.1:5432/local")

from .settings import *  # noqa: E402,F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}
# order_entry/0001_initial usa ENABLE ROW LEVEL SECURITY (específico de PostgreSQL).
# En SQLite local sincronizamos order_entry directo desde sus modelos manteniendo
# todas las migraciones de orders activas.
MIGRATION_MODULES = {
    "order_entry": None,
}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
SECRET_KEY = "isolated-local-test-only-key-not-for-deployment-2026"
ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]
