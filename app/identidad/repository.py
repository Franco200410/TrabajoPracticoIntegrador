from app.bitacora.domain import PerfilUsuario
from app.identidad.domain import Usuario


class RepositorioCuentasEnMemoria:
    # Cumple el mismo contrato que el repositorio de Mongo
    def __init__(self):
        self._usuarios = {}

    def guardar(self, usuario):
        self._usuarios[usuario.identificador] = usuario

    def obtener(self, identificador):
        return self._usuarios.get(identificador)


class RepositorioCuentasMongo:
    def __init__(self, database):
        self._coleccion = database.coleccion("cuentas")

    def guardar(self, usuario):
        self._coleccion.replace_one({"_id": usuario.identificador}, _aDocumento(usuario), upsert=True)

    def obtener(self, identificador):
        documento = self._coleccion.find_one({"_id": identificador})
        if documento is None:
            return None
        return _aUsuario(documento)


# Conversion explicita entre la cuenta de dominio y el documento de Mongo
def _aDocumento(usuario):
    return {
        "_id": usuario.identificador,
        "nombre": usuario.nombre,
        "perfil": usuario.perfil.value,
        "personalId": usuario.personal_id,
    }

def _aUsuario(documento):
    return Usuario(documento["_id"], documento["nombre"], PerfilUsuario(documento["perfil"]),
                   documento.get("personalId"))
