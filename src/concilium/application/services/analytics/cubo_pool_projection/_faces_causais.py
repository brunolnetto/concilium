"""Projeções (faces) do Cubo de Pool Instancial — ADR-086 Fases 3-4.

Faces causais/estruturais (causa do custo, economia de pool, cadeia de perpetuação).
"""

from __future__ import annotations


def _face_cadeia_perpetuacao(cubo, contratos, cadeias, *, top_n=300, **_):
    rows = []
    for ch in cadeias:
        rows.append(
            {
                "cadeia_id": ch.cadeia_id,
                "tipo_id": ch.tipo_id,
                "atividades": " → ".join(ch.item_ids),
                "n_atividades": len(ch.item_ids),
                "semanas_ativas": ch.semanas_ativas,
                "semanas_ociosas": ch.semanas_ociosas,
                "n_mob_demob": ch.n_mobilizacoes + ch.n_desmobilizacoes,
            }
        )
    rows.sort(key=lambda r: (-r["n_atividades"], r["cadeia_id"]))
    columns = [
        {"id": "cadeia_id", "label": "Cadeia", "dtype": "str", "role": "class"},
        {"id": "tipo_id", "label": "Tipo", "dtype": "str", "role": "series"},
        {"id": "atividades", "label": "Atividades perpetuadas", "dtype": "str", "role": "x"},
        {"id": "semanas_ativas", "label": "Ativas", "dtype": "int", "role": "value"},
        {"id": "semanas_ociosas", "label": "Ociosas", "dtype": "int", "role": "value"},
        {"id": "n_mob_demob", "label": "Mob+Demob", "dtype": "int", "role": "value"},
    ]
    multi = [r for r in rows if r["n_atividades"] > 1]
    narrativa = [
        f"{len(rows)} cadeia(s) de perpetuação; {len(multi)} agregam ≥2 atividades com frota mantida "
        "entre elas (1 mob + 1 demob por cadeia, evitando remobilização)."
    ]
    for r in multi[:4]:
        narrativa.append(
            f"{r['cadeia_id']} ({r['tipo_id']}): {r['atividades']} — {r['semanas_ativas']} sem. ativas, "
            f"{r['semanas_ociosas']} ociosas."
        )
    return columns, rows, narrativa, {"n_cadeias": len(rows), "n_cadeias_multi": len(multi)}


