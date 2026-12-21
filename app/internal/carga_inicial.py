from app.bitacora.domain import PerfilUsuario
from app.identidad.domain import Usuario

# Carga inicial reproducible de cuentas para demostrar los cinco perfiles (seccion 9 del enunciado).
# Los jefes se vinculan con un integrante del personal, que se carga en la etapa de recursos
CUENTAS_DEMO = (
    ("R1", "Ana Reportante", PerfilUsuario.REPORTANTE, None),
    ("R2", "Beto Reportante", PerfilUsuario.REPORTANTE, None),
    ("O1", "Luis Operador", PerfilUsuario.OPERADOR, None),
    ("RR1", "Marta Responsable", PerfilUsuario.RESPONSABLE_RECURSOS, None),
    ("J1", "Bruno Jefe", PerfilUsuario.JEFE_UNIDAD, "P1"),
    ("J2", "Dani Jefe", PerfilUsuario.JEFE_UNIDAD, "P4"),
    ("S1", "Sofia Supervisora", PerfilUsuario.SUPERVISOR, None),
)


def cargarCuentasDemo(repositorio_cuentas):
    # guardar reemplaza si ya existe: correrla en cada arranque no duplica cuentas
    for identificador, nombre, perfil, personal_id in CUENTAS_DEMO:
        repositorio_cuentas.guardar(Usuario(identificador, nombre, perfil, personal_id))
