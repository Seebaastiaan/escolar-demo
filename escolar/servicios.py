"""Reglas del control escolar: altas, inscripciones, bajas, calificaciones y kárdex."""

from decimal import ROUND_DOWN, Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from escolar import config, reloj
from escolar.esquemas import AlumnoCambios, AlumnoNuevo, AlumnoSalida, GrupoNuevo, InscripcionNueva, Kardex, LineaKardex
from escolar.modelos import Alumno, Grupo, Inscripcion, Materia, Periodo, Usuario

UN_DECIMAL = Decimal("0.1")
DOS_DECIMALES = Decimal("0.01")


def _o_404(objeto, que: str):
    if objeto is None:
        raise HTTPException(404, f"{que} no existe")
    return objeto


# --- Alumnos ---

def _normalizar_correo(correo: str) -> str:
    correo = correo.strip().lower()
    if not correo.endswith("@" + config.DOMINIO_CORREO) or correo.count("@") != 1:
        raise HTTPException(422, f"El correo debe ser institucional (@{config.DOMINIO_CORREO})")
    return correo


def _revisar_unicos(db: Session, matricula: str | None, correo: str | None, excepto: int | None = None) -> None:
    if matricula is not None:
        otro = db.scalar(select(Alumno).where(Alumno.matricula == matricula.strip()))
        if otro is not None and otro.id != excepto:
            raise HTTPException(409, f"Ya existe un alumno con la matrícula {matricula}")
    if correo is not None:
        otro = db.scalar(select(Alumno).where(Alumno.correo == correo))
        if otro is not None and otro.id != excepto:
            raise HTTPException(409, f"Ya existe un alumno con el correo {correo}")


def crear_alumno(db: Session, datos: AlumnoNuevo) -> Alumno:
    correo = _normalizar_correo(datos.correo)
    _revisar_unicos(db, datos.matricula, correo)
    alumno = Alumno(matricula=datos.matricula.strip(), nombre=datos.nombre.strip(), correo=correo, telefono=datos.telefono)
    db.add(alumno)
    db.commit()
    return alumno


def editar_alumno(db: Session, usuario: Usuario, alumno: Alumno, cambios: AlumnoCambios) -> Alumno:
    if usuario.rol == "alumno" and usuario.alumno_id != alumno.id:
        raise HTTPException(403, "Solo puedes editar tus propios datos")
    valores = cambios.model_dump(exclude_unset=True)
    if "correo" in valores and valores["correo"] is not None:
        valores["correo"] = _normalizar_correo(valores["correo"])
    if "estatus" in valores and valores["estatus"] not in ("activo", "baja"):
        raise HTTPException(422, "El estatus es activo o baja")
    _revisar_unicos(db, valores.get("matricula"), valores.get("correo"), excepto=alumno.id)
    for campo, valor in valores.items():
        if valor is not None:
            setattr(alumno, campo, valor)
    db.commit()
    return alumno


# --- Catálogo ---

def crear_grupo(db: Session, datos: GrupoNuevo) -> Grupo:
    _o_404(db.get(Materia, datos.materia_id), "La materia")
    periodo = _o_404(db.get(Periodo, datos.periodo_id), "El periodo")
    profesor = _o_404(db.get(Usuario, datos.profesor_id), "El profesor")
    if profesor.rol != "profesor":
        raise HTTPException(422, "El grupo se asigna a un usuario con rol profesor")
    if not periodo.abierto:
        raise HTTPException(409, f"El periodo {periodo.clave} está cerrado: no se abren grupos")
    grupo = Grupo(**datos.model_dump())
    db.add(grupo)
    db.commit()
    return grupo


def eliminar_materia(db: Session, materia: Materia) -> None:
    if db.scalar(select(func.count(Grupo.id)).where(Grupo.materia_id == materia.id)):
        raise HTTPException(409, "La materia tiene grupos: no se puede eliminar")
    db.delete(materia)
    db.commit()


def inscritos(db: Session, grupo_id: int) -> int:
    return db.scalar(
        select(func.count(Inscripcion.id)).where(Inscripcion.grupo_id == grupo_id, Inscripcion.estado == "inscrita")
    ) or 0


# --- Inscripciones ---

def inscribir(db: Session, usuario: Usuario, datos: InscripcionNueva) -> Inscripcion:
    alumno = _o_404(db.get(Alumno, datos.alumno_id), "El alumno")
    grupo = _o_404(db.get(Grupo, datos.grupo_id), "El grupo")
    if usuario.rol == "alumno" and usuario.alumno_id != alumno.id:
        raise HTTPException(403, "Solo puedes inscribirte a ti mismo")
    if alumno.estatus != "activo":
        raise HTTPException(409, "El alumno está dado de baja: no se puede inscribir")
    if not grupo.periodo.abierto:
        raise HTTPException(409, f"El periodo {grupo.periodo.clave} está cerrado")

    repetida = db.scalar(
        select(Inscripcion.id).join(Grupo)
        .where(Inscripcion.alumno_id == alumno.id, Inscripcion.estado == "inscrita")
        .where(Grupo.materia_id == grupo.materia_id, Grupo.periodo_id == grupo.periodo_id)
    )
    if repetida is not None:
        raise HTTPException(409, f"El alumno ya está inscrito en {grupo.materia.nombre} este periodo")
    carga = db.scalar(
        select(func.coalesce(func.sum(Materia.creditos), 0)).select_from(Inscripcion).join(Grupo).join(Materia)
        .where(Inscripcion.alumno_id == alumno.id, Inscripcion.estado == "inscrita", Grupo.periodo_id == grupo.periodo_id)
    )
    if inscritos(db, grupo.id) >= grupo.cupo:
        raise HTTPException(409, f"El grupo {grupo.nombre} ya está lleno ({grupo.cupo} lugares)")

    inscripcion = Inscripcion(alumno_id=alumno.id, grupo_id=grupo.id)
    db.add(inscripcion)
    db.commit()
    return inscripcion


def cambiar_grupo(db: Session, inscripcion: Inscripcion, grupo_id: int) -> Inscripcion:
    nuevo = _o_404(db.get(Grupo, grupo_id), "El grupo")
    actual = inscripcion.grupo
    if inscripcion.estado != "inscrita":
        raise HTTPException(409, "La inscripción está dada de baja")
    if nuevo.materia_id != actual.materia_id or nuevo.periodo_id != actual.periodo_id:
        raise HTTPException(422, "Solo se cambia a otro grupo de la misma materia y periodo")
    if inscripcion.calificacion is not None:
        raise HTTPException(409, "La inscripción ya tiene calificación")
    inscripcion.grupo_id = nuevo.id
    db.commit()
    return inscripcion


def dar_de_baja(db: Session, inscripcion: Inscripcion) -> Inscripcion:
    periodo = inscripcion.grupo.periodo
    if inscripcion.estado == "baja":
        raise HTTPException(409, "La materia ya estaba dada de baja")
    if inscripcion.calificacion is not None:
        raise HTTPException(409, "La materia ya tiene calificación")
    if reloj.hoy() >= periodo.limite_bajas:
        raise HTTPException(409, f"La fecha límite para bajas era el {periodo.limite_bajas:%d/%m/%Y}")
    inscripcion.estado = "baja"
    db.commit()
    return inscripcion


# --- Calificaciones ---

def _validar_calificacion(valor: Decimal) -> Decimal:
    if valor < 0 or valor > 10:
        raise HTTPException(422, "La calificación va de 0 a 10")
    if valor != valor.quantize(UN_DECIMAL):
        raise HTTPException(422, "La calificación lleva a lo más un decimal")
    return valor.quantize(UN_DECIMAL)


def _resultado(valor: Decimal) -> str:
    return "aprobada" if valor >= config.CALIFICACION_MINIMA_APROBATORIA else "reprobada"


def capturar(db: Session, usuario: Usuario, inscripcion: Inscripcion, valor: Decimal) -> Inscripcion:
    valor = _validar_calificacion(valor)
    if inscripcion.estado != "inscrita":
        raise HTTPException(409, "La materia está dada de baja")
    if inscripcion.grupo.acta_cerrada:
        raise HTTPException(409, "El acta del grupo ya está cerrada")
    if inscripcion.calificacion is not None:
        raise HTTPException(409, "Ya tiene calificación: usa la recaptura")
    inscripcion.calificacion = valor
    inscripcion.resultado = _resultado(valor)
    db.commit()
    return inscripcion


def recapturar(db: Session, usuario: Usuario, inscripcion: Inscripcion, valor: Decimal) -> Inscripcion:
    valor = _validar_calificacion(valor)
    if inscripcion.calificacion is None:
        raise HTTPException(409, "Todavía no tiene calificación: captúrala primero")
    inscripcion.calificacion = valor
    inscripcion.resultado = _resultado(valor)
    db.commit()
    return inscripcion


def cerrar_acta(db: Session, usuario: Usuario, grupo: Grupo) -> Grupo:
    if usuario.rol == "profesor" and grupo.profesor_id != usuario.id:
        raise HTTPException(403, "Solo el profesor del grupo cierra su acta")
    grupo.acta_cerrada = True
    db.commit()
    return grupo


# --- Kárdex ---

def promedio(inscripciones: list[Inscripcion]) -> Decimal | None:
    """Promedio general ponderado por créditos de las materias calificadas (aprobadas y reprobadas)."""
    puntos = Decimal(0)
    creditos = 0
    for i in inscripciones:
        if i.estado != "inscrita" or i.calificacion is None:
            continue
        puntos += i.calificacion * i.grupo.materia.creditos
        creditos += i.grupo.materia.creditos
    if not creditos:
        return None
    return (puntos / creditos).quantize(DOS_DECIMALES, rounding=ROUND_DOWN)


def kardex(db: Session, alumno: Alumno) -> Kardex:
    lineas = []
    aprobados = 0
    for i in sorted(alumno.inscripciones, key=lambda x: (x.grupo.periodo.inicio, x.grupo.materia.clave)):
        materia = i.grupo.materia
        if i.resultado == "aprobada":
            aprobados += materia.creditos
        lineas.append(LineaKardex(
            materia=materia.nombre, clave=materia.clave, creditos=materia.creditos, periodo=i.grupo.periodo.clave,
            estado=i.estado, calificacion=i.calificacion, resultado=i.resultado,
        ))
    return Kardex(alumno=AlumnoSalida.model_validate(alumno), materias=lineas, creditos_aprobados=aprobados,
                  promedio=promedio(alumno.inscripciones))
