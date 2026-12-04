from django.urls import include, path
from rest_framework_simplejwt.views import TokenRefreshView

from order_entry.views import (
    CalificarRepartidorView,
    DetallePedidoClienteView,
    PedidoOperadorView,
)
from service_rules.views import DisponibilidadPedidoView
from .views import (
    BranchListView,
    CustomerListView,
    SedeHorarioView,
    MeView,
    CartView,
    CartItemAddView,
    CartItemDetailView,
    OrderListCreateView,
    CustomerOrderCancelView,
    OrderStatusView,
    RegisterView,
    PasswordChangeView,
    PasswordResetRequestView,
    PasswordResetConfirmView,
    TeamMemberStatusView,
    TeamMemberListCreateView,
    TeamMemberAuditListView,
    CustomTokenObtainPairView,
    HealthCheckView,
)
from .capacity_views import (
    BranchCapacityStatusView,
    CapacityLimitDetailView,
    CapacityLimitListCreateView,
)
from .promotion_views import (
    ManagedPromotionDetailView,
    ManagedPromotionListCreateView,
    PromotionValidateView,
    PublicPromotionListView,
)
from .kitchen_views import KitchenOrderQueueView
from .order_status_views import OrderStatusUpdateView

from .catalog_views import (
    PublicCategoryListView,
    PublicProductListView,
    ManagedProductListView,
    ManagedProductDetailView,
    ManagedCategoryListView,
    ManagedBranchListView,
    ManagedCategoryDetailView,
    InventoryAlertListView,
)
from .inventory_views import (
    ManagedInventoryListCreateView,
    ManagedInventoryDetailView,
    ManagedInventoryDisableView,
)
from .delivery_views import (
    AssignDeliveryView,
    AcceptCourierOrderView,
    CourierOrdersView,
    NotificationListView,
    NotificationReadView,
)
from .coverage_views import (
    ValidarCoberturaView,
    ZonaCoberturaDetailView,
    ZonaCoberturaListCreateView,
)
from .report_views import (
    CourierReportExportView,
    SalesReportExportView,
    SalesReportView,
)

urlpatterns = [
    path("", include("operations.urls")),
    path("health/", HealthCheckView.as_view(), name="health-check"),
    path("auth/login/", CustomTokenObtainPairView.as_view(), name="login"),
    path("auth/login", CustomTokenObtainPairView.as_view(), name="login-no-slash"),
    path("auth/register/", RegisterView.as_view(), name="register"),
    path("usuarios/", RegisterView.as_view(), name="customer-register"),
    path("auth/token/", CustomTokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("auth/password-change/", PasswordChangeView.as_view(), name="password-change"),
    path("auth/password-reset/", PasswordResetRequestView.as_view(), name="password-reset-request"),
    path("auth/password-reset/confirm/", PasswordResetConfirmView.as_view(), name="password-reset-confirm"),
    path("me/", MeView.as_view(), name="me"),
    path("customers/", CustomerListView.as_view(), name="customers"),
    path("branches/", BranchListView.as_view(), name="branches"),
    path("branches/<int:pk>/horario/", SedeHorarioView.as_view(), name="branch-schedule"),
    path("branches/<int:pk>/capacity/", BranchCapacityStatusView.as_view(), name="branch-capacity"),
    path("management/capacity-limits/", CapacityLimitListCreateView.as_view(), name="capacity-limits"),
    path("management/capacity-limits/<int:pk>/", CapacityLimitDetailView.as_view(), name="capacity-limit-detail"),
    path("promotions/", PublicPromotionListView.as_view(), name="public-promotions"),
    path("promotions/validate/", PromotionValidateView.as_view(), name="promotion-validate"),
    path("management/promotions/", ManagedPromotionListCreateView.as_view(), name="managed-promotions"),
    path("management/promotions/<int:pk>/", ManagedPromotionDetailView.as_view(), name="managed-promotion-detail"),
    path("categories/", PublicCategoryListView.as_view(), name="categories"),
    path("products/", PublicProductListView.as_view(), name="products"),
    path("management/branches/", ManagedBranchListView.as_view(), name="managed-branches"),
    path("management/categories/", ManagedCategoryListView.as_view(), name="managed-categories"),
    path("management/categories/<int:pk>/", ManagedCategoryDetailView.as_view(), name="managed-category"),
    path("management/products/", ManagedProductListView.as_view(), name="managed-products"),
    path("management/products/<int:pk>/", ManagedProductDetailView.as_view(), name="managed-product"),
    path("management/inventory/alerts/", InventoryAlertListView.as_view(), name="inventory-alerts"),
    path("cart/", CartView.as_view(), name="cart"),
    path("cart/items/", CartItemAddView.as_view(), name="cart-items"),
    path("cart/items/<int:producto_id>/", CartItemDetailView.as_view(), name="cart-item-detail"),
    path("management/inventory/", ManagedInventoryListCreateView.as_view(), name="managed-inventory"),
    path("management/inventory/<int:pk>/", ManagedInventoryDetailView.as_view(), name="managed-inventory-detail"),
    path("management/inventory/<int:pk>/disable/", ManagedInventoryDisableView.as_view(), name="managed-inventory-disable"),
    path("orders/availability/", DisponibilidadPedidoView.as_view(), name="order-availability"),
    path("orders/", OrderListCreateView.as_view(), name="orders"),
    path("orders/<int:pk>/", DetallePedidoClienteView.as_view(), name="customer-order-detail"),
    path("orders/<int:pk>/calificar-repartidor/", CalificarRepartidorView.as_view(), name="rate-order-courier"),
    path("management/orders/", PedidoOperadorView.as_view(), name="operator-order-create"),
    path("pedidos/cocina/", KitchenOrderQueueView.as_view(), name="kitchen-order-queue"),
    path("repartidor/pedidos/", CourierOrdersView.as_view(), name="courier-orders"),
    path("repartidor/pedidos/<int:pk>/aceptar/", AcceptCourierOrderView.as_view(), name="courier-order-accept"),
    path("pedidos/<int:pk>/estado/", OrderStatusUpdateView.as_view(), name="order-status-update"),
    path("pedidos/<int:pk>/asignar/", AssignDeliveryView.as_view(), name="order-assign-delivery"),
    path("notificaciones/", NotificationListView.as_view(), name="notifications-list"),
    path("notificaciones/<int:pk>/leer/", NotificationReadView.as_view(), name="notification-read"),
    path("orders/<int:pk>/cancel/", CustomerOrderCancelView.as_view(), name="order-cancel"),
    path("orders/<int:pk>/status/", OrderStatusView.as_view(), name="order-status"),
    path("team-members/", TeamMemberListCreateView.as_view(), name="team-members"),
    path("team-members/<int:pk>/status/", TeamMemberStatusView.as_view(), name="team-member-status"),
    path("team-members/audit/", TeamMemberAuditListView.as_view(), name="team-member-audit"),
    path("coverage/zones/",ZonaCoberturaListCreateView.as_view(),name="coverage-zones-list-create",),
    path("coverage/zones/<int:pk>/", ZonaCoberturaDetailView.as_view(),name="coverage-zones-detail",),
    path("coverage/validate/",ValidarCoberturaView.as_view(),name="coverage-validate",),
    path("management/reports/sales/", SalesReportView.as_view(), name="sales-report"),
    path("management/reports/sales/export/", SalesReportExportView.as_view(), name="sales-report-export"),
    path("management/reports/couriers/export/", CourierReportExportView.as_view(), name="couriers-report-export"),
]
