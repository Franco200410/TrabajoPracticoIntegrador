from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer

from app.avisos.service import ServicioAvisos
from app.bitacora.service import ServicioBitacora, ServicioHistorial
from app.comun.errores import NoAutenticadoError
from app.emergencias.service import ServicioEmergencias, ServicioMisiones
from app.identidad.service import ServicioIdentidad
from app.internal.reloj import Reloj, GeneradorIdentificadores
from app.internal.seguridad import HasheadorContrasenas
from app.recursos.service import ServicioRecursos


def obtener_repositorios(request: Request):
    # main.py deja en app.state como crear los repositorios: sin globals.
    # FastAPI reutiliza el resultado dentro de una misma solicitud, asi todos los services
    # de esa solicitud comparten los mismos repositorios (y el mismo mapa de identidad)
    return request.app.state.crear_repositorios()


# Lee el encabezado Authorization: Bearer <token>. tokenUrl le indica a /docs donde iniciar sesion.
# auto_error=False: la falta de token la informa nuestro propio error (401 con el formato de la API)
esquema_oauth2 = OAuth2PasswordBearer(tokenUrl="sesion", auto_error=False)


def obtener_servicio_identidad(repositorios=Depends(obtener_repositorios)) -> ServicioIdentidad:
    return ServicioIdentidad(repositorios.cuentas, repositorios.sesiones, HasheadorContrasenas(), Reloj())


def obtener_usuario(token: str | None = Depends(esquema_oauth2),
                    service: ServicioIdentidad = Depends(obtener_servicio_identidad)):
    # Toda operacion protegida recibe el usuario desde aca: el perfil y el vinculo salen
    # de la cuenta asociada a la sesion, nunca de datos que elija el cliente
    if token is None:
        raise NoAutenticadoError("Falta iniciar sesion")
    return service.usuario_de_token(token)


def obtener_servicio_bitacora(repositorios=Depends(obtener_repositorios)) -> ServicioBitacora:
    return ServicioBitacora(repositorios.bitacora, GeneradorIdentificadores())


def obtener_servicio_historial(repositorios=Depends(obtener_repositorios)) -> ServicioHistorial:
    return ServicioHistorial(repositorios.bitacora, repositorios.recursos)


def obtener_servicio_avisos(repositorios=Depends(obtener_repositorios),
                            bitacora: ServicioBitacora = Depends(obtener_servicio_bitacora)) -> ServicioAvisos:
    return ServicioAvisos(repositorios.avisos, repositorios.emergencias, bitacora,
                          Reloj(), GeneradorIdentificadores())


def obtener_servicio_emergencias(repositorios=Depends(obtener_repositorios),
                                 bitacora: ServicioBitacora = Depends(obtener_servicio_bitacora)
                                 ) -> ServicioEmergencias:
    return ServicioEmergencias(repositorios.emergencias, repositorios.avisos, bitacora,
                               Reloj(), GeneradorIdentificadores())


def obtener_servicio_misiones(repositorios=Depends(obtener_repositorios),
                              bitacora: ServicioBitacora = Depends(obtener_servicio_bitacora)) -> ServicioMisiones:
    return ServicioMisiones(repositorios.emergencias, repositorios.recursos, bitacora, Reloj())


def obtener_servicio_recursos(repositorios=Depends(obtener_repositorios),
                              bitacora: ServicioBitacora = Depends(obtener_servicio_bitacora)) -> ServicioRecursos:
    return ServicioRecursos(repositorios.recursos, bitacora, Reloj(), GeneradorIdentificadores())
