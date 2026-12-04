"""Servidor Playwright sobre una base PostgreSQL exclusiva de esta ejecución."""
import json
import os
import re
import sys
from datetime import time
from pathlib import Path

backend = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(backend))
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.test_settings'
import django
django.setup()
from django.db import connection
from django.conf import settings

name = os.environ.get('DOMI_E2E_NAME', '')
if not re.fullmatch(r'test_domi_e2e_[0-9a-f]{32}', name):
    raise SystemExit('Ejecuta el servidor desde Playwright para reservar una base temporal.')
if sys.argv[1:] == ['--cleanup']:
    from psycopg import sql
    with connection.cursor() as cursor:
        cursor.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))
    raise SystemExit(0)

settings.DATABASES['default'].setdefault('TEST', {})['NAME'] = name
connection.creation.create_test_db(verbosity=0, autoclobber=False)

def serve():
    from django.core.management import call_command
    from django.contrib.auth import get_user_model
    from django.contrib.auth.tokens import default_token_generator
    from django.utils.encoding import force_bytes
    from django.utils.http import urlsafe_base64_encode
    from orders.models import Cliente, CredencialCliente, PerfilPersonal, Sede
    call_command('seed_demo', verbosity=0)
    # Las sedes S3 están aisladas de los datos de los recorridos anteriores.
    os.environ['DOMI_DEMO_PASSWORD'] = 'ClavePrueba-489!'
    call_command('seed_sprint3_demo', verbosity=0)
    call_command('seed_sprint4_demo', verbosity=0)
    User = get_user_model()
    branch = Sede.objects.first()
    branch.horario_atencion_apertura = time(0, 0)
    branch.horario_atencion_cierre = time(23, 59)
    branch.dias_atencion = list(range(7))
    branch.save(update_fields=['horario_atencion_apertura', 'horario_atencion_cierre', 'dias_atencion'])
    operator = User.objects.create_user('operador', 'operador@example.org', 'ClavePrueba-489!', is_staff=True)
    PerfilPersonal.objects.create(usuario=operator, rol='operator', sede=branch)
    for index, email in enumerate(['cliente@example.org', 'reset@example.org']):
        user = User.objects.create_user(email, email, 'ClavePrueba-489!')
        profile = Cliente.objects.create(tipo_documento='CC', numero_documento=f'e2e-{index}', nombres='Cliente', apellidos='Prueba', correo_cliente=email, fecha_nacimiento='2000-01-01', direccion_residencia='Calle de prueba 12')
        CredencialCliente.objects.create(cliente=profile, usuario=user)
        if email == 'reset@example.org':
            data_dir = backend.parent / 'frontend' / '.e2e-data'
            data_dir.mkdir(exist_ok=True)
            (data_dir / 'reset-link.json').write_text(json.dumps({'uid': urlsafe_base64_encode(force_bytes(user.pk)), 'token': default_token_generator.make_token(user)}))
    from django.core.handlers.wsgi import WSGIHandler
    from django.core.servers.basehttp import ThreadedWSGIServer, WSGIRequestHandler
    settings.CORS_ALLOWED_ORIGINS = [f"http://127.0.0.1:{os.environ.get('DOMI_E2E_WEB_PORT', '5173')}"]
    with ThreadedWSGIServer(('127.0.0.1', 0), WSGIRequestHandler) as server:
        server.set_app(WSGIHandler())
        print(f'DOMI_READY={server.server_port}', flush=True)
        server.serve_forever()


serve()
