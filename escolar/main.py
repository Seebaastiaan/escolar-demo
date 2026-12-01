"""
API del control escolar.

    uvicorn escolar.main:app --reload

Al arrancar crea las tablas y, si no hay usuarios, un administrador; su token se imprime en la terminal.
La interfaz web está en /ui. Con ESCOLAR_DEMO=1 la pantalla de entrada deja elegir un usuario sin copiar tokens.
"""

import os
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from escolar.db import Base, SessionLocal, engine
from escolar.modelos import Usuario
from escolar.rutas_catalogo import router as catalogo
from escolar.rutas_escolar import router as escolar
from escolar.rutas_reportes import router as reportes


def preparar_base() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(Usuario.id)) is not None:
            return
        admin = Usuario(nombre="Administración", rol="admin", token=secrets.token_urlsafe(24))
        db.add(admin)
        db.commit()
        print(f"  admin  Authorization: Bearer {admin.token}")


@asynccontextmanager
async def ciclo(_: FastAPI) -> AsyncIterator[None]:
    preparar_base()
    yield


app = FastAPI(title="Control escolar · Instituto Horizonte", version="1.0", lifespan=ciclo)
app.include_router(catalogo)
app.include_router(escolar)
app.include_router(reportes)

WEB = Path(__file__).parent / "web"
app.mount("/ui", StaticFiles(directory=WEB, html=True), name="ui")


@app.get("/", include_in_schema=False)
def inicio() -> RedirectResponse:
    return RedirectResponse("/ui/")


@app.get("/salud")
def salud() -> dict:
    return {"ok": True}


@app.get("/demo/usuarios", include_in_schema=False)
def usuarios_demo() -> list[dict]:
    """Solo para demostraciones (ESCOLAR_DEMO=1): los usuarios con su token, para entrar a la interfaz sin copiarlos."""
    if os.getenv("ESCOLAR_DEMO") != "1":
        return []
    with SessionLocal() as db:
        return [{"nombre": u.nombre, "rol": u.rol, "token": u.token} for u in db.scalars(select(Usuario).order_by(Usuario.id))]
