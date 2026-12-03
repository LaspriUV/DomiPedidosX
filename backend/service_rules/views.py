from rest_framework.generics import GenericAPIView
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema

from .availability import disponibilidad
from .serializers import DisponibilidadRespuestaSerializer, DisponibilidadSerializer


class DisponibilidadPedidoView(GenericAPIView):
    serializer_class = DisponibilidadSerializer

    @extend_schema(tags=["Disponibilidad"], responses={200: DisponibilidadRespuestaSerializer})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        return Response(disponibilidad(data["sede"], data.get("latitud_entrega"), data.get("longitud_entrega")))
