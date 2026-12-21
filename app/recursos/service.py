from app.bitacora.domain import PerfilUsuario
from app.comun.domain import CatalogoInvalidoError
from app.comun.errores import NoEncontradoError, PermisoDenegadoError
from app.recursos.domain import (
    BaseOperativa,
    Personal,
    VehiculoTransportePersonas,
    VehiculoRescate,
    Ambulancia,
    Equipamiento,
    UnidadRespuesta,
    ResponsableRecursos,
)
from app.recursos.schemas import (
    BaseSchema,
    PersonalSchema,
    VehiculoSchema,
    EquipamientoSchema,
    UnidadDetalleSchema,
)

# Perfiles que pueden consultar recursos: el operador elige unidades y el supervisor ve la actividad general
_CONSULTAN_UNIDADES = (PerfilUsuario.OPERADOR, PerfilUsuario.RESPONSABLE_RECURSOS, PerfilUsuario.SUPERVISOR)
_CONSULTAN_CATALOGO = (PerfilUsuario.RESPONSABLE_RECURSOS, PerfilUsuario.SUPERVISOR)


class ServicioRecursos:
    def __init__(self, repositorio_recursos, bitacora, reloj, generador_ids):
        self._recursos = repositorio_recursos
        self._bitacora = bitacora
        self._reloj = reloj
        self._ids = generador_ids

    # ----- Consultas -----
    def listar_unidades(self, usuario):
        usuario.exigir_perfil(*_CONSULTAN_UNIDADES)
        return [UnidadDetalleSchema.from_domain(unidad) for unidad in self._recursos.listar_unidades()]

    def obtener_unidad(self, usuario, unidad_id):
        usuario.exigir_perfil(*_CONSULTAN_UNIDADES)
        unidad = self._recursos.obtener_unidad(unidad_id)
        if unidad is None:
            return None
        return UnidadDetalleSchema.from_domain(unidad)

    def obtener_mi_unidad(self, usuario):
        # El jefe consulta la unidad que tiene a cargo, segun su vinculo con el personal
        usuario.exigir_perfil(PerfilUsuario.JEFE_UNIDAD)
        unidad = None
        if usuario.personal_id is not None:
            unidad = self._recursos.obtener_unidad_por_jefe(usuario.personal_id)
        if unidad is None:
            raise PermisoDenegadoError("No tenes una unidad a cargo")
        return UnidadDetalleSchema.from_domain(unidad)

    def listar_bases(self, usuario):
        usuario.exigir_perfil(*_CONSULTAN_CATALOGO)
        return [BaseSchema.from_domain(base) for base in self._recursos.listar_bases()]

    def listar_personal(self, usuario):
        usuario.exigir_perfil(*_CONSULTAN_CATALOGO)
        return [PersonalSchema.from_domain(personal) for personal in self._recursos.listar_personal()]

    def listar_vehiculos(self, usuario):
        usuario.exigir_perfil(*_CONSULTAN_CATALOGO)
        return [VehiculoSchema.from_domain(vehiculo) for vehiculo in self._recursos.listar_vehiculos()]

    def listar_equipamiento(self, usuario):
        usuario.exigir_perfil(*_CONSULTAN_CATALOGO)
        return [EquipamientoSchema.from_domain(equipo) for equipo in self._recursos.listar_equipamiento()]

    # ----- CU-19: altas del catalogo -----
    def registrar_base(self, usuario, datos):
        usuario.exigir_perfil(PerfilUsuario.RESPONSABLE_RECURSOS)
        base = BaseOperativa(self._ids.nuevo("BA"), datos.ubicacion)
        self._recursos.guardar_base(base)
        self._registrar(usuario, "REGISTRAR_BASE", [("BASE", base.identificador)], [("ubicacion", "", base.ubicacion)])
        return BaseSchema.from_domain(base)

    def registrar_personal(self, usuario, datos):
        usuario.exigir_perfil(PerfilUsuario.RESPONSABLE_RECURSOS)
        personal = Personal(self._ids.nuevo("PE"), datos.nombre, datos.competencias)
        self._recursos.guardar_personal(personal)
        self._registrar(usuario, "REGISTRAR_PERSONAL", [("PERSONAL", personal.identificador)],
                        [("competencias", "", _textoCompetencias(personal))])
        return PersonalSchema.from_domain(personal)

    def registrar_vehiculo(self, usuario, datos):
        usuario.exigir_perfil(PerfilUsuario.RESPONSABLE_RECURSOS)
        identificador = self._ids.nuevo("VE")
        # Traduccion de la categoria recibida por la API a la clase de vehiculo correspondiente
        categoria = datos.categoria.strip().upper()
        if categoria == "TRANSPORTE_PERSONAS":
            vehiculo = VehiculoTransportePersonas(identificador, datos.capacidad_evacuados)
        elif categoria == "RESCATE":
            vehiculo = VehiculoRescate(identificador)
        elif categoria == "AMBULANCIA":
            vehiculo = Ambulancia(identificador)
        else:
            raise CatalogoInvalidoError(f"La categoria de vehiculo {datos.categoria} no pertenece al catalogo")
        self._recursos.guardar_vehiculo(vehiculo)
        self._registrar(usuario, "REGISTRAR_VEHICULO", [("VEHICULO", vehiculo.identificador)],
                        [("categoria", "", vehiculo.categoria())])
        return VehiculoSchema.from_domain(vehiculo)

    def registrar_equipamiento(self, usuario, datos):
        usuario.exigir_perfil(PerfilUsuario.RESPONSABLE_RECURSOS)
        equipo = Equipamiento(self._ids.nuevo("EQ"), datos.categoria)
        self._recursos.guardar_equipamiento(equipo)
        self._registrar(usuario, "REGISTRAR_EQUIPAMIENTO", [("EQUIPAMIENTO", equipo.identificador)],
                        [("categoria", "", equipo.categoria.value)])
        return EquipamientoSchema.from_domain(equipo)

    def crear_unidad(self, usuario, datos):
        # El dominio exige base, jefe y vehiculo, y rechaza recursos que ya pertenecen a otra unidad
        usuario.exigir_perfil(PerfilUsuario.RESPONSABLE_RECURSOS)
        base = _existente(self._recursos.obtener_base(datos.base_id), "la base", datos.base_id)
        jefe = self._personal(datos.jefe_id)
        vehiculo = self._vehiculo(datos.vehiculo_id)
        dotacion = [self._personal(personal_id) for personal_id in datos.dotacion_ids]
        equipamiento = [self._equipo(equipo_id) for equipo_id in datos.equipamiento_ids]
        unidad = UnidadRespuesta(self._ids.nuevo("UN"), base, jefe, vehiculo, dotacion, equipamiento)
        self._recursos.guardar_unidad(unidad)
        self._registrar(usuario, "CREAR_UNIDAD", [("UNIDAD", unidad.identificador), ("BASE", base.identificador)],
                        [("jefe", "", jefe.identificador), ("vehiculo", "", vehiculo.identificador)])
        return UnidadDetalleSchema.from_domain(unidad)

    # ----- CU-17: composicion de la unidad -----
    def agregar_integrante(self, usuario, unidad_id, datos):
        responsable = _responsable(usuario)
        unidad = self._unidad(unidad_id)
        personal = self._personal(datos.personal_id)
        responsable.agregar_integrante(unidad, personal)
        self._recursos.guardar_unidad(unidad)
        self._registrar(usuario, "AGREGAR_INTEGRANTE", [("UNIDAD", unidad_id), ("PERSONAL", personal.identificador)],
                        [("dotacion", "", personal.identificador)])
        return UnidadDetalleSchema.from_domain(unidad)

    def retirar_integrante(self, usuario, unidad_id, personal_id):
        responsable = _responsable(usuario)
        unidad = self._unidad(unidad_id)
        personal = self._personal(personal_id)
        responsable.retirar_integrante(unidad, personal)
        self._recursos.guardar_unidad(unidad)
        self._registrar(usuario, "RETIRAR_INTEGRANTE", [("UNIDAD", unidad_id), ("PERSONAL", personal_id)],
                        [("dotacion", personal_id, "")])
        return UnidadDetalleSchema.from_domain(unidad)

    def reemplazar_vehiculo(self, usuario, unidad_id, datos):
        responsable = _responsable(usuario)
        unidad = self._unidad(unidad_id)
        nuevo = self._vehiculo(datos.vehiculo_id)
        anterior = unidad.vehiculo.identificador
        responsable.reemplazar_vehiculo(unidad, nuevo)
        self._recursos.guardar_unidad(unidad)
        self._registrar(usuario, "REEMPLAZAR_VEHICULO",
                        [("UNIDAD", unidad_id), ("VEHICULO", anterior), ("VEHICULO", nuevo.identificador)],
                        [("vehiculo", anterior, nuevo.identificador)])
        return UnidadDetalleSchema.from_domain(unidad)

    def agregar_equipamiento(self, usuario, unidad_id, datos):
        responsable = _responsable(usuario)
        unidad = self._unidad(unidad_id)
        equipo = self._equipo(datos.equipo_id)
        responsable.agregar_equipamiento(unidad, equipo)
        self._recursos.guardar_unidad(unidad)
        self._registrar(usuario, "AGREGAR_EQUIPAMIENTO", [("UNIDAD", unidad_id), ("EQUIPAMIENTO", equipo.identificador)],
                        [("equipamiento", "", equipo.identificador)])
        return UnidadDetalleSchema.from_domain(unidad)

    def retirar_equipamiento(self, usuario, unidad_id, equipo_id):
        responsable = _responsable(usuario)
        unidad = self._unidad(unidad_id)
        equipo = self._equipo(equipo_id)
        responsable.retirar_equipamiento(unidad, equipo)
        self._recursos.guardar_unidad(unidad)
        self._registrar(usuario, "RETIRAR_EQUIPAMIENTO", [("UNIDAD", unidad_id), ("EQUIPAMIENTO", equipo_id)],
                        [("equipamiento", equipo_id, "")])
        return UnidadDetalleSchema.from_domain(unidad)

    # ----- CU-18: condicion de servicio -----
    def cambiar_condicion(self, usuario, unidad_id, datos):
        responsable = _responsable(usuario)
        unidad = self._unidad(unidad_id)
        anterior = unidad.condicion_servicio.value
        responsable.cambiar_condicion(unidad, datos.condicion)
        self._recursos.guardar_unidad(unidad)
        self._registrar(usuario, "CAMBIAR_CONDICION_UNIDAD", [("UNIDAD", unidad_id)],
                        [("condicionServicio", anterior, unidad.condicion_servicio.value)])
        return UnidadDetalleSchema.from_domain(unidad)

    # ----- Competencias y condicion operativa de los recursos -----
    def agregar_competencia(self, usuario, personal_id, datos):
        responsable = _responsable(usuario)
        personal = self._personal(personal_id)
        anterior = _textoCompetencias(personal)
        responsable.agregar_competencia(personal, datos.competencia)
        self._recursos.guardar_personal(personal)
        self._registrar(usuario, "AGREGAR_COMPETENCIA", _recursosAfectados("PERSONAL", personal),
                        [("competencias", anterior, _textoCompetencias(personal))])
        return PersonalSchema.from_domain(personal)

    def quitar_competencia(self, usuario, personal_id, datos):
        responsable = _responsable(usuario)
        personal = self._personal(personal_id)
        anterior = _textoCompetencias(personal)
        responsable.quitar_competencia(personal, datos.competencia)
        self._recursos.guardar_personal(personal)
        self._registrar(usuario, "QUITAR_COMPETENCIA", _recursosAfectados("PERSONAL", personal),
                        [("competencias", anterior, _textoCompetencias(personal))])
        return PersonalSchema.from_domain(personal)

    def cambiar_estado_vehiculo(self, usuario, vehiculo_id, datos):
        responsable = _responsable(usuario)
        vehiculo = self._vehiculo(vehiculo_id)
        anterior = vehiculo.estado.value
        responsable.cambiar_estado_recurso(vehiculo, datos.estado)
        self._recursos.guardar_vehiculo(vehiculo)
        self._registrar(usuario, "CAMBIAR_ESTADO_RECURSO", _recursosAfectados("VEHICULO", vehiculo),
                        [("estado", anterior, vehiculo.estado.value)])
        return VehiculoSchema.from_domain(vehiculo)

    def cambiar_estado_equipamiento(self, usuario, equipo_id, datos):
        responsable = _responsable(usuario)
        equipo = self._equipo(equipo_id)
        anterior = equipo.estado.value
        responsable.cambiar_estado_recurso(equipo, datos.estado)
        self._recursos.guardar_equipamiento(equipo)
        self._registrar(usuario, "CAMBIAR_ESTADO_RECURSO", _recursosAfectados("EQUIPAMIENTO", equipo),
                        [("estado", anterior, equipo.estado.value)])
        return EquipamientoSchema.from_domain(equipo)

    # ----- Uso interno -----
    def _unidad(self, unidad_id):
        return _existente(self._recursos.obtener_unidad(unidad_id), "la unidad", unidad_id)

    def _personal(self, personal_id):
        return _existente(self._recursos.obtener_personal(personal_id), "el integrante", personal_id)

    def _vehiculo(self, vehiculo_id):
        return _existente(self._recursos.obtener_vehiculo(vehiculo_id), "el vehiculo", vehiculo_id)

    def _equipo(self, equipo_id):
        return _existente(self._recursos.obtener_equipamiento(equipo_id), "el equipo", equipo_id)

    def _registrar(self, usuario, operacion, recursos, cambios):
        self._bitacora.registrar(usuario, self._reloj.ahora(), operacion, recursos, cambios)


def _responsable(usuario):
    # Solo el responsable de recursos modifica el catalogo y la composicion de las unidades
    usuario.exigir_perfil(PerfilUsuario.RESPONSABLE_RECURSOS)
    return ResponsableRecursos(usuario.identificador, usuario.nombre)

def _existente(recurso, descripcion, identificador):
    if recurso is None:
        raise NoEncontradoError(f"No existe {descripcion} {identificador}")
    return recurso

def _textoCompetencias(personal):
    return ", ".join(sorted(competencia.value for competencia in personal.competencias))

def _recursosAfectados(tipo, recurso):
    # Si el recurso integra una unidad, el registro tambien la identifica
    afectados = [(tipo, recurso.identificador)]
    if recurso.unidad is not None:
        afectados.append(("UNIDAD", recurso.unidad.identificador))
    return afectados
