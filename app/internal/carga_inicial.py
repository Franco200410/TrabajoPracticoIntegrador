from app.bitacora.domain import PerfilUsuario
from app.identidad.domain import Cuenta
from app.recursos.domain import (
    BaseOperativa,
    Personal,
    Competencia,
    VehiculoTransportePersonas,
    VehiculoRescate,
    Ambulancia,
    Equipamiento,
    CategoriaEquipo,
    UnidadRespuesta,
)

# Carga inicial reproducible para demostrar los cinco perfiles y los escenarios PV (seccion 9 del enunciado).
# Cada jefe se vincula con el integrante del personal que es jefe de su unidad.
# Todas las cuentas de demo usan la contrasena de CRCE_CLAVE_DEMO (documentada en el README)
CUENTAS_DEMO = (
    ("R1", "Ana Reportante", PerfilUsuario.REPORTANTE, None),
    ("R2", "Beto Reportante", PerfilUsuario.REPORTANTE, None),
    ("O1", "Luis Operador", PerfilUsuario.OPERADOR, None),
    ("RR1", "Marta Responsable", PerfilUsuario.RESPONSABLE_RECURSOS, None),
    ("J1", "Bruno Jefe", PerfilUsuario.JEFE_UNIDAD, "P1"),
    ("J2", "Dani Jefe", PerfilUsuario.JEFE_UNIDAD, "P4"),
    ("S1", "Sofia Supervisora", PerfilUsuario.SUPERVISOR, None),
)

C = Competencia.CONDUCCION
E = Competencia.EVACUACION
R = Competencia.RESCATE
P = Competencia.PRIMEROS_AUXILIOS


def cargarCuentasDemo(repositorio_cuentas, hasheador, clave_demo):
    # Solo crea las cuentas que faltan: no duplica cuentas ni vuelve a hashear en cada arranque
    for identificador, nombre, perfil, personal_id in CUENTAS_DEMO:
        if repositorio_cuentas.obtener(identificador) is None:
            repositorio_cuentas.guardar(Cuenta(identificador, nombre, perfil, hasheador.hashear(clave_demo),
                                               personal_id))


def cargarRecursosDemo(repositorio_recursos):
    # Solo carga si la base esta vacia: no pisa los cambios hechos despues desde la API
    if repositorio_recursos.obtener_unidad("U1") is not None:
        return
    norte = BaseOperativa("B1", "Base Norte")
    sur = BaseOperativa("B2", "Base Sur")
    unidades = (
        # U1: apta para rescate (conductor, dos rescatistas, vehiculo y equipo de rescate). Jefe: cuenta J1
        UnidadRespuesta("U1", norte, Personal("P1", "Bruno", {C}), VehiculoRescate("V1"),
                        [Personal("P2", "Carla", {R}), Personal("P3", "Dario", {R})],
                        [Equipamiento("EQ1", CategoriaEquipo.EQUIPO_RESCATE)]),
        # U2: le falta un rescatista (PV07); con Hugo (P8) queda apta. Jefe: cuenta J2
        UnidadRespuesta("U2", sur, Personal("P4", "Dani", {C}), VehiculoRescate("V2"),
                        [Personal("P5", "Eva", {R})],
                        [Equipamiento("EQ2", CategoriaEquipo.EQUIPO_RESCATE)]),
        # U3 y U4: evacuacion con capacidad 6 y 12 (PV06)
        UnidadRespuesta("U3", norte, Personal("P6", "Fede", {C}), VehiculoTransportePersonas("V3", 6),
                        [Personal("P7", "Gabi", {E})]),
        UnidadRespuesta("U4", sur, Personal("P9", "Ines", {C}), VehiculoTransportePersonas("V4", 12),
                        [Personal("P10", "Juan", {E})]),
        # U5: apta para asistencia sanitaria
        UnidadRespuesta("U5", norte, Personal("P11", "Karen", {C}), Ambulancia("V5"),
                        [Personal("P12", "Leo", {P})],
                        [Equipamiento("EQ5", CategoriaEquipo.EQUIPO_SANITARIO)]),
        # U6: personal y equipo sanitario, pero sin ambulancia (PV08)
        UnidadRespuesta("U6", sur, Personal("P13", "Mara", {C}), VehiculoTransportePersonas("V6", 10),
                        [Personal("P14", "Nico", {P})],
                        [Equipamiento("EQ6", CategoriaEquipo.EQUIPO_SANITARIO)]),
    )
    for unidad in unidades:
        repositorio_recursos.guardar_unidad(unidad)
    # Recursos libres para incorporar o reemplazar
    repositorio_recursos.guardar_personal(Personal("P8", "Hugo", {R}))
    repositorio_recursos.guardar_vehiculo(VehiculoRescate("V7"))
    repositorio_recursos.guardar_equipamiento(Equipamiento("EQ7", CategoriaEquipo.EQUIPO_RESCATE))
