from app.bitacora.domain import (
    Bitacora,
    RegistroOperacion,
    ReferenciaRecurso,
    DetalleCambio,
    PerfilUsuario,
)


class RepositorioBitacoraEnMemoria:
    # Delega en la Bitacora de dominio, que solo admite agregar y consultar
    def __init__(self):
        self._bitacora = Bitacora()

    def agregar(self, registro):
        self._bitacora.agregar(registro)

    def consultar(self, recurso_id=None, operacion=None, desde=None, hasta=None):
        return self._bitacora.consultar(recurso_id, operacion, desde, hasta)


class RepositorioBitacoraMongo:
    # Sin metodos de actualizacion ni borrado: la coleccion solo recibe inserciones
    def __init__(self, database):
        self._coleccion = database.coleccion("bitacora")

    def crear_indices(self):
        self._coleccion.create_index([("fechaHora", -1)])
        self._coleccion.create_index([("recursos.identificador", 1), ("fechaHora", -1)])

    def agregar(self, registro):
        self._coleccion.insert_one(_aDocumento(registro))

    def consultar(self, recurso_id=None, operacion=None, desde=None, hasta=None):
        # Mismos filtros opcionales que Bitacora.consultar, traducidos a un filtro de Mongo
        filtro = {}
        if recurso_id is not None:
            filtro["recursos.identificador"] = recurso_id
        if operacion is not None:
            filtro["operacion"] = operacion
        if desde is not None or hasta is not None:
            filtro["fechaHora"] = {}
            if desde is not None:
                filtro["fechaHora"]["$gte"] = desde
            if hasta is not None:
                filtro["fechaHora"]["$lte"] = hasta
        documentos = self._coleccion.find(filtro).sort("fechaHora", 1)
        return tuple(_aRegistro(documento) for documento in documentos)


# Conversion explicita entre RegistroOperacion y el documento de Mongo
def _aDocumento(registro):
    return {
        "_id": registro.identificador,
        "actorId": registro.actor_id,
        "perfilActor": registro.perfil_actor.value,
        "fechaHora": registro.fecha_hora,
        "operacion": registro.operacion,
        "recursos": [{"tipo": r.tipo, "identificador": r.identificador} for r in registro.recursos],
        "cambios": [{"atributo": c.atributo, "valorAnterior": c.valor_anterior, "valorNuevo": c.valor_nuevo}
                    for c in registro.cambios],
        "motivo": registro.motivo,
        "resultado": registro.resultado,
    }

def _aRegistro(documento):
    recursos = tuple(ReferenciaRecurso(r["tipo"], r["identificador"]) for r in documento["recursos"])
    cambios = tuple(DetalleCambio(c["atributo"], c["valorAnterior"], c["valorNuevo"])
                    for c in documento["cambios"])
    return RegistroOperacion(documento["_id"], documento["actorId"], PerfilUsuario(documento["perfilActor"]),
                             documento["fechaHora"], documento["operacion"], recursos, cambios,
                             documento["motivo"], documento["resultado"])
