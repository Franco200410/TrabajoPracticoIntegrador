from datetime import datetime

from pydantic import BaseModel

from app.bitacora.domain import PerfilUsuario


# ----- Salida -----
class UsuarioSchema(BaseModel):
    identificador: str
    nombre: str
    perfil: PerfilUsuario
    personal_id: str | None

    @staticmethod
    def from_domain(usuario) -> "UsuarioSchema":
        return UsuarioSchema(identificador=usuario.identificador, nombre=usuario.nombre, perfil=usuario.perfil,
                             personal_id=usuario.personal_id)

class SesionSchema(BaseModel):
    # access_token y token_type son los nombres que espera OAuth2 (y el boton Authorize de /docs)
    access_token: str
    token_type: str
    vence: datetime
    usuario: UsuarioSchema
