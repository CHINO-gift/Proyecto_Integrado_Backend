
from rest_framework import serializers

from delegacionesApp.models import Delegacion
from .models import Funcionario


# =========================================================
# SIGED EVA 4 - SERIALIZER COMPLETO DE FUNCIONARIOS
# =========================================================

class FuncionarioSerializer(serializers.ModelSerializer):
    """
    Serializer completo para usuarios autorizados.

    Permite:
    - Consultar todos los campos operacionales.
    - Crear, modificar y validar funcionarios.
    - Comprobar la existencia de la delegacion.
    - Impedir valores negativos.
    - Impedir que avance supere meta.
    """

    delegacion = serializers.PrimaryKeyRelatedField(
        queryset=Delegacion.objects.all()
    )

    porcentaje = serializers.IntegerField(
        read_only=True
    )

    estado = serializers.CharField(
        read_only=True
    )

    class Meta:
        model = Funcionario

        fields = [
            "id",
            "nombre",
            "cargo",
            "delegacion",
            "meta",
            "avance",
            "porcentaje",
            "estado",
        ]

        read_only_fields = [
            "id",
            "porcentaje",
            "estado",
        ]

        extra_kwargs = {
            "nombre": {
                "required": True,
                "allow_blank": False,
                "trim_whitespace": True,
                "max_length": 100,
            },
            "cargo": {
                "required": True,
                "allow_blank": False,
                "trim_whitespace": True,
                "max_length": 100,
            },
            "meta": {
                "required": False,
                "min_value": 0,
            },
            "avance": {
                "required": False,
                "min_value": 0,
            },
        }

    def validate_nombre(self, value):
        nombre = value.strip()

        if not nombre:
            raise serializers.ValidationError(
                "Debe ingresar el nombre del funcionario."
            )

        return nombre

    def validate_cargo(self, value):
        cargo = value.strip()

        if not cargo:
            raise serializers.ValidationError(
                "Debe ingresar el cargo del funcionario."
            )

        return cargo

    def validate(self, attrs):
        instancia = self.instance

        meta = attrs.get(
            "meta",
            instancia.meta if instancia is not None else 0
        )

        avance = attrs.get(
            "avance",
            instancia.avance if instancia is not None else 0
        )

        if meta < 0:
            raise serializers.ValidationError({
                "meta": "La meta no puede ser negativa."
            })

        if avance < 0:
            raise serializers.ValidationError({
                "avance": "El avance no puede ser negativo."
            })

        if avance > meta:
            raise serializers.ValidationError({
                "avance": (
                    "El avance no puede superar "
                    "la meta asignada."
                )
            })

        return attrs


# =========================================================
# SIGED EVA 4 - SERIALIZER DE LECTURA RESTRINGIDA
# =========================================================

class FuncionarioLecturaLimitadaSerializer(
    serializers.ModelSerializer
):
    """
    Entrega solamente informacion operacional
    autorizada para usuarios de privilegios minimos.

    No expone:
    - Nombre del funcionario.
    - Meta individual.
    - Avance individual.

    Tampoco incorpora contrasenas, tokens JWT
    ni otros datos internos del sistema.
    """

    porcentaje = serializers.IntegerField(
        read_only=True
    )

    estado = serializers.CharField(
        read_only=True
    )

    class Meta:
        model = Funcionario

        fields = [
            "id",
            "cargo",
            "delegacion",
            "porcentaje",
            "estado",
        ]

        read_only_fields = fields
