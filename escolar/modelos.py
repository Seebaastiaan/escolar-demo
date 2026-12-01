"""Tablas del control escolar."""

from datetime import date
from decimal import Decimal

from sqlalchemy import Boolean, Date, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from escolar.db import Base


class Numero(TypeDecorator):
    """Decimal guardado como texto: SQLite no tiene un tipo decimal exacto."""

    impl = String(20)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else str(Decimal(value))

    def process_result_value(self, value, dialect):
        return None if value is None else Decimal(value)


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(80))
    # admin | coordinador | profesor | alumno
    rol: Mapped[str] = mapped_column(String(20))
    token: Mapped[str] = mapped_column(String(80), unique=True)
    # Solo para el rol alumno: su expediente
    alumno_id: Mapped[int | None] = mapped_column(ForeignKey("alumnos.id"), default=None)


class Alumno(Base):
    __tablename__ = "alumnos"

    id: Mapped[int] = mapped_column(primary_key=True)
    matricula: Mapped[str] = mapped_column(String(20), unique=True)
    nombre: Mapped[str] = mapped_column(String(120))
    correo: Mapped[str] = mapped_column(String(120), unique=True)
    telefono: Mapped[str | None] = mapped_column(String(20), default=None)
    # activo | baja
    estatus: Mapped[str] = mapped_column(String(10), default="activo")

    inscripciones: Mapped[list["Inscripcion"]] = relationship(back_populates="alumno", cascade="all, delete-orphan")


class Periodo(Base):
    __tablename__ = "periodos"

    id: Mapped[int] = mapped_column(primary_key=True)
    clave: Mapped[str] = mapped_column(String(10), unique=True)
    inicio: Mapped[date] = mapped_column(Date)
    fin: Mapped[date] = mapped_column(Date)
    limite_bajas: Mapped[date] = mapped_column(Date)
    abierto: Mapped[bool] = mapped_column(Boolean, default=True)


class Materia(Base):
    __tablename__ = "materias"

    id: Mapped[int] = mapped_column(primary_key=True)
    clave: Mapped[str] = mapped_column(String(12), unique=True)
    nombre: Mapped[str] = mapped_column(String(120))
    creditos: Mapped[int] = mapped_column(Integer)
    prerrequisito_id: Mapped[int | None] = mapped_column(ForeignKey("materias.id"), default=None)

    prerrequisito: Mapped["Materia | None"] = relationship(remote_side=[id])
    grupos: Mapped[list["Grupo"]] = relationship(back_populates="materia")


class Grupo(Base):
    __tablename__ = "grupos"

    id: Mapped[int] = mapped_column(primary_key=True)
    materia_id: Mapped[int] = mapped_column(ForeignKey("materias.id"))
    periodo_id: Mapped[int] = mapped_column(ForeignKey("periodos.id"))
    profesor_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    nombre: Mapped[str] = mapped_column(String(10))
    horario: Mapped[str] = mapped_column(String(60), default="")
    cupo: Mapped[int] = mapped_column(Integer)
    acta_cerrada: Mapped[bool] = mapped_column(Boolean, default=False)

    materia: Mapped[Materia] = relationship(back_populates="grupos")
    periodo: Mapped[Periodo] = relationship()
    profesor: Mapped[Usuario] = relationship()
    inscripciones: Mapped[list["Inscripcion"]] = relationship(back_populates="grupo")


class Inscripcion(Base):
    __tablename__ = "inscripciones"

    id: Mapped[int] = mapped_column(primary_key=True)
    alumno_id: Mapped[int] = mapped_column(ForeignKey("alumnos.id"))
    grupo_id: Mapped[int] = mapped_column(ForeignKey("grupos.id"))
    # inscrita | baja
    estado: Mapped[str] = mapped_column(String(10), default="inscrita")
    calificacion: Mapped[Decimal | None] = mapped_column(Numero, default=None)
    # aprobada | reprobada | None (sin calificar)
    resultado: Mapped[str | None] = mapped_column(String(10), default=None)

    alumno: Mapped[Alumno] = relationship(back_populates="inscripciones")
    grupo: Mapped[Grupo] = relationship(back_populates="inscripciones")
