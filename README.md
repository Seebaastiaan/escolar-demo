# Control escolar · Instituto Horizonte

Sistema de control escolar en FastAPI + SQLAlchemy + SQLite, con interfaz web: expedientes de alumnos, plan de estudios
con seriación, periodos, grupos con cupo, inscripciones y bajas, captura de calificaciones, cierre de actas y kárdex con
promedio. Cuatro roles: administración, coordinación, profesor y alumno.

## Contenido

| Ruta | Qué es |
|---|---|
| `escolar/` | La API (`app` en `main.py`). La fecha de hoy sale de `reloj.hoy()` |
| `escolar/web/` | La interfaz web (HTML, CSS y JavaScript sin compilar), en `/ui`: tablero, alumnos, grupos, captura de calificaciones, materias, periodos, mi carga y kárdex. Tiene modo oscuro y funciona en el celular |
| `escolar/datos_demo.py` | Datos de ejemplo: 2 periodos, 7 materias con seriación, 2 profesores, 8 alumnos y calificaciones del periodo anterior |
| `pruebas/` | Pruebas rápidas de la API |
| `docs/Requerimientos.docx` | Documento de requerimientos del sistema |

## Correrlo

```bash
pip install -r requirements.txt
uvicorn escolar.main:app --reload       # crea la base y un usuario admin; su token sale en la terminal
```

### Con interfaz y datos de ejemplo

```bash
python -m escolar.datos_demo            # borra la base y carga los datos de ejemplo
ESCOLAR_DEMO=1 uvicorn escolar.main:app --reload
# abre http://localhost:8000 y elige con quién entrar (administración, coordinación, 2 profesores o una alumna)
```

En Windows (PowerShell): `$env:ESCOLAR_DEMO="1"; uvicorn escolar.main:app --reload`.

### Pruebas

```bash
pip install pytest
python -m pytest pruebas
```

## API

| Recurso | Rutas |
|---|---|
| Sesión | `GET /yo` (token Bearer) |
| Alumnos | `GET/POST /alumnos`, `GET/PATCH/DELETE /alumnos/{id}`, `GET /alumnos/{id}/kardex` |
| Catálogo | `GET/POST /periodos`, `PATCH /periodos/{id}`, `GET/POST /materias`, `PATCH/DELETE /materias/{id}` |
| Grupos | `GET/POST /grupos`, `PATCH /grupos/{id}`, `POST /grupos/{id}/cerrar-acta` |
| Inscripciones | `GET/POST /inscripciones`, `PATCH /inscripciones/{id}` (cambio de grupo), `POST /inscripciones/{id}/baja` |
| Calificaciones | `POST /calificaciones`, `PATCH /calificaciones/{inscripcion_id}` |
| Reportes | `GET /reportes/grupos`, `GET /reportes/exportar` |

La documentación interactiva está en `/docs`.
