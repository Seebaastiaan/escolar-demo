"""Inscripciones, bajas y calificaciones."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from escolar import servicios
from escolar.auth import Actual, Db, requiere
from escolar.esquemas import CambioDeGrupo, Captura, InscripcionNueva, InscripcionSalida, Recaptura
from escolar.modelos import Inscripcion, Usuario

router = APIRouter()

Profesor = Annotated[Usuario, Depends(requiere("profesor"))]


def _inscripcion(db, inscripcion_id: int) -> Inscripcion:
    return servicios._o_404(db.get(Inscripcion, inscripcion_id), "La inscripción")


@router.get("/inscripciones", response_model=list[InscripcionSalida])
def listar(db: Db, usuario: Actual, grupo_id: int | None = None, alumno_id: int | None = None):
    consulta = select(Inscripcion).order_by(Inscripcion.id)
    if usuario.rol == "alumno":
        alumno_id = usuario.alumno_id
    if grupo_id is not None:
        consulta = consulta.where(Inscripcion.grupo_id == grupo_id)
    if alumno_id is not None:
        consulta = consulta.where(Inscripcion.alumno_id == alumno_id)
    return db.scalars(consulta).all()


@router.post("/inscripciones", response_model=InscripcionSalida, status_code=201)
def inscribir(datos: InscripcionNueva, db: Db, usuario: Annotated[Usuario, Depends(requiere("admin", "coordinador", "alumno"))]):
    return servicios.inscribir(db, usuario, datos)


@router.patch("/inscripciones/{inscripcion_id}", response_model=InscripcionSalida)
def cambiar_grupo(inscripcion_id: int, datos: CambioDeGrupo, db: Db, _: Annotated[Usuario, Depends(requiere("admin", "coordinador"))]):
    return servicios.cambiar_grupo(db, _inscripcion(db, inscripcion_id), datos.grupo_id)


@router.post("/inscripciones/{inscripcion_id}/baja", response_model=InscripcionSalida)
def dar_de_baja(inscripcion_id: int, db: Db, usuario: Annotated[Usuario, Depends(requiere("admin", "coordinador", "alumno"))]):
    inscripcion = _inscripcion(db, inscripcion_id)
    if usuario.rol == "alumno" and usuario.alumno_id != inscripcion.alumno_id:
        raise HTTPException(403, "Solo puedes dar de baja tus materias")
    return servicios.dar_de_baja(db, inscripcion)


@router.post("/calificaciones", response_model=InscripcionSalida, status_code=201)
def capturar(datos: Captura, db: Db, usuario: Profesor):
    return servicios.capturar(db, usuario, _inscripcion(db, datos.inscripcion_id), datos.calificacion)


@router.patch("/calificaciones/{inscripcion_id}", response_model=InscripcionSalida)
def recapturar(inscripcion_id: int, datos: Recaptura, db: Db, usuario: Profesor):
    return servicios.recapturar(db, usuario, _inscripcion(db, inscripcion_id), datos.calificacion)
