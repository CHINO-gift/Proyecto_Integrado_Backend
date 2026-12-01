
from rest_framework import generics
from rest_framework.permissions import (
    BasePermission,
    IsAuthenticated,
)

from .models import Funcionario

from .serializers import (
    FuncionarioSerializer,
    FuncionarioLecturaLimitadaSerializer,
)


# =========================================================
# SIGED EVA 4 - PERMISOS DE FUNCIONARIOS
# =========================================================

class PermisosFuncionarioAPI(BasePermission):
    """
    Controla las operaciones de la API mediante
    los permisos reales de Django.

    Administrador:
        GET, POST, PUT, PATCH, DELETE.

    Supervisor:
        GET, POST, PUT, PATCH.

    Administrativo:
        GET solamente.
    """

    message = (
        "No tienes permisos para realizar "
        "esta operación."
    )

    permisos_por_metodo = {
        "GET": "view_funcionario",
        "HEAD": "view_funcionario",
        "OPTIONS": "view_funcionario",
        "POST": "add_funcionario",
        "PUT": "change_funcionario",
        "PATCH": "change_funcionario",
        "DELETE": "delete_funcionario",
    }

    def has_permission(self, request, view):
        usuario = request.user

        if not usuario or not usuario.is_authenticated:
            return False

        permiso = self.permisos_por_metodo.get(
            request.method
        )

        if permiso is None:
            return False

        return usuario.has_perm(
            f"funcionariosApp.{permiso}"
        )


# =========================================================
# SIGED EVA 4 - SELECCION SEGURA DEL SERIALIZER
# =========================================================

class SerializerFuncionarioPorPerfil:
    """
    Selecciona los campos visibles según los
    permisos del usuario autenticado.

    Usuarios con permiso de modificación:
        reciben el serializer completo.

    Usuarios con permiso exclusivo de lectura:
        reciben el serializer limitado.

    Para POST, PUT y PATCH se utiliza siempre
    el serializer completo para validar los datos.
    """

    def get_serializer_class(self):
        request = self.request
        usuario = request.user

        if request.method not in (
            "GET",
            "HEAD",
            "OPTIONS",
        ):
            return FuncionarioSerializer

        if (
            usuario.is_authenticated
            and usuario.has_perm(
                "funcionariosApp.change_funcionario"
            )
        ):
            return FuncionarioSerializer

        return FuncionarioLecturaLimitadaSerializer


# =========================================================
# SIGED EVA 4 - LISTAR Y CREAR FUNCIONARIOS
#
# GET  /api/funcionarios/
# POST /api/funcionarios/
# =========================================================

class FuncionarioListaCrearAPI(
    SerializerFuncionarioPorPerfil,
    generics.ListCreateAPIView
):
    """
    GET:
        Lista funcionarios con los campos
        permitidos para el perfil autenticado.

    POST:
        Crea un funcionario únicamente si el
        usuario tiene permiso de creación.
    """

    queryset = (
        Funcionario.objects
        .select_related("delegacion")
        .all()
    )

    permission_classes = [
        IsAuthenticated,
        PermisosFuncionarioAPI,
    ]


# =========================================================
# SIGED EVA 4 - DETALLE DE FUNCIONARIOS
#
# GET    /api/funcionarios/<id>/
# PUT    /api/funcionarios/<id>/
# PATCH  /api/funcionarios/<id>/
# DELETE /api/funcionarios/<id>/
# =========================================================

class FuncionarioDetalleAPI(
    SerializerFuncionarioPorPerfil,
    generics.RetrieveUpdateDestroyAPIView
):
    """
    GET:
        Entrega los campos autorizados
        según el perfil del usuario.

    PUT y PATCH:
        Permiten modificar información
        cuando existe permiso change.

    DELETE:
        Solo permite eliminar cuando el
        usuario tiene permiso delete.
    """

    queryset = (
        Funcionario.objects
        .select_related("delegacion")
        .all()
    )

    permission_classes = [
        IsAuthenticated,
        PermisosFuncionarioAPI,
    ]
