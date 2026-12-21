from fastapi import Depends, Header, Request

from app.avisos.service import ServicioAvisos
from app.bitacora.service import ServicioBitacora, ServicioHistorial
from app.comun.errores import NoAutenticadoError
from app.emergencias.service import ServicioEmergencias, ServicioMisiones
from app.internal.reloj import Reloj, GeneradorIdentificadores
from app.recursos.service import ServicioRecursos


def obtener_repositorios(request: Request):
    # main.py deja en app.state como crear los repositorios: sin globals.
    # FastAPI reutiliza el resultado dentro de una misma solicitud, asi todos los services
    # de esa solicitud comparten los mismos repositorios (y el mismo mapa de identidad)
    return request.app.state.crear_repositorios()


def obtener_usuario(x_usuario: str | None = Header(default=None),
                    repositorios=Depends(obtener_repositorios)):
    # Identificacion provisoria hasta incorporar la autenticacion: el cliente envia solo
    # su identificador y el perfil sale de la cuenta guardada en el servidor.
    # Cuando se agregue la autenticacion real, cambia solo esta funcion
    if x_usuario is None or x_usuario.strip() == "":
        raise NoAutenticadoError("Falta identificar al usuario (encabezado X-Usuario)")
    usuario = repositorios.cuentas.obtener(x_usuario.strip())
    if usuario is None:
        raise NoAutenticadoError("Usuario desconocido")
    return usuario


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
