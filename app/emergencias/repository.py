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
    MisionAsignada,
    MisionEnEjecucion,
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

    def listar_cerradas(self):
        # Las cerradas mas recientes primero
        cerradas = [emergencia for emergencia in self._emergencias.values() if not emergencia.esta_abierta()]
        return sorted(cerradas, key=lambda emergencia: emergencia.fecha_cierre, reverse=True)

    def listar_todas(self):
        return list(self._emergencias.values())

    def listar_misiones_activas_de_unidad(self, unidad_id):
        activas = []
        for emergencia in self._emergencias.values():
            for mision in emergencia.misiones:
                unidad = mision.unidad_asignada()
                if unidad is not None and unidad.identificador == unidad_id:
                    activas.append(mision)
        return activas


class RepositorioEmergenciasMongo:
    # Emergencias y misiones van en colecciones separadas (seccion 5.7), pero el repositorio
    # entrega y recibe la emergencia completa con sus misiones. Se crea uno por solicitud:
    # cada emergencia se construye una sola vez y se reutiliza (mapa de identidad)
    def __init__(self, database, repositorio_avisos, repositorio_recursos):
        self._emergencias = database.coleccion("emergencias")
        self._misiones = database.coleccion("misiones")
        self._avisos = repositorio_avisos
        self._recursos = repositorio_recursos
        self._cargadas = {}

    def crear_indices(self):
        # Un aviso aceptado origina una sola emergencia
        self._emergencias.create_index([("avisoOrigenId", 1)], unique=True)
        self._emergencias.create_index([("estado", 1), ("gravedadPrioridad", 1), ("fechaCreacion", 1)])
        self._misiones.create_index([("emergenciaId", 1), ("orden", 1)])
        # Localiza la mision asignada o en ejecucion de una unidad (su compromiso)
        self._misiones.create_index([("unidadAsignadaId", 1)])

    def guardar(self, emergencia):
        self._emergencias.replace_one({"_id": emergencia.identificador}, _emergenciaADocumento(emergencia),
                                      upsert=True)
        for orden, mision in enumerate(emergencia.misiones):
            self._misiones.replace_one({"_id": mision.identificador},
                                       _misionADocumento(mision, emergencia.identificador, orden), upsert=True)
        self._cargadas[emergencia.identificador] = emergencia

    def obtener(self, emergencia_id):
        if emergencia_id in self._cargadas:
            return self._cargadas[emergencia_id]
        documento = self._emergencias.find_one({"_id": emergencia_id})
        if documento is None:
            return None
        emergencia = self._aEmergencia(documento)
        self._cargadas[emergencia_id] = emergencia
        return emergencia

    def obtener_por_aviso(self, aviso_id):
        documento = self._emergencias.find_one({"avisoOrigenId": aviso_id})
        if documento is None:
            return None
        return self.obtener(documento["_id"])

    def obtener_por_mision(self, mision_id):
        documento = self._misiones.find_one({"_id": mision_id})
        if documento is None:
            return None
        return self.obtener(documento["emergenciaId"])

    def listar_abiertas(self):
        documentos = self._emergencias.find({"estado": EstadoEmergencia.ABIERTA.value})
        return [self.obtener(documento["_id"]) for documento in documentos]

    def listar_cerradas(self):
        documentos = self._emergencias.find({"estado": EstadoEmergencia.CERRADA.value}).sort("fechaCierre", -1)
        return [self.obtener(documento["_id"]) for documento in documentos]

    def listar_todas(self):
        return [self.obtener(documento["_id"]) for documento in self._emergencias.find()]

    def listar_misiones_activas_de_unidad(self, unidad_id):
        activas = []
        for documento in self._misiones.find({"unidadAsignadaId": unidad_id}):
            emergencia = self.obtener(documento["emergenciaId"])
            for mision in emergencia.misiones:
                if mision.identificador == documento["_id"]:
                    activas.append(mision)
        return activas

    def cargar_mision_activa_de(self, unidad_id):
        # Carga la emergencia que contiene la mision activa de la unidad, si existe.
        # Al reconstruirse, esa emergencia compromete a la unidad con su mision
        documento = self._misiones.find_one({"unidadAsignadaId": unidad_id})
        if documento is not None:
            self.obtener(documento["emergenciaId"])

    def _aEmergencia(self, documento):
        # El aviso de origen se guarda por identificador y se recupera con su propio repositorio
        aviso = self._avisos.obtener(documento["avisoOrigenId"])
        misiones = [self._aMision(mision) for mision in
                    self._misiones.find({"emergenciaId": documento["_id"]}).sort("orden", 1)]
        supervisor = None
        if documento["supervisorCierre"] is not None:
            supervisor = Supervisor(documento["supervisorCierre"]["identificador"],
                                    documento["supervisorCierre"]["nombre"])
        return Emergencia.reconstituir(documento["_id"], documento["ubicacion"], TipoSituacion(documento["tipo"]),
                                       Gravedad(documento["gravedad"]), documento["fechaCreacion"], aviso,
                                       EstadoEmergencia(documento["estado"]), misiones,
                                       documento["fechaCierre"], supervisor)

    def _aMision(self, documento):
        clase = _CLASES_MISION[documento["tipoMision"]]
        estado = self._aEstadoMision(documento["estado"])
        novedades = [Novedad(n["autor"], n["texto"], n["fechaHora"]) for n in documento["novedades"]]
        if clase is MisionEvacuacion:
            return MisionEvacuacion(documento["_id"], documento["objetivo"], documento["fechaCreacion"],
                                    documento["cantidadEvacuados"], estado, novedades)
        return clase(documento["_id"], documento["objetivo"], documento["fechaCreacion"], estado, novedades)

    def _aEstadoMision(self, documento):
        nombre = documento["nombre"]
        if nombre == MisionAsignada.nombre:
            return MisionAsignada(self._recursos.obtener_unidad_de_mision(documento["unidadId"]))
        if nombre == MisionEnEjecucion.nombre:
            return MisionEnEjecucion(self._recursos.obtener_unidad_de_mision(documento["unidadId"]),
                                     documento["fechaInicio"])
        if nombre == MisionCancelada.nombre:
            return MisionCancelada(documento["fechaCancelacion"])
        if nombre == MisionFinalizada.nombre:
            return MisionFinalizada(documento["unidadId"], ResultadoMision(documento["resultado"]),
                                    documento["tareasRealizadas"], documento["fechaFin"])
        return MisionPendiente()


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
    # unidadAsignadaId solo existe mientras la mision esta asignada o en ejecucion
    unidad = mision.unidad_asignada()
    unidad_id = None
    if unidad is not None:
        unidad_id = unidad.identificador
    documento = {
        "_id": mision.identificador,
        "emergenciaId": emergencia_id,
        "orden": orden,
        "tipoMision": mision.tipo_mision,
        "objetivo": mision.objetivo,
        "fechaCreacion": mision.fecha_creacion,
        "estado": _estadoMisionADocumento(mision.estado),
        "unidadAsignadaId": unidad_id,
        "novedades": [{"autor": n.autor, "texto": n.texto, "fechaHora": n.fecha_hora} for n in mision.novedades],
    }
    if mision.tipo_mision == MisionEvacuacion.tipo_mision:
        documento["cantidadEvacuados"] = mision.cantidad_evacuados
    return documento

def _estadoMisionADocumento(estado):
    # El nombre del estado actua como discriminador; cada estado aporta sus propios datos
    documento = {"nombre": estado.nombre}
    if estado.nombre == MisionAsignada.nombre:
        documento["unidadId"] = estado.unidad.identificador
    elif estado.nombre == MisionEnEjecucion.nombre:
        documento["unidadId"] = estado.unidad.identificador
        documento["fechaInicio"] = estado.fecha_inicio
    elif estado.nombre == MisionCancelada.nombre:
        documento["fechaCancelacion"] = estado.fecha_cancelacion
    elif estado.nombre == MisionFinalizada.nombre:
        documento["unidadId"] = estado.unidad_id
        documento["resultado"] = estado.resultado.value
        documento["tareasRealizadas"] = estado.tareas_realizadas
        documento["fechaFin"] = estado.fecha_fin
    return documento
