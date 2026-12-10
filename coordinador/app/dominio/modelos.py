"""Resumen de los modelos que hay en la red, para el front (`GET /modelos`).

Función pura sin I/O, como el planificador: recibe los candidatos ya
cargados y devuelve un resumen por `modelo_hash`.
"""

from __future__ import annotations

from collections import defaultdict

from app.dominio.nodos import Candidato


def resumir_modelos(candidatos: list[Candidato]) -> list[dict]:
    """Un renglón por modelo: cuántas posiciones tiene, cuántos nodos
    disponibles lo sirven y si ya se puede usar (`listo`).

    Un modelo está `listo` cuando TODAS sus posiciones 0..total-1 tienen al
    menos un nodo disponible; si falta alguna, el planificador no podría
    armar una cadena y la consulta devolvería 503. Los listos van primero.
    """
    por_modelo: dict[str, list[Candidato]] = defaultdict(list)
    for candidato in candidatos:
        por_modelo[candidato.modelo_hash].append(candidato)

    resumen = []
    for modelo_hash, grupo in por_modelo.items():
        total_posiciones = max(c.posicion for c in grupo) + 1
        disponibles = [c for c in grupo if c.disponible()]
        posiciones_cubiertas = {c.posicion for c in disponibles}
        resumen.append(
            {
                "modelo_hash": modelo_hash,
                "total_posiciones": total_posiciones,
                "nodos_disponibles": len({c.nodo.nodo_id for c in disponibles}),
                "listo": len(posiciones_cubiertas) == total_posiciones,
            }
        )
    return sorted(resumen, key=lambda m: (not m["listo"], m["modelo_hash"]))
