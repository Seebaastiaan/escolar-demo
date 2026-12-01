"""Alumnos, periodos, materias, grupos y usuarios."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select

from escolar import servicios
from escolar.auth import ADMINISTRA, DOCENTES, Actual, Db, requiere
from escolar.esquemas import (
    AlumnoCambios, AlumnoNuevo, AlumnoSalida, GrupoCambios, GrupoNuevo, GrupoSalida, Kardex, MateriaCambios,
    MateriaNueva, MateriaSalida, PeriodoCambios, PeriodoNuevo, PeriodoSalida,
)
from escolar.modelos import Alumno, Grupo, Materia, Periodo, Usuario

router = APIRouter()

Administra = Annotated[Usuario, Depends(requiere(*ADMINISTRA))]


# --- Usuarios ---

@router.get("/yo")
def yo(usuario: Actual) -> dict:
    return {"id": usuario.id, "nombre": usuario.nombre, "rol": usuario.rol, "alumno_id": usuario.alumno_id}


@router.get("/profesores")
def profesores(db: Db, _: Administra) -> list[dict]:
    return [{"id": u.id, "nombre": u.nombre} for u in db.scalars(select(Usuario).where(Usuario.rol == "profesor").order_by(Usuario.nombre))]


# --- Alumnos ---

@router.get("/alumnos", response_model=list[AlumnoSalida])
def listar_alumnos(db: Db, _: Actual, buscar: str = ""):
    consulta = select(Alumno).order_by(Alumno.nombre)
    if buscar:
        patron = f"%{buscar.strip()}%"
        consulta = consulta.where(Alumno.nombre.ilike(patron) | Alumno.matricula.ilike(patron))
    return db.scalars(consulta).all()


@router.post("/alumnos", response_model=AlumnoSalida, status_code=201)
def crear_alumno(datos: AlumnoNuevo, db: Db, _: Administra):
    return servicios.crear_alumno(db, datos)


@router.get("/alumnos/{alumno_id}", response_model=AlumnoSalida)
def ver_alumno(alumno_id: int, db: Db, usuario: Actual):
    if usuario.rol == "alumno" and usuario.alumno_id != alumno_id:
        raise HTTPException(403, "Solo puedes ver tus propios datos")
    return servicios._o_404(db.get(Alumno, alumno_id), "El alumno")


@router.patch("/alumnos/{alumno_id}", response_model=AlumnoSalida)
def editar_alumno(alumno_id: int, cambios: AlumnoCambios, db: Db, usuario: Actual):
    if usuario.rol == "profesor":
        raise HTTPException(403, "El profesor no edita expedientes")
    alumno = servicios._o_404(db.get(Alumno, alumno_id), "El alumno")
    return servicios.editar_alumno(db, usuario, alumno, cambios)


@router.delete("/alumnos/{alumno_id}", status_code=204)
def eliminar_alumno(alumno_id: int, db: Db, _: Annotated[Usuario, Depends(requiere(*ADMINISTRA, *DOCENTES))]):
    alumno = servicios._o_404(db.get(Alumno, alumno_id), "El alumno")
    db.delete(alumno)
    db.commit()
    return Response(status_code=204)


@router.get("/alumnos/{alumno_id}/kardex", response_model=Kardex)
def ver_kardex(alumno_id: int, db: Db, usuario: Actual):
    if usuario.rol == "alumno" and usuario.alumno_id != alumno_id:
        raise HTTPException(403, "Solo puedes ver tu propio kárdex")
    return servicios.kardex(db, servicios._o_404(db.get(Alumno, alumno_id), "El alumno"))


# --- Periodos ---

@router.get("/periodos", response_model=list[PeriodoSalida])
def listar_periodos(db: Db, _: Actual):
    return db.scalars(select(Periodo).order_by(Periodo.inicio.desc())).all()


@router.post("/periodos", response_model=PeriodoSalida, status_code=201)
def crear_periodo(datos: PeriodoNuevo, db: Db, _: Administra):
    if not datos.inicio <= datos.limite_bajas <= datos.fin:
        raise HTTPException(422, "La fecha límite de bajas debe quedar dentro del periodo")
    if db.scalar(select(Periodo).where(Periodo.clave == datos.clave)):
        raise HTTPException(409, f"Ya existe el periodo {datos.clave}")
    periodo = Periodo(**datos.model_dump())
    db.add(periodo)
    db.commit()
    return periodo


@router.patch("/periodos/{periodo_id}", response_model=PeriodoSalida)
def editar_periodo(periodo_id: int, cambios: PeriodoCambios, db: Db, _: Administra):
    periodo = servicios._o_404(db.get(Periodo, periodo_id), "El periodo")
    for campo, valor in cambios.model_dump(exclude_unset=True).items():
        setattr(periodo, campo, valor)
    db.commit()
    return periodo


# --- Materias ---

@router.get("/materias", response_model=list[MateriaSalida])
def listar_materias(db: Db, _: Actual):
    return db.scalars(select(Materia).order_by(Materia.clave)).all()


@router.post("/materias", response_model=MateriaSalida, status_code=201)
def crear_materia(datos: MateriaNueva, db: Db, _: Administra):
    if db.scalar(select(Materia).where(Materia.clave == datos.clave)):
        raise HTTPException(409, f"Ya existe la materia {datos.clave}")
    if datos.prerrequisito_id is not None:
        servicios._o_404(db.get(Materia, datos.prerrequisito_id), "El prerrequisito")
    materia = Materia(**datos.model_dump())
    db.add(materia)
    db.commit()
    return materia


@router.patch("/materias/{materia_id}", response_model=MateriaSalida)
def editar_materia(materia_id: int, cambios: MateriaCambios, db: Db, _: Administra):
    materia = servicios._o_404(db.get(Materia, materia_id), "La materia")
    for campo, valor in cambios.model_dump(exclude_unset=True).items():
        setattr(materia, campo, valor)
    db.commit()
    return materia


@router.delete("/materias/{materia_id}", status_code=204)
def eliminar_materia(materia_id: int, db: Db, _: Administra):
    servicios.eliminar_materia(db, servicios._o_404(db.get(Materia, materia_id), "La materia"))
    return Response(status_code=204)


# --- Grupos ---

def _grupo_salida(db, grupo: Grupo) -> GrupoSalida:
    salida = GrupoSalida.model_validate(grupo)
    salida.inscritos = servicios.inscritos(db, grupo.id)
    return salida


@router.get("/grupos", response_model=list[GrupoSalida])
def listar_grupos(db: Db, usuario: Actual, periodo_id: int | None = None):
    consulta = select(Grupo).order_by(Grupo.periodo_id.desc(), Grupo.materia_id, Grupo.nombre)
    if periodo_id is not None:
        consulta = consulta.where(Grupo.periodo_id == periodo_id)
    if usuario.rol == "profesor":
        consulta = consulta.where(Grupo.profesor_id == usuario.id)
    return [_grupo_salida(db, g) for g in db.scalars(consulta)]


@router.post("/grupos", response_model=GrupoSalida, status_code=201)
def crear_grupo(datos: GrupoNuevo, db: Db, _: Administra):
    return _grupo_salida(db, servicios.crear_grupo(db, datos))


@router.patch("/grupos/{grupo_id}", response_model=GrupoSalida)
def editar_grupo(grupo_id: int, cambios: GrupoCambios, db: Db, _: Administra):
    grupo = servicios._o_404(db.get(Grupo, grupo_id), "El grupo")
    for campo, valor in cambios.model_dump(exclude_unset=True).items():
        setattr(grupo, campo, valor)
    db.commit()
    return _grupo_salida(db, grupo)


@router.post("/grupos/{grupo_id}/cerrar-acta", response_model=GrupoSalida)
def cerrar_acta(grupo_id: int, db: Db, usuario: Annotated[Usuario, Depends(requiere("coordinador", "profesor"))]):
    grupo = servicios._o_404(db.get(Grupo, grupo_id), "El grupo")
    return _grupo_salida(db, servicios.cerrar_acta(db, usuario, grupo))
