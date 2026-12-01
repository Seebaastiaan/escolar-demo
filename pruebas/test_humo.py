"""Pruebas rápidas de que la API arranca y atiende lo básico."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from escolar.db import Base, get_db
from escolar.main import app
from escolar.modelos import Usuario


@pytest.fixture
def cliente():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    fabrica = sessionmaker(bind=engine, expire_on_commit=False)
    with fabrica() as db:
        db.add(Usuario(nombre="Coordinación", rol="coordinador", token="t-coord"))
        db.commit()

    def db():
        with fabrica() as session:
            yield session

    app.dependency_overrides[get_db] = db
    yield TestClient(app, headers={"Authorization": "Bearer t-coord"})
    app.dependency_overrides.clear()


def test_salud(cliente):
    assert cliente.get("/salud").json() == {"ok": True}


def test_sin_token_no_entra(cliente):
    assert cliente.get("/alumnos", headers={"Authorization": ""}).status_code == 401


def test_alta_y_lista_de_alumnos(cliente):
    r = cliente.post("/alumnos", json={"matricula": "A0001", "nombre": "Ana", "correo": "ana@horizonte.example"})
    assert r.status_code == 201
    assert [a["matricula"] for a in cliente.get("/alumnos").json()] == ["A0001"]


def test_yo(cliente):
    assert cliente.get("/yo").json()["rol"] == "coordinador"
