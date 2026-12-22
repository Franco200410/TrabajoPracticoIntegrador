import pytest
from datetime import timedelta

from app.bitacora.domain import PerfilUsuario
from app.comun.domain import DatoInvalidoError
from app.comun.errores import NoAutenticadoError
from app.identidad.domain import Cuenta
from app.internal.carga_inicial import cargarCuentasDemo
from app.internal.seguridad import huellaToken

from conftest import CLAVE_DEMO


def mensajeDeError(funcion, *argumentos):
    with pytest.raises(NoAutenticadoError) as error:
        funcion(*argumentos)
    return str(error.value)

#--------------------------------------  CU-23 Inicio de sesion
def test_inicio_de_sesion_con_credenciales_validas(servicio_identidad, reloj):
    sesion = servicio_identidad.iniciar_sesion("O1", CLAVE_DEMO)
    assert sesion.token_type == "bearer"
    assert sesion.vence == reloj.ahora() + timedelta(hours=8)
    assert sesion.usuario.identificador == "O1"
    assert sesion.usuario.perfil == PerfilUsuario.OPERADOR

def test_el_token_identifica_al_usuario_con_el_perfil_de_su_cuenta(servicio_identidad):
    token = servicio_identidad.iniciar_sesion("J1", CLAVE_DEMO).access_token
    usuario = servicio_identidad.usuario_de_token(token)
    assert usuario.identificador == "J1"
    assert usuario.perfil == PerfilUsuario.JEFE_UNIDAD
    assert usuario.personal_id == "P1"

def test_el_identificador_admite_espacios_alrededor(servicio_identidad):
    assert servicio_identidad.iniciar_sesion("  S1 ", CLAVE_DEMO).usuario.identificador == "S1"

#--------------------------------------  CU-23 Credenciales rechazadas
def test_contrasena_incorrecta(servicio_identidad):
    assert mensajeDeError(servicio_identidad.iniciar_sesion, "O1", "otra-clave") == "Usuario o contrasena incorrectos"

def test_usuario_inexistente_da_el_mismo_mensaje(servicio_identidad):
    inexistente = mensajeDeError(servicio_identidad.iniciar_sesion, "X9", CLAVE_DEMO)
    incorrecta = mensajeDeError(servicio_identidad.iniciar_sesion, "O1", "otra-clave")
    assert inexistente == incorrecta

def test_contrasena_vacia(servicio_identidad):
    mensajeDeError(servicio_identidad.iniciar_sesion, "O1", "")

def test_cuenta_deshabilitada(servicio_identidad, repositorios, hasheador):
    repositorios.cuentas.guardar(Cuenta("O9", "Operador de baja", PerfilUsuario.OPERADOR,
                                        hasheador.hashear(CLAVE_DEMO), habilitada=False))
    assert mensajeDeError(servicio_identidad.iniciar_sesion, "O9", CLAVE_DEMO) == "Usuario o contrasena incorrectos"

#--------------------------------------  Sesiones
def test_token_inventado(servicio_identidad):
    mensajeDeError(servicio_identidad.usuario_de_token, "token-inventado")

def test_la_sesion_vence_a_las_ocho_horas(servicio_identidad, reloj):
    inicio = reloj.ahora()
    token = servicio_identidad.iniciar_sesion("O1", CLAVE_DEMO).access_token
    reloj.avanzar_a(inicio + timedelta(hours=7, minutes=59))
    assert servicio_identidad.usuario_de_token(token).identificador == "O1"
    reloj.avanzar_a(inicio + timedelta(hours=8))
    mensajeDeError(servicio_identidad.usuario_de_token, token)

def test_cerrar_sesion_invalida_solo_ese_token(servicio_identidad):
    primera = servicio_identidad.iniciar_sesion("S1", CLAVE_DEMO).access_token
    segunda = servicio_identidad.iniciar_sesion("S1", CLAVE_DEMO).access_token
    assert primera != segunda
    servicio_identidad.cerrar_sesion(primera)
    mensajeDeError(servicio_identidad.usuario_de_token, primera)
    assert servicio_identidad.usuario_de_token(segunda).identificador == "S1"

def test_deshabilitar_la_cuenta_corta_sus_sesiones(servicio_identidad, repositorios):
    token = servicio_identidad.iniciar_sesion("R1", CLAVE_DEMO).access_token
    cuenta = repositorios.cuentas.obtener("R1")
    repositorios.cuentas.guardar(Cuenta(cuenta.identificador, cuenta.nombre, cuenta.perfil, cuenta.hash_contrasena,
                                        cuenta.personal_id, habilitada=False))
    mensajeDeError(servicio_identidad.usuario_de_token, token)

def test_la_base_guarda_la_huella_del_token_y_no_el_token(servicio_identidad, repositorios):
    token = servicio_identidad.iniciar_sesion("O1", CLAVE_DEMO).access_token
    assert repositorios.sesiones.obtener(token) is None
    assert repositorios.sesiones.obtener(huellaToken(token)).usuario_id == "O1"

#--------------------------------------  Contrasenas y carga inicial
def test_la_contrasena_se_guarda_solo_como_hash(servicio_identidad, repositorios, hasheador):
    hash_r1 = repositorios.cuentas.obtener("R1").hash_contrasena
    hash_r2 = repositorios.cuentas.obtener("R2").hash_contrasena
    assert CLAVE_DEMO not in hash_r1
    assert hash_r1.startswith("pbkdf2_sha256$")
    # Misma contrasena, distinta sal: hashes distintos
    assert hash_r1 != hash_r2
    assert hasheador.verificar(CLAVE_DEMO, hash_r1)
    assert not hasheador.verificar("otra-clave", hash_r1)

def test_no_se_hashea_una_contrasena_vacia(hasheador):
    with pytest.raises(DatoInvalidoError):
        hasheador.hashear("  ")

def test_la_carga_inicial_no_rehace_cuentas_existentes(servicio_identidad, repositorios, hasheador):
    antes = repositorios.cuentas.obtener("J2").hash_contrasena
    cargarCuentasDemo(repositorios.cuentas, hasheador, "otra-clave")
    assert repositorios.cuentas.obtener("J2").hash_contrasena == antes
    assert servicio_identidad.iniciar_sesion("J2", CLAVE_DEMO).usuario.personal_id == "P4"
