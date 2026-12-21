from fastapi import Depends, Header, Request

from app.avisos.service import ServicioAvisos
from app.bitacora.service import ServicioBitacora
from app.comun.errores import NoAutenticadoError
from app.emergencias.service import ServicioEmergencias
from app.internal.reloj import Reloj, GeneradorIdentificadores


def obtener_repositorios(request: Request):
    # Los repositorios se crean una vez al arrancar (main.py) y se guardan en app.state: sin globals
    return request.app.state.repositorios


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


def obtener_servicio_avisos(repositorios=Depends(obtener_repositorios),
                            bitacora: ServicioBitacora = Depends(obtener_servicio_bitacora)) -> ServicioAvisos:
    return ServicioAvisos(repositorios.avisos, repositorios.emergencias, bitacora,
                          Reloj(), GeneradorIdentificadores())


def obtener_servicio_emergencias(repositorios=Depends(obtener_repositorios),
                                 bitacora: ServicioBitacora = Depends(obtener_servicio_bitacora)
                                 ) -> ServicioEmergencias:
    return ServicioEmergencias(repositorios.emergencias, repositorios.avisos, bitacora,
                               Reloj(), GeneradorIdentificadores())
