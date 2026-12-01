
from django.db import transaction
from django.shortcuts import get_object_or_404

from rest_framework import serializers, status
from rest_framework.permissions import (
    BasePermission,
    IsAuthenticated,
)
from rest_framework.response import Response
from rest_framework.views import APIView

from drf_spectacular.utils import (
    extend_schema,
    OpenApiResponse,
)

from .models import Delegacion
from .serializers import DelegacionSerializer
from .transaccion_serializers import RegistroConjuntoSerializer

from funcionariosApp.models import Funcionario
from funcionariosApp.serializers import FuncionarioSerializer


# =========================================================
# SIGED EVA 4 - PERMISOS DE TRANSACCIONES
# =========================================================

class PermisosRegistroConjuntoAPI(BasePermission):

    message = (
        "No tienes permisos suficientes "
        "para realizar esta operación."
    )

    permisos_por_metodo = {
        "GET": "view",
        "HEAD": "view",
        "OPTIONS": "view",
        "POST": "add",
        "PUT": "change",
        "DELETE": "delete",
    }

    def has_permission(self, request, view):
        usuario = request.user

        if not usuario or not usuario.is_authenticated:
            return False

        accion = self.permisos_por_metodo.get(
            request.method
        )

        if accion is None:
            return False

        return (
            usuario.has_perm(
                f"delegacionesApp.{accion}_delegacion"
            )
            and usuario.has_perm(
                f"funcionariosApp.{accion}_funcionario"
            )
        )


# =========================================================
# SIGED EVA 4 - DATOS DE ACTUALIZACION CONJUNTA
# =========================================================

class DelegacionActualizacionSerializer(
    serializers.Serializer
):
    """
    Valida la estructura JSON de entrada.

    La validacion de unicidad se ejecuta despues
    con DelegacionSerializer y su instancia real.
    """

    nombre = serializers.CharField(max_length=100)
    sector = serializers.CharField(max_length=150)
    descripcion = serializers.CharField(
        allow_blank=False
    )


class FuncionarioActualizacionSerializer(
    serializers.Serializer
):
    id = serializers.IntegerField(min_value=1)
    nombre = serializers.CharField(max_length=100)
    cargo = serializers.CharField(max_length=100)
    meta = serializers.IntegerField(min_value=0)
    avance = serializers.IntegerField(min_value=0)

    def validate(self, attrs):
        if attrs["avance"] > attrs["meta"]:
            raise serializers.ValidationError({
                "avance": (
                    "El avance no puede superar "
                    "la meta asignada."
                )
            })

        return attrs


class ActualizacionConjuntaSerializer(
    serializers.Serializer
):
    delegacion = DelegacionActualizacionSerializer()
    funcionario = FuncionarioActualizacionSerializer()


# =========================================================
# SIGED EVA 4 - SERIALIZERS DE RESPUESTA
# =========================================================

class ConsultaConjuntaSerializer(serializers.Serializer):
    delegacion = DelegacionSerializer()
    funcionarios = FuncionarioSerializer(many=True)


class RegistroConjuntoRespuestaSerializer(
    serializers.Serializer
):
    mensaje = serializers.CharField()
    delegacion = DelegacionSerializer()
    funcionario = FuncionarioSerializer()


class MensajeErrorSerializer(serializers.Serializer):
    detail = serializers.CharField()


# =========================================================
# SIGED EVA 4 - LISTADO Y REGISTRO CONJUNTO
# =========================================================

class RegistroConjuntoAPI(APIView):

    permission_classes = [
        IsAuthenticated,
        PermisosRegistroConjuntoAPI,
    ]

    @extend_schema(
        tags=["Transacciones"],
        summary="Consultar delegaciones y funcionarios",
        description=(
            "Lista delegaciones con sus funcionarios "
            "asociados. Requiere permisos de consulta "
            "sobre ambas entidades."
        ),
        responses={
            200: ConsultaConjuntaSerializer(many=True),
            401: MensajeErrorSerializer,
            403: MensajeErrorSerializer,
        },
    )
    def get(self, request, *args, **kwargs):
        delegaciones = (
            Delegacion.objects
            .prefetch_related("funcionarios")
            .all()
        )

        resultados = []

        for delegacion in delegaciones:
            resultados.append({
                "delegacion": delegacion,
                "funcionarios": list(
                    delegacion.funcionarios.all()
                ),
            })

        serializer = ConsultaConjuntaSerializer(
            resultados,
            many=True
        )

        return Response(
            serializer.data,
            status=status.HTTP_200_OK
        )

    @extend_schema(
        tags=["Transacciones"],
        summary="Registrar delegación y funcionario",
        description=(
            "Registra una delegación y su funcionario "
            "inicial dentro de una transacción atómica."
        ),
        request=RegistroConjuntoSerializer,
        responses={
            201: RegistroConjuntoRespuestaSerializer,
            400: OpenApiResponse(
                description="Datos inválidos."
            ),
            401: MensajeErrorSerializer,
            403: MensajeErrorSerializer,
        },
    )
    def post(self, request, *args, **kwargs):
        serializer = RegistroConjuntoSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        resultado = serializer.save()

        return Response(
            {
                "mensaje": (
                    "Delegación y funcionario inicial "
                    "registrados correctamente."
                ),
                "delegacion": DelegacionSerializer(
                    resultado["delegacion"]
                ).data,
                "funcionario": FuncionarioSerializer(
                    resultado["funcionario"]
                ).data,
            },
            status=status.HTTP_201_CREATED
        )


# =========================================================
# SIGED EVA 4 - DETALLE DE REGISTRO CONJUNTO
# =========================================================

class RegistroConjuntoDetalleAPI(APIView):

    permission_classes = [
        IsAuthenticated,
        PermisosRegistroConjuntoAPI,
    ]

    @extend_schema(
        tags=["Transacciones"],
        summary="Consultar una delegación con funcionarios",
        responses={
            200: ConsultaConjuntaSerializer,
            401: MensajeErrorSerializer,
            403: MensajeErrorSerializer,
            404: MensajeErrorSerializer,
        },
    )
    def get(self, request, pk, *args, **kwargs):
        delegacion = get_object_or_404(
            Delegacion.objects.prefetch_related(
                "funcionarios"
            ),
            pk=pk
        )

        datos = {
            "delegacion": delegacion,
            "funcionarios": list(
                delegacion.funcionarios.all()
            ),
        }

        serializer = ConsultaConjuntaSerializer(datos)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK
        )

    @extend_schema(
        tags=["Transacciones"],
        summary="Modificar delegación y funcionario",
        description=(
            "Actualiza los datos de la delegación "
            "y un funcionario asociado, identificado "
            "por su ID. Ambas modificaciones "
            "se realizan de forma atómica."
        ),
        request=ActualizacionConjuntaSerializer,
        responses={
            200: ConsultaConjuntaSerializer,
            400: OpenApiResponse(
                description="Datos inválidos."
            ),
            401: MensajeErrorSerializer,
            403: MensajeErrorSerializer,
            404: MensajeErrorSerializer,
        },
    )
    def put(self, request, pk, *args, **kwargs):
        entrada = ActualizacionConjuntaSerializer(
            data=request.data
        )

        entrada.is_valid(raise_exception=True)

        datos_delegacion = dict(
            entrada.validated_data["delegacion"]
        )

        datos_funcionario = dict(
            entrada.validated_data["funcionario"]
        )

        funcionario_id = datos_funcionario.pop("id")

        with transaction.atomic():
            delegacion = get_object_or_404(
                Delegacion.objects.select_for_update(),
                pk=pk
            )

            funcionario = get_object_or_404(
                Funcionario.objects.select_for_update(),
                pk=funcionario_id,
                delegacion=delegacion
            )

            # Importante: pasar la instancia evita
            # rechazar el nombre actual como duplicado.
            serializer_delegacion = DelegacionSerializer(
                delegacion,
                data=datos_delegacion
            )

            serializer_funcionario = FuncionarioSerializer(
                funcionario,
                data={
                    **datos_funcionario,
                    "delegacion": delegacion.pk,
                }
            )

            # Validar ambas entidades antes de guardar.
            serializer_delegacion.is_valid(
                raise_exception=True
            )

            serializer_funcionario.is_valid(
                raise_exception=True
            )

            delegacion = serializer_delegacion.save()
            funcionario = serializer_funcionario.save()

        # Mostrar todos los funcionarios asociados,
        # no solamente el que fue modificado.
        delegacion = (
            Delegacion.objects
            .prefetch_related("funcionarios")
            .get(pk=delegacion.pk)
        )

        datos = {
            "delegacion": delegacion,
            "funcionarios": list(
                delegacion.funcionarios.all()
            ),
        }

        return Response(
            ConsultaConjuntaSerializer(datos).data,
            status=status.HTTP_200_OK
        )

    @extend_schema(
        tags=["Transacciones"],
        summary="Eliminar registro conjunto",
        description=(
            "Elimina una delegación y su único "
            "funcionario asociado. Si existen cero "
            "o varios funcionarios, rechaza "
            "la operación para proteger los datos."
        ),
        responses={
            204: OpenApiResponse(
                description="Eliminación correcta."
            ),
            401: MensajeErrorSerializer,
            403: MensajeErrorSerializer,
            404: MensajeErrorSerializer,
            409: MensajeErrorSerializer,
        },
    )
    def delete(self, request, pk, *args, **kwargs):
        with transaction.atomic():
            delegacion = get_object_or_404(
                Delegacion.objects.select_for_update(),
                pk=pk
            )

            funcionarios = list(
                Funcionario.objects
                .select_for_update()
                .filter(delegacion=delegacion)
            )

            if len(funcionarios) != 1:
                return Response(
                    {
                        "detail": (
                            "La eliminación conjunta "
                            "solo se permite cuando "
                            "existe exactamente un "
                            "funcionario asociado."
                        )
                    },
                    status=status.HTTP_409_CONFLICT
                )

            funcionarios[0].delete()
            delegacion.delete()

        return Response(
            status=status.HTTP_204_NO_CONTENT
        )
