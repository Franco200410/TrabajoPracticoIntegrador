from app.bitacora.domain import PerfilUsuario
from app.identidad.domain import Cuenta, Sesion


class RepositorioCuentasEnMemoria:
    # Cumple el mismo contrato que el repositorio de Mongo
    def __init__(self):
        self._cuentas = {}

    def guardar(self, cuenta):
        self._cuentas[cuenta.identificador] = cuenta

    def obtener(self, identificador):
        return self._cuentas.get(identificador)


class RepositorioCuentasMongo:
    def __init__(self, database):
        self._coleccion = database.coleccion("cuentas")

    def guardar(self, cuenta):
        self._coleccion.replace_one({"_id": cuenta.identificador}, _cuentaADocumento(cuenta), upsert=True)

    def obtener(self, identificador):
        documento = self._coleccion.find_one({"_id": identificador})
        # Una cuenta de las etapas anteriores no tiene contrasena: se trata como inexistente
        # y la carga inicial la vuelve a crear con su hash
        if documento is None or "hashContrasena" not in documento:
            return None
        return _aCuenta(documento)


class RepositorioSesionesEnMemoria:
    def __init__(self):
        self._sesiones = {}

    def guardar(self, sesion):
        self._sesiones[sesion.huella_token] = sesion

    def obtener(self, huella_token):
        return self._sesiones.get(huella_token)

    def eliminar(self, huella_token):
        self._sesiones.pop(huella_token, None)


class RepositorioSesionesMongo:
    def __init__(self, database):
        self._coleccion = database.coleccion("sesiones")

    def crear_indices(self):
        # Indice TTL: Mongo borra solo las sesiones vencidas (igual se controla el vencimiento al leer)
        self._coleccion.create_index([("vence", 1)], expireAfterSeconds=0)

    def guardar(self, sesion):
        self._coleccion.replace_one({"_id": sesion.huella_token}, _sesionADocumento(sesion), upsert=True)

    def obtener(self, huella_token):
        documento = self._coleccion.find_one({"_id": huella_token})
        if documento is None:
            return None
        return Sesion(documento["_id"], documento["usuarioId"], documento["vence"])

    def eliminar(self, huella_token):
        self._coleccion.delete_one({"_id": huella_token})


# Conversion explicita entre los objetos de dominio y los documentos de Mongo
def _cuentaADocumento(cuenta):
    return {
        "_id": cuenta.identificador,
        "nombre": cuenta.nombre,
        "perfil": cuenta.perfil.value,
        "personalId": cuenta.personal_id,
        "hashContrasena": cuenta.hash_contrasena,
        "habilitada": cuenta.habilitada,
    }

def _aCuenta(documento):
    return Cuenta(documento["_id"], documento["nombre"], PerfilUsuario(documento["perfil"]),
                  documento["hashContrasena"], documento.get("personalId"), documento["habilitada"])

def _sesionADocumento(sesion):
    return {
        "_id": sesion.huella_token,
        "usuarioId": sesion.usuario_id,
        "vence": sesion.vence,
    }
