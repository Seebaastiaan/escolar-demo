"""Cuerpos de entrada y salida de la API."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class Salida(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Alumnos ---

class AlumnoNuevo(BaseModel):
    matricula: str = Field(min_length=3, max_length=20)
    nombre: str = Field(min_length=2, max_length=120)
    correo: str = Field(max_length=120)
    telefono: str | None = None


class AlumnoCambios(BaseModel):
    matricula: str | None = None
    nombre: str | None = None
    correo: str | None = None
    telefono: str | None = None
    estatus: str | None = None


class AlumnoSalida(Salida):
    id: int
    matricula: str
    nombre: str
    correo: str
    telefono: str | None
    estatus: str


# --- Periodos ---

class PeriodoNuevo(BaseModel):
    clave: str
    inicio: date
    fin: date
    limite_bajas: date


class PeriodoCambios(BaseModel):
    abierto: bool | None = None
    limite_bajas: date | None = None


class PeriodoSalida(Salida):
    id: int
    clave: str
    inicio: date
    fin: date
    limite_bajas: date
    abierto: bool


# --- Materias ---

class MateriaNueva(BaseModel):
    clave: str
    nombre: str
    creditos: int = Field(gt=0, le=15)
    prerrequisito_id: int | None = None


class MateriaCambios(BaseModel):
    nombre: str | None = None
    creditos: int | None = Field(default=None, gt=0, le=15)
    prerrequisito_id: int | None = None


class MateriaSalida(Salida):
    id: int
    clave: str
    nombre: str
    creditos: int
    prerrequisito_id: int | None


# --- Grupos ---

class GrupoNuevo(BaseModel):
    materia_id: int
    periodo_id: int
    profesor_id: int
    nombre: str
    horario: str = ""
    cupo: int = Field(gt=0, le=60)


class GrupoCambios(BaseModel):
    profesor_id: int | None = None
    horario: str | None = None
    cupo: int | None = Field(default=None, gt=0, le=60)


class GrupoSalida(Salida):
    id: int
    materia_id: int
    periodo_id: int
    profesor_id: int
    nombre: str
    horario: str
    cupo: int
    acta_cerrada: bool
    inscritos: int = 0


# --- Inscripciones y calificaciones ---

class InscripcionNueva(BaseModel):
    alumno_id: int
    grupo_id: int


class CambioDeGrupo(BaseModel):
    grupo_id: int


class InscripcionSalida(Salida):
    id: int
    alumno_id: int
    grupo_id: int
    estado: str
    calificacion: Decimal | None
    resultado: str | None


class Captura(BaseModel):
    inscripcion_id: int
    calificacion: Decimal


class Recaptura(BaseModel):
    calificacion: Decimal


class LineaKardex(BaseModel):
    materia: str
    clave: str
    creditos: int
    periodo: str
    estado: str
    calificacion: Decimal | None
    resultado: str | None


class Kardex(BaseModel):
    alumno: AlumnoSalida
    materias: list[LineaKardex]
    creditos_aprobados: int
    promedio: Decimal | None
