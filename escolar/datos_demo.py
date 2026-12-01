"""
Datos de ejemplo: dos periodos, materias con seriación, profesores, alumnos, grupos e inscripciones con calificaciones.

    python -m escolar.datos_demo

Borra la base y la vuelve a crear. Los tokens son fijos (demo-admin, demo-coordinador, demo-profesor-1…) para
entrar a la interfaz con ESCOLAR_DEMO=1.
"""

from datetime import date, timedelta
from decimal import Decimal

from escolar.db import Base, SessionLocal, engine
from escolar.modelos import Alumno, Grupo, Inscripcion, Materia, Periodo, Usuario

ALUMNOS = [
    ("A2026001", "Ana Sofía Treviño", "5512345678"),
    ("A2026002", "Luis Ángel Cárdenas", None),
    ("A2026003", "María Fernanda Ruiz", "5587654321"),
    ("A2026004", "Diego Armando Pérez", None),
    ("A2026005", "Valeria Ochoa", "5511122233"),
    ("A2026006", "Jorge Iván Salinas", None),
    ("A2026007", "Camila Montes", None),
    ("A2026008", "Emilio Castañeda", "5544455566"),
]

MATERIAS = [
    # clave, nombre, créditos, prerrequisito
    ("MAT101", "Cálculo diferencial", 8, None),
    ("MAT102", "Cálculo integral", 8, "MAT101"),
    ("PRG101", "Programación estructurada", 9, None),
    ("PRG201", "Estructuras de datos", 9, "PRG101"),
    ("BDD201", "Bases de datos", 8, "PRG101"),
    ("ING101", "Inglés técnico", 4, None),
    ("ETI101", "Ética profesional", 4, None),
]


def cargar() -> None:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    hoy = date.today()
    with SessionLocal() as db:
        anterior = Periodo(clave="2026-1", inicio=hoy - timedelta(days=200), fin=hoy - timedelta(days=90),
                           limite_bajas=hoy - timedelta(days=150), abierto=False)
        actual = Periodo(clave="2026-2", inicio=hoy - timedelta(days=30), fin=hoy + timedelta(days=80),
                         limite_bajas=hoy + timedelta(days=10))
        db.add_all([anterior, actual])

        usuarios = [
            Usuario(nombre="Administración", rol="admin", token="demo-admin"),
            Usuario(nombre="Coord. Patricia Leal", rol="coordinador", token="demo-coordinador"),
            Usuario(nombre="Prof. Ramón Esquivel", rol="profesor", token="demo-profesor-1"),
            Usuario(nombre="Profa. Lucía Bernal", rol="profesor", token="demo-profesor-2"),
        ]
        db.add_all(usuarios)
        prof1, prof2 = usuarios[2], usuarios[3]

        alumnos = [Alumno(matricula=m, nombre=n, correo=f"{m.lower()}@horizonte.example", telefono=t) for m, n, t in ALUMNOS]
        db.add_all(alumnos)
        db.flush()
        db.add(Usuario(nombre=alumnos[0].nombre, rol="alumno", token="demo-alumno", alumno_id=alumnos[0].id))

        materias: dict[str, Materia] = {}
        for clave, nombre, creditos, previa in MATERIAS:
            materias[clave] = Materia(clave=clave, nombre=nombre, creditos=creditos,
                                      prerrequisito=materias.get(previa) if previa else None)
            db.add(materias[clave])
        db.flush()

        def grupo(periodo, clave, nombre, profesor, cupo, horario):
            g = Grupo(materia=materias[clave], periodo=periodo, profesor=profesor, nombre=nombre, cupo=cupo, horario=horario)
            db.add(g)
            return g

        g_calc = grupo(anterior, "MAT101", "A", prof1, 30, "L-M-V 7:00–8:30")
        g_prog = grupo(anterior, "PRG101", "A", prof2, 25, "M-J 9:00–11:00")
        g_ing = grupo(anterior, "ING101", "A", prof2, 20, "S 9:00–12:00")
        for g in (g_calc, g_prog, g_ing):
            g.acta_cerrada = True
        g_mat2 = grupo(actual, "MAT102", "A", prof1, 30, "L-M-V 7:00–8:30")
        g_ed_a = grupo(actual, "PRG201", "A", prof2, 4, "M-J 9:00–11:00")
        grupo(actual, "PRG201", "B", prof2, 25, "M-J 16:00–18:00")
        g_bd = grupo(actual, "BDD201", "A", prof1, 25, "L-M 11:00–13:00")
        g_eti = grupo(actual, "ETI101", "A", prof2, 40, "V 12:00–14:00")
        db.flush()

        notas = {g_calc: ["9.5", "6.0", "8.0", "5.0", "7.5", "10", "8.5", "4.0"],
                 g_prog: ["8.0", "7.0", "9.0", "6.5", "5.5", "9.5", "7.0", "8.0"],
                 g_ing: ["10", "9.0", "8.5", "7.0", "9.0", "8.0", "6.0", "9.5"]}
        for g, calificaciones in notas.items():
            for alumno, nota in zip(alumnos, calificaciones, strict=True):
                valor = Decimal(nota)
                db.add(Inscripcion(alumno=alumno, grupo=g, calificacion=valor,
                                   resultado="aprobada" if valor >= 6 else "reprobada"))

        # Periodo actual: inscripciones en curso (Estructuras de datos A queda lleno)
        en_curso = {g_mat2: [1, 2, 4, 5, 6], g_ed_a: [2, 3, 5, 7], g_bd: [1, 2, 5], g_eti: [3, 4, 6, 7]}
        for g, indices in en_curso.items():
            for n in indices:
                db.add(Inscripcion(alumno=alumnos[n], grupo=g))
        db.commit()
    print("Datos de ejemplo cargados. Tokens: demo-admin, demo-coordinador, demo-profesor-1, demo-profesor-2, demo-alumno")


if __name__ == "__main__":
    cargar()
