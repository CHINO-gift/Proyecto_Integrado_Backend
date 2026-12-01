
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
from funcionariosApp.serializers import (
    FuncionarioSerializer,
    FuncionarioLecturaLimitadaSerializer,
)


# =========================================================
# SIGED EVA 4 - PERMISOS DE TRANSACCIONES
# =========================================================

class PermisosRegistroConjuntoAPI(BasePermission):
    """
    Comprueba permisos sobre ambas entidades.

    GET: view
    POST: add
    PUT: change
    DELETE: delete
    """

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
# SIGED EVA 4 - ENTRADA DE ACTUALIZACION
# =========================================================

class DelegacionActualizacionSerializer(
    serializers.Serializer
):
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
# SIGED EVA 4 - RESPUESTAS Y PROTECCION DE DATOS
# =========================================================

class ConsultaConjuntaCompletaSerializer(
    serializers.Serializer
):
    delegacion = DelegacionSerializer(read_only=True)
    funcionarios = FuncionarioSerializer(
        many=True,
        read_only=True
    )


class ConsultaConjuntaLimitadaSerializer(
    serializers.Serializer
):
    delegacion = DelegacionSerializer(read_only=True)
    funcionarios = FuncionarioLecturaLimitadaSerializer(
        many=True,
        read_only=True
    )


class RegistroConjuntoRespuestaSerializer(
    serializers.Serializer
):
    mensaje = serializers.CharField()
    delegacion = DelegacionSerializer(read_only=True)
    funcionario = FuncionarioSerializer(read_only=True)


class MensajeErrorSerializer(serializers.Serializer):
    detail = serializers.CharField()


def serializador_consulta_por_perfil(usuario):
    """
    Devuelve el serializer de consulta autorizado.

    Usuarios con permiso de modificación:
        información operacional completa.

    Usuarios solamente con permiso de lectura:
        información operacional restringida.

    La restricción se aplica tanto al listado
    como al detalle de transacciones.
    """

    if (
        usuario.is_authenticated
        and usuario.has_perm(
            "funcionariosApp.change_funcionario"
        )
    ):
        return ConsultaConjuntaCompletaSerializer

    return ConsultaConjuntaLimitadaSerializer


def datos_consulta_conjunta(delegacion):
    """
    Prepara una delegacion y sus funcionarios
    para serializar con el perfil correspondiente.
    """

    return {
        "delegacion": delegacion,
        "funcionarios": list(
            delegacion.funcionarios.all()
        ),
    }


# =========================================================
# SIGED EVA 4 - LISTAR Y REGISTRAR TRANSACCIONES
#
# GET  /api/delegaciones/registro-conjunto/
# POST /api/delegaciones/registro-conjunto/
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
            "Devuelve las delegaciones con sus "
            "funcionarios asociados. Los campos "
            "de funcionarios se restringen según "
            "los permisos del usuario autenticado. "
            "Los usuarios de solo lectura no reciben "
            "nombre, meta ni avance individual."
        ),
        responses={
            200: ConsultaConjuntaCompletaSerializer(
                many=True
            ),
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

        resultados = [
            datos_consulta_conjunta(delegacion)
            for delegacion in delegaciones
        ]

        clase_serializer = (
            serializador_consulta_por_perfil(
                request.user
            )
        )

        serializer = clase_serializer(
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
            "inicial dentro de una transacción atómica. "
            "Requiere permisos de creación sobre "
            "ambas entidades."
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
# SIGED EVA 4 - DETALLE DE TRANSACCION
#
# GET    /api/delegaciones/registro-conjunto/<pk>/
# PUT    /api/delegaciones/registro-conjunto/<pk>/
# DELETE /api/delegaciones/registro-conjunto/<pk>/
# =========================================================

class RegistroConjuntoDetalleAPI(APIView):

    permission_classes = [
        IsAuthenticated,
        PermisosRegistroConjuntoAPI,
    ]

    @extend_schema(
        tags=["Transacciones"],
        summary="Consultar delegación con funcionarios",
        description=(
            "Consulta una delegación y sus funcionarios. "
            "La información se filtra según los permisos "
            "del usuario autenticado."
        ),
        responses={
            200: ConsultaConjuntaCompletaSerializer,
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

        clase_serializer = (
            serializador_consulta_por_perfil(
                request.user
            )
        )

        datos = datos_consulta_conjunta(
            delegacion
        )

        return Response(
            clase_serializer(datos).data,
            status=status.HTTP_200_OK
        )

    @extend_schema(
        tags=["Transacciones"],
        summary="Modificar delegación y funcionario",
        description=(
            "Modifica una delegación y un funcionario "
            "asociado identificado por su ID. "
            "Las modificaciones se realizan "
            "dentro de una transacción atómica."
        ),
        request=ActualizacionConjuntaSerializer,
        responses={
            200: ConsultaConjuntaCompletaSerializer,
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

        funcionario_id = datos_funcionario.pop(
            "id"
        )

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

            serializer_delegacion.is_valid(
                raise_exception=True
            )

            serializer_funcionario.is_valid(
                raise_exception=True
            )

            delegacion = serializer_delegacion.save()
            serializer_funcionario.save()

        delegacion = (
            Delegacion.objects
            .prefetch_related("funcionarios")
            .get(pk=delegacion.pk)
        )

        datos = datos_consulta_conjunta(
            delegacion
        )

        return Response(
            ConsultaConjuntaCompletaSerializer(
                datos
            ).data,
            status=status.HTTP_200_OK
        )

    @extend_schema(
        tags=["Transacciones"],
        summary="Eliminar registro conjunto",
        description=(
            "Elimina una delegación y su único "
            "funcionario asociado cuando existe "
            "exactamente uno. Rechaza la operación "
            "si tiene cero o varios funcionarios."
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
