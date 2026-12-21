from app.comun.domain import TipoSituacion, Gravedad
from app.avisos.domain import Aviso, Reportante, Nota, Pendiente, Descartado, Aceptado


class RepositorioAvisosEnMemoria:
    # Cumple el mismo contrato que el repositorio de Mongo: sirve para probar los services sin base
    def __init__(self):
        self._avisos = {}

    def guardar(self, aviso):
        self._avisos[aviso.identificador] = aviso

    def obtener(self, aviso_id):
        return self._avisos.get(aviso_id)

    def listar(self, estado=None):
        avisos = [aviso for aviso in self._avisos.values()
                  if estado is None or aviso.estado.nombre == estado]
        return sorted(avisos, key=lambda aviso: aviso.fecha_registro, reverse=True)

    def listar_por_reportante(self, reportante_id):
        avisos = [aviso for aviso in self._avisos.values()
                  if aviso.reportante.identificador == reportante_id]
        return sorted(avisos, key=lambda aviso: aviso.fecha_registro, reverse=True)


class RepositorioAvisosMongo:
    def __init__(self, database):
        self._coleccion = database.coleccion("avisos")

    def crear_indices(self):
        # Avisos propios de un reportante, del mas reciente al mas antiguo
        self._coleccion.create_index([("reportante.identificador", 1), ("fechaRegistro", -1)])

    def guardar(self, aviso):
        self._coleccion.replace_one({"_id": aviso.identificador}, _aDocumento(aviso), upsert=True)

    def obtener(self, aviso_id):
        documento = self._coleccion.find_one({"_id": aviso_id})
        if documento is None:
            return None
        return _aAviso(documento)

    def listar(self, estado=None):
        filtro = {}
        if estado is not None:
            filtro["estado.nombre"] = estado
        return [_aAviso(documento) for documento in self._coleccion.find(filtro).sort("fechaRegistro", -1)]

    def listar_por_reportante(self, reportante_id):
        documentos = self._coleccion.find({"reportante.identificador": reportante_id}).sort("fechaRegistro", -1)
        return [_aAviso(documento) for documento in documentos]


# Conversion explicita entre Aviso y documento (seccion 5.7: las notas y la evaluacion se embeben)
def _aDocumento(aviso):
    return {
        "_id": aviso.identificador,
        "ubicacion": aviso.ubicacion,
        "tipo": aviso.tipo.value,
        "gravedadEstimada": aviso.gravedad_estimada.value,
        "descripcion": aviso.descripcion,
        "reportante": {"identificador": aviso.reportante.identificador, "nombre": aviso.reportante.nombre},
        "fechaRegistro": aviso.fecha_registro,
        "estado": _estadoADocumento(aviso.estado),
        "notas": [{"autor": nota.autor, "texto": nota.texto, "fechaHora": nota.fecha_hora}
                  for nota in aviso.notas],
    }

def _estadoADocumento(estado):
    # El nombre del estado actua como discriminador; cada estado aporta sus propios datos
    documento = {"nombre": estado.nombre}
    if estado.nombre == Descartado.nombre:
        documento["operador"] = estado.operador
        documento["justificacion"] = estado.justificacion
        documento["fechaHora"] = estado.fecha_hora
    elif estado.nombre == Aceptado.nombre:
        documento["operador"] = estado.operador
        documento["fechaHora"] = estado.fecha_hora
        documento["tipoConfirmado"] = estado.tipo_confirmado.value
        documento["gravedadConfirmada"] = estado.gravedad_confirmada.value
        documento["emergenciaId"] = estado.id_emergencia
    return documento

def _aAviso(documento):
    reportante = Reportante(documento["reportante"]["identificador"], documento["reportante"]["nombre"])
    notas = [Nota(nota["autor"], nota["texto"], nota["fechaHora"]) for nota in documento["notas"]]
    return Aviso.reconstituir(documento["_id"], documento["ubicacion"], TipoSituacion(documento["tipo"]),
                              Gravedad(documento["gravedadEstimada"]), documento["descripcion"], reportante,
                              documento["fechaRegistro"], _aEstado(documento["estado"]), notas)

def _aEstado(documento):
    if documento["nombre"] == Descartado.nombre:
        return Descartado(documento["operador"], documento["justificacion"], documento["fechaHora"])
    if documento["nombre"] == Aceptado.nombre:
        return Aceptado(documento["operador"], documento["fechaHora"], TipoSituacion(documento["tipoConfirmado"]),
                        Gravedad(documento["gravedadConfirmada"]), documento["emergenciaId"])
    return Pendiente()
