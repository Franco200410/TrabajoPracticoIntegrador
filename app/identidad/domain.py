from app.comun.domain import DatoInvalidoError, validarTexto, validarCatalogo, validarFecha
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
#--------------------------------------
class Cuenta:
    # Credenciales de un usuario. Solo se guarda el hash de la contrasena, nunca la contrasena
    def __init__(self, identificador, nombre, perfil, hash_contrasena, personal_id=None, habilitada=True):
        validarTexto(hash_contrasena, "El hash de la contrasena")
        if not isinstance(habilitada, bool):
            raise DatoInvalidoError("Habilitada debe ser verdadero o falso")
        # El resto de las validaciones las hace Usuario: una cuenta valida siempre produce un usuario valido
        self._usuario = Usuario(identificador, nombre, perfil, personal_id)
        self._hash_contrasena = hash_contrasena
        self._habilitada = habilitada

    @property
    def identificador(self):
        return self._usuario.identificador

    @property
    def nombre(self):
        return self._usuario.nombre

    @property
    def perfil(self):
        return self._usuario.perfil

    @property
    def personal_id(self):
        return self._usuario.personal_id

    @property
    def hash_contrasena(self):
        return self._hash_contrasena

    @property
    def habilitada(self):
        return self._habilitada

    def usuario(self):
        # El contexto autenticado que reciben los services
        return self._usuario
#--------------------------------------
class Sesion:
    # Sesion iniciada: la huella del token, de quien es y hasta cuando vale
    def __init__(self, huella_token, usuario_id, vence):
        validarTexto(huella_token, "La huella del token")
        validarTexto(usuario_id, "El usuario de la sesion")
        validarFecha(vence, "El vencimiento")
        self._huella_token = huella_token
        self._usuario_id = usuario_id
        self._vence = vence

    @property
    def huella_token(self):
        return self._huella_token

    @property
    def usuario_id(self):
        return self._usuario_id

    @property
    def vence(self):
        return self._vence

    def esta_vigente(self, momento):
        return momento < self._vence
