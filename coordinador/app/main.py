from __future__ import annotations

import asyncio
import logging
import time
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api import rutas_metricas, rutas_modelos, rutas_nodos, rutas_usuarios, websockets
from app.config import configuracion
from app.infraestructura.repositorios.candidatos import (
    RepositorioCandidatosEnMemoria,
    RepositorioCreditosEnMemoria,
    RepositorioTrabajosEnMemoria,
)
from app.infraestructura.repositorios.postgres import (
    RepositorioCandidatosPostgres,
    RepositorioCreditosPostgres,
    RepositorioTrabajosPostgres,
    armar_pool,
)

registro = logging.getLogger("la_colmena")


async def _vigilar_latidos(app: FastAPI) -> None:
    """Marca CAIDOS los nodos que dejaron de latir.

    Corre cada timeout/3 para que la detección tenga a lo sumo ~1.3×timeout
    de retraso sin generar carga apreciable.
    """
    intervalo = max(1.0, configuracion.latido_timeout_s / 3)
    while True:
        await asyncio.sleep(intervalo)
        try:
            caidos = await app.state.repositorio_candidatos.marcar_caidos_sin_latido(
                ahora_unix=time.time(),
                timeout_s=configuracion.latido_timeout_s,
            )
            for nodo_id in caidos:
                registro.warning("nodo %s sin heartbeat: marcado CAIDO", nodo_id)
        except Exception:  # noqa: BLE001 - el vigilante no debe morir por un error de BD
            registro.exception("fallo el vigilante de heartbeats")


async def _vigilar_trabajos_vencidos(app: FastAPI) -> None:
    """Marca FALLIDO los trabajos EN_CURSO que se pasaron del timeout.

    Cubre el caso en que el nodo asignado muere (o pierde el canal) entre
    procesar la consulta y mandar el `resultado`: sin este vigilante, ese
    trabajo quedaría EN_CURSO para siempre y el usuario nunca sabría que
    no va a llegar respuesta.
    """
    intervalo = max(1.0, configuracion.trabajo_timeout_s / 3)
    while True:
        await asyncio.sleep(intervalo)
        try:
            vencidos = await app.state.repositorio_trabajos.marcar_vencidos(
                ahora_unix=time.time(),
                timeout_s=configuracion.trabajo_timeout_s,
            )
            for trabajo_id in vencidos:
                registro.warning("trabajo %s sin resultado a tiempo: marcado FALLIDO", trabajo_id)
        except Exception:  # noqa: BLE001 - el vigilante no debe morir por un error de BD
            registro.exception("fallo el vigilante de trabajos vencidos")


async def _vigilar_cola(app: FastAPI) -> None:
    """Reintenta despachar los trabajos EN_COLA.

    Cubre dos casos: la consulta llegó antes de que el nodo elegido abriera
    su canal WebSocket, o no había ningún candidato para alguna posición
    todavía (puede aparecer uno más tarde). La lógica de replanificación y
    despacho vive en `rutas_usuarios.reintentar_cola` — el vigilante solo
    decide cada cuánto correrla y loguea el resultado.
    """
    intervalo = max(1.0, configuracion.reintento_cola_s)
    while True:
        await asyncio.sleep(intervalo)
        try:
            despachados = await rutas_usuarios.reintentar_cola(app)
            for trabajo_id in despachados:
                registro.info("trabajo %s en cola redespachado", trabajo_id)
        except Exception:  # noqa: BLE001 - el vigilante no debe morir por un error de BD
            registro.exception("fallo el vigilante de cola")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Arma repositorios y conexiones: Postgres si COMUNIDAD_IA_BD_URL está
    definida, memoria si no (dev y tests). Arranca el vigilante de
    heartbeats y cierra todo al apagar.
    """
    if configuracion.bd_url:
        pool = await armar_pool(configuracion.bd_url)
        app.state.repositorio_candidatos = RepositorioCandidatosPostgres(pool)
        app.state.repositorio_trabajos = RepositorioTrabajosPostgres(pool)
        app.state.repositorio_creditos = RepositorioCreditosPostgres(pool)
        app.state.pool_bd = pool
    else:
        pool = None
        app.state.repositorio_candidatos = RepositorioCandidatosEnMemoria()
        app.state.repositorio_trabajos = RepositorioTrabajosEnMemoria()
        app.state.repositorio_creditos = RepositorioCreditosEnMemoria()

    app.state.gestor_conexiones = websockets.GestorConexiones()
    vigilante_latidos = asyncio.create_task(_vigilar_latidos(app))
    vigilante_trabajos = asyncio.create_task(_vigilar_trabajos_vencidos(app))
    vigilante_cola = asyncio.create_task(_vigilar_cola(app))

    yield

    for vigilante in (vigilante_latidos, vigilante_trabajos, vigilante_cola):
        vigilante.cancel()
        with suppress(asyncio.CancelledError):
            await vigilante
    if pool is not None:
        await pool.close()


DIRECTORIO_FRONT = Path(__file__).parent / "estatico"

app = FastAPI(title=configuracion.nombre_app, lifespan=lifespan)

app.include_router(rutas_nodos.router)
app.include_router(rutas_usuarios.router)
app.include_router(rutas_metricas.router)
app.include_router(rutas_modelos.router)
app.include_router(websockets.router)


# Front web (una sola página, sin build): lo sirve el propio coordinador en
# el mismo origen, así no hace falta CORS. Va después de los routers para no
# tapar ninguna ruta de la API.
app.mount("/app", StaticFiles(directory=DIRECTORIO_FRONT, html=True), name="front")


@app.get("/", include_in_schema=False)
def raiz() -> RedirectResponse:
    return RedirectResponse(url="/app/")


@app.get("/salud")
def salud() -> dict[str, str]:
    return {"estado": "ok", "entorno": configuracion.entorno}
