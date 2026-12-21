import pytest

from app.avisos.domain import AvisoNoPendienteError, ReportanteNoAutorizadoError
from app.avisos.schemas import AvisoCrearSchema, NotaCrearSchema, AceptacionSchema, DescarteSchema
from app.comun.domain import TipoSituacion, Gravedad, JustificacionVaciaError
from app.comun.errores import PermisoDenegadoError, NoEncontradoError


def datosAviso(tipo=TipoSituacion.INUNDACION, gravedad=Gravedad.MEDIA):
    return AvisoCrearSchema(ubicacion="Ruta 8 km 40", tipo=tipo, gravedad_estimada=gravedad,
                            descripcion="Agua en la calzada")

def operaciones(repositorios, recurso_id=None):
    return [registro.operacion for registro in repositorios.bitacora.consultar(recurso_id)]

#--------------------------------------  CU-01 Registro
def test_reportante_registra_aviso_pendiente_y_queda_en_bitacora(servicio_avisos, repositorios, ana):
    aviso = servicio_avisos.registrar_aviso(ana, datosAviso())
    assert aviso.estado == "Pendiente"
    assert aviso.reportante_id == "R1"
    assert aviso.evaluacion is None
    assert repositorios.avisos.obtener(aviso.identificador) is not None
    assert operaciones(repositorios, aviso.identificador) == ["REGISTRAR_AVISO"]

def test_un_operador_no_puede_registrar_avisos(servicio_avisos, repositorios, luis):
    with pytest.raises(PermisoDenegadoError):
        servicio_avisos.registrar_aviso(luis, datosAviso())
    assert repositorios.avisos.listar() == []
    assert operaciones(repositorios) == []

#--------------------------------------  PV01 Cada reportante ve solo lo propio
def test_pv01_cada_reportante_lista_solo_sus_avisos(servicio_avisos, ana, beto):
    propio_ana = servicio_avisos.registrar_aviso(ana, datosAviso())
    propio_beto = servicio_avisos.registrar_aviso(beto, datosAviso(TipoSituacion.INCENDIO))
    assert [a.identificador for a in servicio_avisos.listar_avisos(ana)] == [propio_ana.identificador]
    assert [a.identificador for a in servicio_avisos.listar_avisos(beto)] == [propio_beto.identificador]

def test_pv01_un_aviso_ajeno_se_informa_como_inexistente(servicio_avisos, ana, beto):
    aviso = servicio_avisos.registrar_aviso(ana, datosAviso())
    assert servicio_avisos.obtener_aviso(beto, aviso.identificador) is None
    assert servicio_avisos.obtener_aviso(ana, aviso.identificador).identificador == aviso.identificador

def test_pv01_la_emergencia_de_un_aviso_ajeno_no_se_puede_consultar(
        servicio_avisos, servicio_emergencias, ana, beto, luis):
    aviso = servicio_avisos.registrar_aviso(ana, datosAviso())
    servicio_avisos.aceptar_aviso(luis, aviso.identificador, AceptacionSchema(
        tipo_confirmado=TipoSituacion.INUNDACION, gravedad_confirmada=Gravedad.ALTA))
    assert servicio_emergencias.obtener_vista_reportante(beto, aviso.identificador) is None
    vista = servicio_emergencias.obtener_vista_reportante(ana, aviso.identificador)
    assert vista.estado == "ABIERTA"
    assert vista.gravedad == Gravedad.ALTA

def test_el_operador_lista_todos_y_puede_filtrar_pendientes(servicio_avisos, ana, beto, luis):
    primero = servicio_avisos.registrar_aviso(ana, datosAviso())
    servicio_avisos.registrar_aviso(beto, datosAviso())
    servicio_avisos.descartar_aviso(luis, primero.identificador, DescarteSchema(justificacion="Duplicado"))
    assert len(servicio_avisos.listar_avisos(luis)) == 2
    assert len(servicio_avisos.listar_avisos(luis, "Pendiente")) == 1

#--------------------------------------  CU-02 Notas
def test_el_reportante_agrega_nota_a_su_aviso(servicio_avisos, repositorios, ana):
    aviso = servicio_avisos.registrar_aviso(ana, datosAviso())
    actualizado = servicio_avisos.agregar_nota(ana, aviso.identificador, NotaCrearSchema(texto="Sube el agua"))
    assert [nota.texto for nota in actualizado.notas] == ["Sube el agua"]
    # Se relee desde el repositorio: la nota tiene que haber quedado guardada
    guardado = repositorios.avisos.obtener(aviso.identificador)
    assert [(nota.autor, nota.texto) for nota in guardado.notas] == [("R1", "Sube el agua")]

def test_otro_reportante_no_puede_agregar_nota(servicio_avisos, repositorios, ana, beto):
    aviso = servicio_avisos.registrar_aviso(ana, datosAviso())
    with pytest.raises(ReportanteNoAutorizadoError):
        servicio_avisos.agregar_nota(beto, aviso.identificador, NotaCrearSchema(texto="intruso"))
    assert repositorios.avisos.obtener(aviso.identificador).notas == ()

def test_nota_sobre_aviso_inexistente(servicio_avisos, ana):
    with pytest.raises(NoEncontradoError):
        servicio_avisos.agregar_nota(ana, "AV-999", NotaCrearSchema(texto="hola"))

#--------------------------------------  PV02 Aceptacion
def test_pv02_aceptar_crea_emergencia_y_registra_ambas_operaciones(servicio_avisos, repositorios, ana, luis):
    aviso = servicio_avisos.registrar_aviso(ana, datosAviso())
    aceptado = servicio_avisos.aceptar_aviso(luis, aviso.identificador, AceptacionSchema(
        tipo_confirmado=TipoSituacion.INCENDIO, gravedad_confirmada=Gravedad.ALTA))
    assert aceptado.estado == "Aceptado"
    assert repositorios.avisos.obtener(aviso.identificador).estado.nombre == "Aceptado"
    emergencia_id = aceptado.evaluacion.emergencia_id
    emergencia = repositorios.emergencias.obtener(emergencia_id)
    assert emergencia.tipo == TipoSituacion.INCENDIO
    assert emergencia.aviso_origen.identificador == aviso.identificador
    assert operaciones(repositorios, emergencia_id) == ["ACEPTAR_AVISO", "CREAR_EMERGENCIA"]
    registro = repositorios.bitacora.consultar(operacion="ACEPTAR_AVISO")[0]
    assert [(c.atributo, c.valor_anterior, c.valor_nuevo) for c in registro.cambios][1] == \
        ("tipo", "INUNDACION", "INCENDIO")

def test_pv02_un_aviso_ya_aceptado_no_crea_otra_emergencia(servicio_avisos, repositorios, ana, luis):
    aviso = servicio_avisos.registrar_aviso(ana, datosAviso())
    datos = AceptacionSchema(tipo_confirmado=TipoSituacion.INUNDACION, gravedad_confirmada=Gravedad.MEDIA)
    servicio_avisos.aceptar_aviso(luis, aviso.identificador, datos)
    with pytest.raises(AvisoNoPendienteError):
        servicio_avisos.aceptar_aviso(luis, aviso.identificador, datos)
    assert len(repositorios.emergencias.listar_abiertas()) == 1
    assert operaciones(repositorios).count("CREAR_EMERGENCIA") == 1

def test_un_reportante_no_puede_aceptar(servicio_avisos, repositorios, ana):
    aviso = servicio_avisos.registrar_aviso(ana, datosAviso())
    with pytest.raises(PermisoDenegadoError):
        servicio_avisos.aceptar_aviso(ana, aviso.identificador, AceptacionSchema(
            tipo_confirmado=TipoSituacion.INUNDACION, gravedad_confirmada=Gravedad.MEDIA))
    assert repositorios.avisos.obtener(aviso.identificador).esta_pendiente()

#--------------------------------------  CU-06 Descarte
def test_descartar_guarda_la_justificacion_como_motivo(servicio_avisos, repositorios, ana, luis):
    aviso = servicio_avisos.registrar_aviso(ana, datosAviso())
    descartado = servicio_avisos.descartar_aviso(luis, aviso.identificador,
                                                 DescarteSchema(justificacion="Falsa alarma"))
    assert descartado.estado == "Descartado"
    assert descartado.evaluacion.justificacion == "Falsa alarma"
    assert repositorios.avisos.obtener(aviso.identificador).estado.justificacion == "Falsa alarma"
    assert repositorios.bitacora.consultar(operacion="DESCARTAR_AVISO")[0].motivo == "Falsa alarma"

def test_pv18_descarte_sin_justificacion_no_cambia_nada_ni_registra(servicio_avisos, repositorios, ana, luis):
    aviso = servicio_avisos.registrar_aviso(ana, datosAviso())
    with pytest.raises(JustificacionVaciaError):
        servicio_avisos.descartar_aviso(luis, aviso.identificador, DescarteSchema(justificacion="  "))
    assert repositorios.avisos.obtener(aviso.identificador).esta_pendiente()
    assert operaciones(repositorios, aviso.identificador) == ["REGISTRAR_AVISO"]
