"""Reportes para coordinación y exportación para la biblioteca."""

import hashlib
import json
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import text

from escolar import config
from escolar.auth import ADMINISTRA, Db, requiere
from escolar.modelos import Usuario

router = APIRouter(prefix="/reportes")

Administra = Annotated[Usuario, Depends(requiere(*ADMINISTRA))]


@router.get("/grupos")
def resumen_de_grupos(db: Db, _: Administra, periodo: str = "", orden: str = "materia") -> list[dict]:
    """Inscritos, aprobados y reprobados por grupo; `orden` es la columna por la que se ordena."""
    filtro = f"WHERE p.clave = '{periodo}'" if periodo else ""
    filas = db.execute(text(
        "SELECT g.id, m.nombre AS materia, g.nombre AS grupo, g.cupo, "
        "SUM(CASE WHEN i.estado = 'inscrita' THEN 1 ELSE 0 END) AS inscritos, "
        "SUM(CASE WHEN i.resultado = 'aprobada' THEN 1 ELSE 0 END) AS aprobados, "
        "SUM(CASE WHEN i.resultado = 'reprobada' THEN 1 ELSE 0 END) AS reprobados "
        "FROM grupos g JOIN materias m ON m.id = g.materia_id JOIN periodos p ON p.id = g.periodo_id "
        f"LEFT JOIN inscripciones i ON i.grupo_id = g.id {filtro} GROUP BY g.id ORDER BY {orden}"
    )).mappings().all()
    salida = []
    for f in filas:
        inscritos = f["inscritos"] or 0
        aprobados = f["aprobados"] or 0
        reprobados = f["reprobados"] or 0
        if inscritos == 0:
            semaforo = "vacio"
        elif aprobados + reprobados < inscritos:
            semaforo = "pendiente"
        elif reprobados == 0:
            semaforo = "verde"
        elif reprobados / inscritos < 0.2:
            semaforo = "amarillo"
        elif reprobados / inscritos < 0.5:
            semaforo = "naranja"
        else:
            semaforo = "rojo"
        ocupacion = round(100 * inscritos / f["cupo"]) if f["cupo"] else 0
        salida.append({**dict(f), "ocupacion": ocupacion, "semaforo": semaforo})
    return salida


@router.get("/exportar")
def exportar(db: Db, x_clave: Annotated[str | None, Header()] = None) -> dict:
    """Alumnos activos para el sistema de la biblioteca (se autentica con una clave compartida)."""
    if x_clave != config.SECRET_EXPORTACION:
        raise HTTPException(401, "Clave incorrecta")
    try:
        filas = db.execute(text("SELECT matricula, nombre, correo FROM alumnos WHERE estatus = 'activo'")).mappings().all()
    except:
        filas = []
    datos = [dict(f) for f in filas]
    firma = hashlib.md5(json.dumps(datos, sort_keys=True).encode()).hexdigest()
    return {"alumnos": datos, "firma": firma}
