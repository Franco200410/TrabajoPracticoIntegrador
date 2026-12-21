from app.comun.domain import validarTexto, validarCatalogo
from app.comun.errores import PermisoDenegadoError
from app.bitacora.domain import PerfilUsuario


class Usuario:
    # Contexto autenticado: quien opera, con que perfil y con que vinculo de dominio.
    # El perfil sale de la cuenta guardada en el servidor, nunca de lo que envia el cliente
    def __init__(self, identificador, nombre, perfil, personal_id=None):
        validarTexto(identificador, "El identificador")
        validarTexto(nombre, "El nombre")
        validarCatalogo(perfil, PerfilUsuario, "El perfil")
        # Solo el jefe de unidad se vincula con un integrante del personal
        if personal_id is not None:
            validarTexto(personal_id, "El personal vinculado")

        self._identificador = identificador
        self._nombre = nombre
        self._perfil = perfil
        self._personal_id = personal_id

    @property
    def identificador(self):
        return self._identificador

    @property
    def nombre(self):
        return self._nombre

    @property
    def perfil(self):
        return self._perfil

    @property
    def personal_id(self):
        return self._personal_id

    def tiene_perfil(self, *perfiles):
        return self._perfil in perfiles

    def exigir_perfil(self, *perfiles):
        # Autorizacion por perfil: cada caso de uso declara quienes pueden ejecutarlo
        if not self.tiene_perfil(*perfiles):
            raise PermisoDenegadoError(
                f"El perfil {self._perfil.value} no puede realizar esta operacion")
