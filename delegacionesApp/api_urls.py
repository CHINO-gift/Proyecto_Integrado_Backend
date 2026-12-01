
from django.urls import path

from .api_views import (
    DelegacionListaCrearAPI,
    DelegacionDetalleAPI,
)

from .transaccion_api_views import (
    RegistroConjuntoAPI,
    RegistroConjuntoDetalleAPI,
)


# =========================================================
# SIGED EVA 4 - RUTAS API RESTFUL DE DELEGACIONES
# =========================================================

urlpatterns = [

    # GET y POST de delegaciones
    path(
        "",
        DelegacionListaCrearAPI.as_view(),
        name="api_delegaciones_lista_crear"
    ),

    # GET y POST de registros conjuntos
    path(
        "registro-conjunto/",
        RegistroConjuntoAPI.as_view(),
        name="api_delegaciones_registro_conjunto"
    ),

    # GET, PUT y DELETE de una transaccion
    path(
        "registro-conjunto/<int:pk>/",
        RegistroConjuntoDetalleAPI.as_view(),
        name="api_delegaciones_registro_conjunto_detalle"
    ),

    # GET, PUT, PATCH y DELETE de delegaciones
    path(
        "<int:pk>/",
        DelegacionDetalleAPI.as_view(),
        name="api_delegaciones_detalle"
    ),

]
