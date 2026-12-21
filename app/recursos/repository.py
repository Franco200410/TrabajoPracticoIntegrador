from app.recursos.domain import (
    BaseOperativa,
    Personal,
    Competencia,
    VehiculoTransportePersonas,
    VehiculoRescate,
    Ambulancia,
    Equipamiento,
    CategoriaEquipo,
    EstadoRecurso,
    CondicionServicio,
    UnidadRespuesta,
)


class RepositorioRecursosEnMemoria:
    # Cumple el mismo contrato que el repositorio de Mongo. Guarda los objetos vivos,
    # asi que las referencias entre unidad, recursos y mision activa se mantienen solas
    def __init__(self):
        self._bases = {}
        self._personal = {}
        self._vehiculos = {}
        self._equipamiento = {}
        self._unidades = {}

    def guardar_base(self, base):
        self._bases[base.identificador] = base

    def obtener_base(self, base_id):
        return self._bases.get(base_id)

    def listar_bases(self):
        return _ordenados(self._bases)

    def guardar_personal(self, personal):
        self._personal[personal.identificador] = personal

    def obtener_personal(self, personal_id):
        return self._personal.get(personal_id)

    def listar_personal(self):
        return _ordenados(self._personal)

    def guardar_vehiculo(self, vehiculo):
        self._vehiculos[vehiculo.identificador] = vehiculo

    def obtener_vehiculo(self, vehiculo_id):
        return self._vehiculos.get(vehiculo_id)

    def listar_vehiculos(self):
        return _ordenados(self._vehiculos)

    def guardar_equipamiento(self, equipo):
        self._equipamiento[equipo.identificador] = equipo

    def obtener_equipamiento(self, equipo_id):
        return self._equipamiento.get(equipo_id)

    def listar_equipamiento(self):
        return _ordenados(self._equipamiento)

    def guardar_unidad(self, unidad):
        self._unidades[unidad.identificador] = unidad
        # La base y los recursos de la unidad tambien quedan en sus catalogos
        self.guardar_base(unidad.base)
        for integrante in unidad.dotacion:
            self.guardar_personal(integrante)
        self.guardar_vehiculo(unidad.vehiculo)
        for equipo in unidad.equipamiento:
            self.guardar_equipamiento(equipo)

    def obtener_unidad(self, unidad_id):
        return self._unidades.get(unidad_id)

    def obtener_unidad_de_mision(self, unidad_id):
        return self._unidades.get(unidad_id)

    def obtener_unidad_por_jefe(self, personal_id):
        for unidad in self._unidades.values():
            if unidad.jefe.identificador == personal_id:
                return unidad
        return None

    def listar_unidades(self):
        return _ordenados(self._unidades)


class RepositorioRecursosMongo:
    # Un documento por recurso; la pertenencia a una unidad se guarda en el recurso (unidadId),
    # como propone la seccion 5.7. Se crea uno por solicitud: guarda un mapa de identidad para que
    # cada unidad y cada recurso se construyan una sola vez y todos apunten al mismo objeto
    def __init__(self, database):
        self._bases = database.coleccion("bases")
        self._personal = database.coleccion("personal")
        self._vehiculos = database.coleccion("vehiculos")
        self._equipamiento = database.coleccion("equipamientos")
        self._unidades = database.coleccion("unidades")
        self._emergencias = None
        self._bases_cargadas = {}
        self._unidades_cargadas = {}
        self._libres_cargados = {}

    def vincular_emergencias(self, repositorio_emergencias):
        # Dependencia mutua: para saber si una unidad esta comprometida hay que cargar su mision activa,
        # y para cargar una mision asignada hay que cargar su unidad. Se conectan al armar los repositorios
        self._emergencias = repositorio_emergencias

    def crear_indices(self):
        # Como maximo un vehiculo por unidad; los vehiculos libres no tienen unidadId y quedan fuera del indice
        self._vehiculos.create_index([("unidadId", 1)], unique=True,
                                     partialFilterExpression={"unidadId": {"$exists": True}})
        self._personal.create_index([("unidadId", 1)])
        self._equipamiento.create_index([("unidadId", 1)])
        self._unidades.create_index([("jefeId", 1)])

    # ----- Bases -----
    def guardar_base(self, base):
        self._bases.replace_one({"_id": base.identificador},
                                {"_id": base.identificador, "ubicacion": base.ubicacion}, upsert=True)

    def obtener_base(self, base_id):
        if base_id in self._bases_cargadas:
            return self._bases_cargadas[base_id]
        documento = self._bases.find_one({"_id": base_id})
        if documento is None:
            return None
        base = BaseOperativa(documento["_id"], documento["ubicacion"])
        self._bases_cargadas[base_id] = base
        return base

    def listar_bases(self):
        return [self.obtener_base(documento["_id"]) for documento in self._bases.find().sort("_id", 1)]

    # ----- Personal, vehiculos y equipamiento -----
    def guardar_personal(self, personal):
        self._personal.replace_one({"_id": personal.identificador}, _personalADocumento(personal), upsert=True)

    def obtener_personal(self, personal_id):
        documento = self._personal.find_one({"_id": personal_id})
        if documento is None:
            return None
        if "unidadId" in documento:
            # Un integrante se obtiene desde su unidad, asi es el mismo objeto que la unidad conoce
            return _buscarPorId(self.obtener_unidad(documento["unidadId"]).dotacion, personal_id)
        return self._libre("personal", documento, _aPersonal)

    def listar_personal(self):
        return [self.obtener_personal(documento["_id"]) for documento in self._personal.find().sort("_id", 1)]

    def guardar_vehiculo(self, vehiculo):
        self._vehiculos.replace_one({"_id": vehiculo.identificador}, _vehiculoADocumento(vehiculo), upsert=True)

    def obtener_vehiculo(self, vehiculo_id):
        documento = self._vehiculos.find_one({"_id": vehiculo_id})
        if documento is None:
            return None
        if "unidadId" in documento:
            return self.obtener_unidad(documento["unidadId"]).vehiculo
        return self._libre("vehiculo", documento, _aVehiculo)

    def listar_vehiculos(self):
        return [self.obtener_vehiculo(documento["_id"]) for documento in self._vehiculos.find().sort("_id", 1)]

    def guardar_equipamiento(self, equipo):
        self._equipamiento.replace_one({"_id": equipo.identificador}, _equipoADocumento(equipo), upsert=True)

    def obtener_equipamiento(self, equipo_id):
        documento = self._equipamiento.find_one({"_id": equipo_id})
        if documento is None:
            return None
        if "unidadId" in documento:
            return _buscarPorId(self.obtener_unidad(documento["unidadId"]).equipamiento, equipo_id)
        return self._libre("equipamiento", documento, _aEquipo)

    def listar_equipamiento(self):
        return [self.obtener_equipamiento(documento["_id"]) for documento in self._equipamiento.find().sort("_id", 1)]

    # ----- Unidades -----
    def guardar_unidad(self, unidad):
        self._unidades.replace_one({"_id": unidad.identificador}, {
            "_id": unidad.identificador,
            "baseId": unidad.base.identificador,
            "jefeId": unidad.jefe.identificador,
            "condicionServicio": unidad.condicion_servicio.value,
        }, upsert=True)
        # Primero quedan libres los recursos que la unidad ya no tiene (por ejemplo, el vehiculo reemplazado)
        self._desvincularAusentes(self._personal, unidad, [p.identificador for p in unidad.dotacion])
        self._desvincularAusentes(self._vehiculos, unidad, [unidad.vehiculo.identificador])
        self._desvincularAusentes(self._equipamiento, unidad, [e.identificador for e in unidad.equipamiento])
        # Despues se guardan los recursos actuales con su unidadId
        self.guardar_base(unidad.base)
        for integrante in unidad.dotacion:
            self.guardar_personal(integrante)
        self.guardar_vehiculo(unidad.vehiculo)
        for equipo in unidad.equipamiento:
            self.guardar_equipamiento(equipo)

    def obtener_unidad(self, unidad_id):
        if unidad_id in self._unidades_cargadas:
            return self._unidades_cargadas[unidad_id]
        unidad = self._construirUnidad(unidad_id)
        if unidad is not None and self._emergencias is not None:
            # El compromiso no se guarda: se recupera cargando la emergencia de su mision activa, si la tiene.
            # Al incorporar esa mision, la emergencia vuelve a comprometer esta misma unidad
            self._emergencias.cargar_mision_activa_de(unidad_id)
        return unidad

    def obtener_unidad_de_mision(self, unidad_id):
        # La usa el repositorio de emergencias al reconstruir una mision asignada o en ejecucion:
        # en ese caso el compromiso lo restablece la propia emergencia al incorporar la mision
        if unidad_id in self._unidades_cargadas:
            return self._unidades_cargadas[unidad_id]
        return self._construirUnidad(unidad_id)

    def obtener_unidad_por_jefe(self, personal_id):
        documento = self._unidades.find_one({"jefeId": personal_id})
        if documento is None:
            return None
        return self.obtener_unidad(documento["_id"])

    def listar_unidades(self):
        return [self.obtener_unidad(documento["_id"]) for documento in self._unidades.find().sort("_id", 1)]

    def _construirUnidad(self, unidad_id):
        documento = self._unidades.find_one({"_id": unidad_id})
        if documento is None:
            return None
        dotacion = [_aPersonal(d) for d in self._personal.find({"unidadId": unidad_id}).sort("_id", 1)]
        documento_vehiculo = self._vehiculos.find_one({"unidadId": unidad_id})
        vehiculo = None
        if documento_vehiculo is not None:
            vehiculo = _aVehiculo(documento_vehiculo)
        equipamiento = [_aEquipo(d) for d in self._equipamiento.find({"unidadId": unidad_id}).sort("_id", 1)]
        # El constructor de dominio valida la composicion y vincula cada recurso con la unidad
        unidad = UnidadRespuesta(unidad_id, self.obtener_base(documento["baseId"]),
                                 _buscarPorId(dotacion, documento["jefeId"]), vehiculo, dotacion, equipamiento,
                                 CondicionServicio(documento["condicionServicio"]))
        self._unidades_cargadas[unidad_id] = unidad
        return unidad

    def _libre(self, tipo, documento, construir):
        clave = (tipo, documento["_id"])
        if clave not in self._libres_cargados:
            self._libres_cargados[clave] = construir(documento)
        return self._libres_cargados[clave]

    def _desvincularAusentes(self, coleccion, unidad, identificadores_actuales):
        coleccion.update_many({"unidadId": unidad.identificador, "_id": {"$nin": identificadores_actuales}},
                              {"$unset": {"unidadId": ""}})


def _ordenados(diccionario):
    return [diccionario[clave] for clave in sorted(diccionario)]

def _buscarPorId(recursos, identificador):
    for recurso in recursos:
        if recurso.identificador == identificador:
            return recurso
    return None


# ----- Conversion explicita entre recursos y documentos -----
# Un recurso libre no tiene el campo unidadId (asi queda fuera del indice unico de vehiculos)
_VEHICULOS_POR_CATEGORIA = {
    "TRANSPORTE_PERSONAS": VehiculoTransportePersonas,
    "RESCATE": VehiculoRescate,
    "AMBULANCIA": Ambulancia,
}

def _personalADocumento(personal):
    documento = {
        "_id": personal.identificador,
        "nombre": personal.nombre,
        "competencias": sorted(competencia.value for competencia in personal.competencias),
    }
    if personal.unidad is not None:
        documento["unidadId"] = personal.unidad.identificador
    return documento

def _aPersonal(documento):
    competencias = {Competencia(valor) for valor in documento["competencias"]}
    return Personal(documento["_id"], documento["nombre"], competencias)

def _vehiculoADocumento(vehiculo):
    documento = {"_id": vehiculo.identificador, "categoria": vehiculo.categoria(), "estado": vehiculo.estado.value}
    if vehiculo.categoria() == "TRANSPORTE_PERSONAS":
        documento["capacidadEvacuados"] = vehiculo.capacidad_evacuados
    if vehiculo.unidad is not None:
        documento["unidadId"] = vehiculo.unidad.identificador
    return documento

def _aVehiculo(documento):
    clase = _VEHICULOS_POR_CATEGORIA[documento["categoria"]]
    estado = EstadoRecurso(documento["estado"])
    if clase is VehiculoTransportePersonas:
        return VehiculoTransportePersonas(documento["_id"], documento["capacidadEvacuados"], estado)
    return clase(documento["_id"], estado)

def _equipoADocumento(equipo):
    documento = {"_id": equipo.identificador, "categoria": equipo.categoria.value, "estado": equipo.estado.value}
    if equipo.unidad is not None:
        documento["unidadId"] = equipo.unidad.identificador
    return documento

def _aEquipo(documento):
    return Equipamiento(documento["_id"], CategoriaEquipo(documento["categoria"]), EstadoRecurso(documento["estado"]))
