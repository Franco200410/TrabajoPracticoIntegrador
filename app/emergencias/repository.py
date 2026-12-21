from app.comun.domain import TipoSituacion, Gravedad
from app.emergencias.domain import (
    Emergencia,
    EstadoEmergencia,
    Supervisor,
    Novedad,
    ResultadoMision,
    MisionEvacuacion,
    MisionRescate,
    MisionAsistenciaSanitaria,
    MisionPendiente,
    MisionCancelada,
    MisionFinalizada,
)


class RepositorioEmergenciasEnMemoria:
    # Cumple el mismo contrato que el repositorio de Mongo
    def __init__(self):
        self._emergencias = {}

    def guardar(self, emergencia):
        self._emergencias[emergencia.identificador] = emergencia

    def obtener(self, emergencia_id):
        return self._emergencias.get(emergencia_id)

    def obtener_por_aviso(self, aviso_id):
        for emergencia in self._emergencias.values():
            if emergencia.aviso_origen.identificador == aviso_id:
                return emergencia
        return None

    def obtener_por_mision(self, mision_id):
        for emergencia in self._emergencias.values():
            for mision in emergencia.misiones:
                if mision.identificador == mision_id:
                    return emergencia
        return None

    def listar_abiertas(self):
        return [emergencia for emergencia in self._emergencias.values() if emergencia.esta_abierta()]


class RepositorioEmergenciasMongo:
    # Emergencias y misiones van en colecciones separadas (seccion 5.7),
    # pero el repositorio entrega y recibe la emergencia completa con sus misiones
    def __init__(self, database, repositorio_avisos):
        self._emergencias = database.coleccion("emergencias")
        self._misiones = database.coleccion("misiones")
        self._avisos = repositorio_avisos

    def crear_indices(self):
        # Un aviso aceptado origina una sola emergencia
        self._emergencias.create_index([("avisoOrigenId", 1)], unique=True)
        self._emergencias.create_index([("estado", 1), ("gravedadPrioridad", 1), ("fechaCreacion", 1)])
        self._misiones.create_index([("emergenciaId", 1), ("orden", 1)])

    def guardar(self, emergencia):
        self._emergencias.replace_one({"_id": emergencia.identificador}, _emergenciaADocumento(emergencia),
                                      upsert=True)
        for orden, mision in enumerate(emergencia.misiones):
            self._misiones.replace_one({"_id": mision.identificador},
                                       _misionADocumento(mision, emergencia.identificador, orden), upsert=True)

    def obtener(self, emergencia_id):
        documento = self._emergencias.find_one({"_id": emergencia_id})
        if documento is None:
            return None
        return self._aEmergencia(documento)

    def obtener_por_aviso(self, aviso_id):
        documento = self._emergencias.find_one({"avisoOrigenId": aviso_id})
        if documento is None:
            return None
        return self._aEmergencia(documento)

    def obtener_por_mision(self, mision_id):
        documento = self._misiones.find_one({"_id": mision_id})
        if documento is None:
            return None
        return self.obtener(documento["emergenciaId"])

    def listar_abiertas(self):
        documentos = self._emergencias.find({"estado": EstadoEmergencia.ABIERTA.value})
        return [self._aEmergencia(documento) for documento in documentos]

    def _aEmergencia(self, documento):
        # El aviso de origen se guarda por identificador y se recupera con su propio repositorio
        aviso = self._avisos.obtener(documento["avisoOrigenId"])
        misiones = [_aMision(mision) for mision in
                    self._misiones.find({"emergenciaId": documento["_id"]}).sort("orden", 1)]
        supervisor = None
        if documento["supervisorCierre"] is not None:
            supervisor = Supervisor(documento["supervisorCierre"]["identificador"],
                                    documento["supervisorCierre"]["nombre"])
        return Emergencia.reconstituir(documento["_id"], documento["ubicacion"], TipoSituacion(documento["tipo"]),
                                       Gravedad(documento["gravedad"]), documento["fechaCreacion"], aviso,
                                       EstadoEmergencia(documento["estado"]), misiones,
                                       documento["fechaCierre"], supervisor)


# Clase de mision segun el discriminador tipoMision guardado en el documento
_CLASES_MISION = {
    MisionEvacuacion.tipo_mision: MisionEvacuacion,
    MisionRescate.tipo_mision: MisionRescate,
    MisionAsistenciaSanitaria.tipo_mision: MisionAsistenciaSanitaria,
}

def _emergenciaADocumento(emergencia):
    supervisor = None
    if emergencia.supervisor_cierre is not None:
        supervisor = {"identificador": emergencia.supervisor_cierre.identificador,
                      "nombre": emergencia.supervisor_cierre.nombre}
    return {
        "_id": emergencia.identificador,
        "avisoOrigenId": emergencia.aviso_origen.identificador,
        "ubicacion": emergencia.ubicacion,
        "tipo": emergencia.tipo.value,
        "gravedad": emergencia.gravedad.value,
        # Proyeccion numerica para el indice de prioridad; la regla sigue en Gravedad
        "gravedadPrioridad": emergencia.gravedad.prioridad(),
        "fechaCreacion": emergencia.fecha_creacion,
        "estado": emergencia.estado.value,
        "fechaCierre": emergencia.fecha_cierre,
        "supervisorCierre": supervisor,
    }

def _misionADocumento(mision, emergencia_id, orden):
    documento = {
        "_id": mision.identificador,
        "emergenciaId": emergencia_id,
        "orden": orden,
        "tipoMision": mision.tipo_mision,
        "objetivo": mision.objetivo,
        "fechaCreacion": mision.fecha_creacion,
        "estado": _estadoMisionADocumento(mision.estado),
        "novedades": [{"autor": n.autor, "texto": n.texto, "fechaHora": n.fecha_hora} for n in mision.novedades],
    }
    if mision.tipo_mision == MisionEvacuacion.tipo_mision:
        documento["cantidadEvacuados"] = mision.cantidad_evacuados
    return documento

def _estadoMisionADocumento(estado):
    documento = {"nombre": estado.nombre}
    if estado.nombre == MisionCancelada.nombre:
        documento["fechaCancelacion"] = estado.fecha_cancelacion
    elif estado.nombre == MisionFinalizada.nombre:
        documento["unidadId"] = estado.unidad_id
        documento["resultado"] = estado.resultado.value
        documento["tareasRealizadas"] = estado.tareas_realizadas
        documento["fechaFin"] = estado.fecha_fin
    return documento

def _aMision(documento):
    clase = _CLASES_MISION[documento["tipoMision"]]
    estado = _aEstadoMision(documento["estado"])
    novedades = [Novedad(n["autor"], n["texto"], n["fechaHora"]) for n in documento["novedades"]]
    if clase is MisionEvacuacion:
        return MisionEvacuacion(documento["_id"], documento["objetivo"], documento["fechaCreacion"],
                                documento["cantidadEvacuados"], estado, novedades)
    return clase(documento["_id"], documento["objetivo"], documento["fechaCreacion"], estado, novedades)

def _aEstadoMision(documento):
    if documento["nombre"] == MisionCancelada.nombre:
        return MisionCancelada(documento["fechaCancelacion"])
    if documento["nombre"] == MisionFinalizada.nombre:
        return MisionFinalizada(documento["unidadId"], ResultadoMision(documento["resultado"]),
                                documento["tareasRealizadas"], documento["fechaFin"])
    return MisionPendiente()
