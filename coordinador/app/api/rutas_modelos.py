from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.dependencias import repo_candidatos
from app.dominio.modelos import resumir_modelos
from app.infraestructura.repositorios.base import RepositorioCandidatos

router = APIRouter(prefix="/modelos", tags=["modelos"])


@router.get("")
async def listar_modelos(
    repositorio: RepositorioCandidatos = Depends(repo_candidatos),
) -> list[dict]:
    return resumir_modelos(await repositorio.listar_todos())
