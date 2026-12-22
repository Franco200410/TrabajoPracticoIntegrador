from datetime import timedelta

from app.comun.errores import NoAutenticadoError
from app.identidad.domain import Sesion
from app.identidad.schemas import SesionSchema, UsuarioSchema
from app.internal.seguridad import nuevoToken, huellaToken

# Una sesion dura una jornada de trabajo; despues hay que volver a iniciarla
DURACION_SESION = timedelta(hours=8)

# El mismo mensaje para usuario inexistente, contrasena incorrecta o cuenta deshabilitada:
# la respuesta no revela si una cuenta existe
_CREDENCIALES_INVALIDAS = "Usuario o contrasena incorrectos"
_SESION_INVALIDA = "La sesion no es valida o ya vencio"


class ServicioIdentidad:
    # CU-23: valida las credenciales y emite un token de sesion.
    # El perfil y el vinculo salen de la cuenta guardada, nunca de lo que envia el cliente
    def __init__(self, repositorio_cuentas, repositorio_sesiones, hasheador, reloj):
        self._cuentas = repositorio_cuentas
        self._sesiones = repositorio_sesiones
        self._hasheador = hasheador
        self._reloj = reloj

    def iniciar_sesion(self, identificador, contrasena):
        cuenta = self._cuentas.obtener(identificador.strip())
        if cuenta is None:
            self._hasheador.simular_verificacion(contrasena)
            raise NoAutenticadoError(_CREDENCIALES_INVALIDAS)
        if not self._hasheador.verificar(contrasena, cuenta.hash_contrasena) or not cuenta.habilitada:
            raise NoAutenticadoError(_CREDENCIALES_INVALIDAS)
        token = nuevoToken()
        sesion = Sesion(huellaToken(token), cuenta.identificador, self._reloj.ahora() + DURACION_SESION)
        self._sesiones.guardar(sesion)
        return SesionSchema(access_token=token, token_type="bearer", vence=sesion.vence,
                            usuario=UsuarioSchema.from_domain(cuenta.usuario()))

    def usuario_de_token(self, token):
        sesion = self._sesiones.obtener(huellaToken(token))
        if sesion is None or not sesion.esta_vigente(self._reloj.ahora()):
            raise NoAutenticadoError(_SESION_INVALIDA)
        # La cuenta se relee en cada solicitud: si se deshabilita, sus sesiones dejan de valer
        cuenta = self._cuentas.obtener(sesion.usuario_id)
        if cuenta is None or not cuenta.habilitada:
            raise NoAutenticadoError(_SESION_INVALIDA)
        return cuenta.usuario()

    def cerrar_sesion(self, token):
        self._sesiones.eliminar(huellaToken(token))
