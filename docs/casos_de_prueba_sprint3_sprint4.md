# Documento de Casos de Prueba y Resultados — Sprint 3 y Sprint 4 (HU-H3)

**Proyecto:** DomiPedidosX  
**Módulo evaluado:** Backend (`orders` y `order_entry` — Django 5.2 + Django REST Framework)  
**Responsable:** William David Hernandez  
**Fecha de ejecución:** 2026-12-02  
**Comando de reproducción (local aislado):**
```powershell
cd backend
.\.venv\Scripts\coverage.exe run --source=orders,order_entry manage.py test `
  orders.tests.test_sprint2 `
  orders.tests.test_sprint3_sprint4 `
  orders.tests.test_functional_flows `
  orders.tests.test_kitchen_queue `
  orders.tests.test_inventory `
  orders.tests.tests_delivery_assignment `
  orders.tests.test_manejo_personal `
  --settings=config.test_local_settings
.\.venv\Scripts\coverage.exe report --omit="*/migrations/*,*/tests/*,*/tests.py,*/management/*"
```
*(En CI / QA con PostgreSQL 17, el flujo `.github/workflows/ci.yml` ejecuta las mismas suites usando `--settings=config.test_settings` y `DOMI_TEST_DATABASE_URL`).*

---

## 1. Resumen Ejecutivo de Resultados

| Métrica | Resultado Obtenido | Criterio DoD (HU-H3) | Estado |
|---|---:|---|:---:|
| Total de pruebas ejecutadas | **49** | Pruebas unitarias y funcionales ejecutadas | ✅ |
| Pruebas aprobadas (`OK`) | **49 / 49 (100%)** | Sin fallos ni errores | ✅ |
| Tiempo de ejecución | **0.820 s** | Ejecución reproducible y rápida | ✅ |
| Cobertura total de backend | **85%** (2.360 sentencias) | **> 80%** en funcionalidades críticas | ✅ |
| `manage.py check` | 0 incidencias | Sin errores de configuración | ✅ |
| `makemigrations --check --dry-run` | `No changes detected` | Migraciones sincronizadas | ✅ |

---

## 2. Cobertura por Módulo Crítico del Backend

| Módulo | Sentencias | No cubiertas | Cobertura |
|---|---:|---:|---:|
| `orders/capacity_service.py` (HU-E1, HU-E3) | 53 | 1 | **98%** |
| `orders/models.py` | 334 | 13 | **96%** |
| `orders/kitchen_views.py` | 27 | 1 | **96%** |
| `order_entry/views.py` | 40 | 3 | **92%** |
| `orders/capacity_views.py` (HU-E1, HU-E3) | 82 | 7 | **91%** |
| `orders/inventory_views.py` | 68 | 6 | **91%** |
| `orders/promotions_service.py` (HU-E10) | 41 | 4 | **90%** |
| `orders/promotion_views.py` (HU-E10) | 103 | 11 | **89%** |
| `orders/permissions.py` | 83 | 9 | **89%** |
| `orders/notifications.py` (HU-G2, HU-G4) | 63 | 8 | **87%** |
| `orders/delivery_views.py` (HU-G4, HU-D7) | 149 | 24 | **84%** |
| `orders/catalog_views.py` | 103 | 17 | **83%** |
| `orders/inventory_serializers.py` | 83 | 14 | **83%** |
| `orders/serializers.py` | 440 | 90 | **80%** |
| `order_entry/serializers.py` | 79 | 16 | **80%** |
| `orders/views.py` | 319 | 80 | **75%** |
| **TOTAL BACKEND** | **2.360** | **360** | **85%** |

---

## 3. Casos de Prueba Unitarios y de Integración (Sprint 3 y Sprint 4)

Archivo: `backend/orders/tests/test_sprint3_sprint4.py`

| ID Caso | Historia | Caso de Prueba | Entrada / Acción | Resultado Esperado | Resultado |
|---|---|---|---|---|:---:|
| CP-E1-01 | HU-E1 | `test_admin_crud_topes_de_capacidad` | Admin crea, consulta, actualiza (`PATCH`) y elimina (`DELETE`) tope en `/api/management/capacity-limits/`. | HTTP `201`, `200`, `200`, `204`; persistencia correcta en `TopeCapacidadSede`. | ✅ Aprobado |
| CP-E1-02 | HU-E1 | `test_validaciones_de_franja_y_solapamiento` | Admin envía `hora_fin <= hora_inicio` y una franja solapada en la misma sede; luego una contigua. | Rechaza inválidas/solapadas con HTTP `400`; acepta franja contigua (`201`). | ✅ Aprobado |
| CP-E1-03 | HU-E1 | `test_operador_solo_consulta_su_sede_y_no_puede_crear` | Operador lista topes y luego intenta `POST` un tope nuevo. | Solo ve su sede (`200`); creación rechazada con HTTP `403`. | ✅ Aprobado |
| CP-E3-01 | HU-E3 | `test_bloquea_pedido_al_superar_capacidad_y_sugiere_sede_y_franja` | Sede con tope=1 recibe 1er pedido, luego 2do pedido, luego consulta `/api/branches/<id>/capacity/` y cancela el 1ro. | 2do pedido bloqueado (`400`, `codigo=capacidad_alcanzada`) con `sedes_alternativas` y `proximas_franjas`; al cancelar se libera cupo y permite nuevo pedido (`201`). | ✅ Aprobado |
| CP-G2-01 | HU-G2 | `test_envia_correo_en_preparacion_y_entregado_pero_no_en_camino` | Cocina cambia pedido a `Preparando`, luego `En Camino`; repartidor cambia a `Entregado`. | Se envían 2 correos al cliente (en `Preparando` y en `Entregado`) con detalle del pedido y notificación in-app; `En Camino` no duplica correo. | ✅ Aprobado |
| CP-G2-02 | HU-G2 | `test_omite_correo_para_cliente_final_generico` | Pedido de `CLIENTE-FINAL` cambia a `Preparando`. | Transición exitosa (`200`) y 0 correos enviados a dirección genérica. | ✅ Aprobado |
| CP-G4-01 | HU-G4 | `test_asignacion_envia_notificacion_detallada_y_correo_al_repartidor` | Operador asigna pedido a repartidor vía `POST /api/pedidos/<id>/asignar/`; repartidor consulta `/api/notificaciones/` y `/api/repartidor/pedidos/`. | Se envía correo al repartidor y notificación con `detalle_pedido` completo; `/api/repartidor/pedidos/` muestra número, dirección, barrio, cliente, pago, observación y teléfono. | ✅ Aprobado |
| CP-E10-01 | HU-E10 | `test_contabiliza_usos_y_bloquea_al_alcanzar_cupo_diario` | Promoción vigente con `cupo_maximo_diario=2`; 2 pedidos exitosos, 3ro rechazado, cancelación libera 1 cupo, cambio de fecha reinicia cupo. | 2 usos permitidos (`201`), 3ro bloqueado (`400`), desaparece de `/api/promotions/` al agotarse, libera al cancelar y reinicia en nueva fecha. | ✅ Aprobado |
| CP-E10-02 | HU-E10 | `test_rechaza_promocion_vencida_o_de_otra_sede` | Cliente valida código de promoción vencida y código de otra sede en `/api/promotions/validate/`. | Ambos rechazados con HTTP `400`. | ✅ Aprobado |
| CP-H5-01 | HU-H5 | `test_health_check_ok` | `GET /api/health/` sin autenticación. | HTTP `200` con `{"status": "ok", "database": "ok"}`. | ✅ Aprobado |

---

## 4. Casos de Prueba Funcionales de Flujos Principales (End-to-End Backend)

Archivo: `backend/orders/tests/test_functional_flows.py`

| ID Caso | Flujo Funcional | Descripción del Escenario | Resultado |
|---|---|---|:---:|
| CF-01 | Compra completa + Cocina + Despacho + Entrega | Registro cliente → Login JWT → Menú → Carrito (HU-C2) → Pedido con promoción (HU-B14, HU-E10) → Cola cocina → `Preparando` + correo (HU-G2) → Bloqueo de cancelación (HU-C7) → `En Camino` → Asignación repartidor + correo/notificación (HU-G4) → `Entregado` + correo (HU-G2). | ✅ Aprobado |
| CF-02 | Cancelación temprana y restauración de recursos | Pedido agota stock y cupo de promoción → Nuevo pedido bloqueado → Cancelación en estado `Pendiente` (HU-C6) → Restaura stock e inventario y libera cupo de promoción para nuevo pedido. | ✅ Aprobado |
| CF-03 | Saturación de capacidad y desvío a sede alternativa | Admin configura tope=1 en Sede A (HU-E1) → Pedido 1 satura Sede A → Pedido 2 bloqueado con sugerencia de Sede B (HU-E3) → Cliente crea pedido exitoso en Sede B sugerida. | ✅ Aprobado |
| CF-04 | Operación administrativa y pedido en mostrador | Admin registra trabajador (HU-A9) y ajusta horario (HU-E8) → Cliente usa perfil/carrito → Operador crea categoría/producto y pedido en mostrador (HU-C11) → Cliente consulta historial, detalle y estado. | ✅ Aprobado |
