from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient

from app.dominio.modelos import resumir_modelos
from app.dominio.nodos import Candidato, EstadoNodo, Nodo
from app.main import app


def _candidato(
    modelo: str, posicion: int, nodo_id: str, estado: EstadoNodo = EstadoNodo.CONECTADO
) -> Candidato:
    nodo = Nodo(
        nodo_id=nodo_id,
        ram_donada_mb=4096,
        cores_donados=2,
        tiene_gpu=False,
        tokens_por_segundo=1.0,
        estado=estado,
    )
    return Candidato(modelo_hash=modelo, posicion=posicion, nodo=nodo)


def test_modelo_con_todas_las_posiciones_cubiertas_esta_listo() -> None:
    candidatos = [_candidato("m", 0, "a"), _candidato("m", 1, "b"), _candidato("m", 1, "c")]

    [resumen] = resumir_modelos(candidatos)

    assert resumen == {
        "modelo_hash": "m",
        "total_posiciones": 2,
        "nodos_disponibles": 3,
        "listo": True,
    }


def test_modelo_con_una_posicion_sin_nodo_disponible_no_esta_listo() -> None:
    candidatos = [_candidato("m", 0, "a"), _candidato("m", 1, "b", EstadoNodo.CAIDO)]

    [resumen] = resumir_modelos(candidatos)

    assert resumen["listo"] is False
    assert resumen["nodos_disponibles"] == 1
    assert resumen["total_posiciones"] == 2


def test_un_nodo_en_dos_posiciones_se_cuenta_una_sola_vez() -> None:
    candidatos = [_candidato("m", 0, "a"), _candidato("m", 1, "a")]

    [resumen] = resumir_modelos(candidatos)

    assert resumen["nodos_disponibles"] == 1
    assert resumen["listo"] is True


def test_los_modelos_listos_van_primero() -> None:
    candidatos = [
        _candidato("a-incompleto", 0, "n1", EstadoNodo.CAIDO),
        _candidato("z-listo", 0, "n2"),
    ]

    hashes = [m["modelo_hash"] for m in resumir_modelos(candidatos)]

    assert hashes == ["z-listo", "a-incompleto"]


def test_sin_candidatos_no_hay_modelos() -> None:
    assert resumir_modelos([]) == []


def test_endpoint_modelos_lista_el_modelo_registrado() -> None:
    modelo = f"hash-modelo-{uuid4()}"
    with TestClient(app) as cliente:
        cliente.post(
            "/nodos/registro",
            json={
                "nodo_id": f"nodo-{uuid4()}",
                "ram_donada_mb": 8192,
                "cores_donados": 4,
                "tiene_gpu": False,
                "modelo_hash": modelo,
                "posicion": 0,
                "tokens_por_segundo": 5.0,
            },
        )

        modelos = cliente.get("/modelos").json()

    propio = [m for m in modelos if m["modelo_hash"] == modelo]
    assert propio == [
        {"modelo_hash": modelo, "total_posiciones": 1, "nodos_disponibles": 1, "listo": True}
    ]


def test_el_front_se_sirve_en_app_y_la_raiz_redirige() -> None:
    with TestClient(app) as cliente:
        raiz = cliente.get("/", follow_redirects=False)
        pagina = cliente.get("/app/")

    assert raiz.status_code in (302, 307)
    assert raiz.headers["location"] == "/app/"
    assert pagina.status_code == 200
    assert "text/html" in pagina.headers["content-type"]
    assert "La Colmena" in pagina.text
