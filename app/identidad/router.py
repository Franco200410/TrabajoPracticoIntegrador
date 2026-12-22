from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm

from app.dependencies import esquema_oauth2, obtener_usuario, obtener_servicio_identidad
from app.identidad.domain import Usuario
from app.identidad.schemas import SesionSchema, UsuarioSchema
from app.identidad.service import ServicioIdentidad

router = APIRouter(tags=["sesion"])


# CU-23: formulario OAuth2 (username y password), el mismo que usa el boton Authorize de /docs
@router.post("/sesion")
def iniciar_sesion(datos: OAuth2PasswordRequestForm = Depends(),
                   service: ServicioIdentidad = Depends(obtener_servicio_identidad)) -> SesionSchema:
    return service.iniciar_sesion(datos.username, datos.password)


@router.get("/sesion")
def obtener_sesion(usuario: Usuario = Depends(obtener_usuario)) -> UsuarioSchema:
    return UsuarioSchema.from_domain(usuario)


@router.delete("/sesion", status_code=204)
def cerrar_sesion(token: str | None = Depends(esquema_oauth2),
                  usuario: Usuario = Depends(obtener_usuario),
                  service: ServicioIdentidad = Depends(obtener_servicio_identidad)):
    service.cerrar_sesion(token)
