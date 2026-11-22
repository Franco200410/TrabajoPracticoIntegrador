# Avance 1 — Avisos y notas

## 1. Diagrama de clases

```mermaid
classDiagram
    direction LR

    class Aviso {
        <<entity>>
        +str identificador
        +str ubicacion
        +TipoSituacion tipo
        +Gravedad gravedad_estimada
        +str descripcion
        +Reportante reportante
        +datetime fecha_registro
        +EstadoAviso estado
        +tuple~Nota~ notas
        +registrar(identificador, ubicacion, tipo, gravedad_estimada, descripcion, reportante, fecha_registro) Aviso$
        +reconstituir(identificador, ubicacion, tipo, gravedad_estimada, descripcion, reportante, fecha_registro, estado, notas) Aviso$
        +agregar_nota(autor, texto, fecha_hora) None
        +descartar(operador, justificacion, fecha_hora) None
        +esta_pendiente() bool
    }

    class Reportante {
        <<entity>>
        +str identificador
        +str nombre
        +agregar_nota(aviso, texto, fecha_hora) None
    }

    class Operador {
        <<entity>>
        +str identificador
        +str nombre
        +descartar(aviso, justificacion, fecha_hora) None
    }

    class Nota {
        <<value object>>
        +str autor
        +str texto
        +datetime fecha_hora
    }

    class EstadoAviso {
        <<abstract>>
        +str nombre
        +agregar_nota(aviso, autor, texto, fecha_hora) None
        +descartar(aviso, operador, justificacion, fecha_hora) None
    }

    class Pendiente {
        <<state>>
        +agregar_nota(aviso, autor, texto, fecha_hora) None
        +descartar(aviso, operador, justificacion, fecha_hora) None
    }

    class Descartado {
        <<state>>
        +str operador
        +str justificacion
        +datetime fecha_hora
        +agregar_nota(aviso, autor, texto, fecha_hora) None
        +descartar(aviso, operador, justificacion, fecha_hora) None
    }

    class Aceptado {
        <<state>>
        +agregar_nota(aviso, autor, texto, fecha_hora) None
        +descartar(aviso, operador, justificacion, fecha_hora) None
    }

    class TipoSituacion {
        <<enumeration>>
        INUNDACION
        INCENDIO
        ACCIDENTE_VIAL
    }

    class Gravedad {
        <<enumeration>>
        BAJA
        MEDIA
        ALTA
    }

    Aviso "1" *-- "0..*" Nota : notas
    Aviso "1" --> "1" EstadoAviso : estado
    Aviso "*" --> "1" Reportante : reportante
    Aviso --> "1" TipoSituacion
    Aviso --> "1" Gravedad : estimada

    EstadoAviso <|-- Pendiente
    EstadoAviso <|-- Descartado
    EstadoAviso <|-- Aceptado

    Operador ..> Aviso : descartar delega en aviso.descartar
```

## 2. Diagrama de estados del aviso

```mermaid
stateDiagram-v2
    [*] --> PENDIENTE : registrar

    PENDIENTE --> PENDIENTE : Reportante.agregar_nota - Aviso.agregar_nota
    PENDIENTE --> DESCARTADO : Operador.descartar - Aviso.descartar
    PENDIENTE --> ACEPTADO : aceptar (fuera de alcance del Avance)

    DESCARTADO --> [*]
    ACEPTADO --> [*]
```

## 3. Tarjetas CRC

### Aviso
| | |
|---|---|
| **Sabe** | Identificador, ubicación, tipo de situación, gravedad estimada, descripción, reportante, fecha de registro, estado actual y notas (en orden de llegada). |
| **Hace** | Se registra en estado pendiente (`registrar`). Se reconstruye en cualquier estado (`reconstituir`). Agrega notas y se descarta delegando la decisión en su estado (`agregar_nota`, `descartar`). Informa si está pendiente (`esta_pendiente`). Valida sus datos al construirse. |
| **Colabora con** | `EstadoAviso` (`Pendiente`, `Descartado`, `Aceptado`), `Nota`, `Reportante`, `Operador`, `TipoSituacion`, `Gravedad`. |

### Reportante
| | |
|---|---|
| **Sabe** | Su identificador y su nombre. |
| **Hace** | Agrega una nota a un aviso propio (`agregar_nota`), delegando en `aviso.agregar_nota`. Si el aviso pertenece a otro reportante, rechaza la operación. |
| **Colabora con** | `Aviso`. |

### Operador
| | |
|---|---|
| **Sabe** | Su identificador y su nombre. |
| **Hace** | Descarta un aviso con una justificación (`descartar`), delegando en `aviso.descartar`. |
| **Colabora con** | `Aviso`. |

### Nota (value object)
| | |
|---|---|
| **Sabe** | Autor, texto y fecha y hora. Es inmutable. |
| **Hace** | Valida al crearse que autor, texto y fecha no estén vacíos: una nota inválida no puede existir. |
| **Colabora con** | Es contenida por `Aviso`. |

### EstadoAviso (abstracta)
| | |
|---|---|
| **Sabe** | Su nombre. |
| **Hace** | Define las operaciones que dependen del estado: `agregar_nota` y `descartar`. |
| **Colabora con** | `Aviso`, `Operador`, `Nota`. |

### Pendiente
| | |
|---|---|
| **Sabe** | Que el aviso todavía no fue evaluado. |
| **Hace** | `agregar_nota`: crea la `Nota` y la incorpora al aviso. `descartar`: crea el `Descartado` (que valida la justificación) y recién entonces cambia el estado del aviso, de modo que un rechazo no deja cambios. |
| **Colabora con** | `Aviso`, `Nota`, `Descartado`, `Operador`. |

### Descartado
| | |
|---|---|
| **Sabe** | Operador que descartó, justificación y fecha y hora del descarte. Es inmutable. |
| **Hace** | Exige una justificación no vacía al crearse. Rechaza nuevas notas y un segundo descarte. |
| **Colabora con** | `Aviso`, `Operador`. |

### Aceptado
| | |
|---|---|
| **Sabe** | Que el aviso ya originó una emergencia. |
| **Hace** | Rechaza nuevas notas y nuevos descartes. |
| **Colabora con** | `Aviso`. |

### TipoSituacion (enumeración)
| | |
|---|---|
| **Sabe** | Los valores del catálogo: `INUNDACION`, `INCENDIO`, `ACCIDENTE_VIAL`. |
| **Hace** | Garantiza que no exista un tipo fuera del catálogo. |
| **Colabora con** | `Aviso`. |

### Gravedad (enumeración)
| | |
|---|---|
| **Sabe** | Los valores del catálogo: `BAJA`, `MEDIA`, `ALTA`. |
| **Hace** | Garantiza que no exista una gravedad fuera del catálogo. |
| **Colabora con** | `Aviso`.|
