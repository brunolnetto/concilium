"""Cross-domain Gold — ADR-112 F8.

Junta a taxa de fallback por projeto (Silver logs) com o resultado financeiro
exato do canonical de benchmark. Responde perguntas como:
"benchmarks com alta taxa de fallback têm desvio de custo acima do esperado?".

#221: as colunas financeiras vêm só da visão financeira exata
(`build_exact_financial_view`): situação AVALIADO/NAO_AVALIADO, custo direto
exato, participação da camada de lucro no preço e estado dos gates P21 — em
racionais exatos (string). Não há `margem_pct` nem custo legado em float.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from typing import Any

from concilium.domain.repositories.blob_storage_port import BlobStoragePort

from .cubo_logs import CuboLogs
from .pipeline import read_silver_records

logger = logging.getLogger(__name__)

FINANCIAL_COLUMNS = ("financeiro_exato", "custo_direto", "profit_layer_share", "gates_p21")

# canonical_provider: project_id -> {coluna em FINANCIAL_COLUMNS: str | None} | None
CanonicalProvider = Callable[[str], dict[str, Any] | None]


class CrossDomainBuilder:
    """Constrói a tabela Gold cross-domain (observabilidade ⋈ canonical)."""

    def __init__(self, storage: BlobStoragePort, canonical_provider: CanonicalProvider):
        self._storage = storage
        self._canonical_provider = canonical_provider

    def _read_silver_logs(self) -> list[dict[str, Any]]:
        """Lê todos os records Silver de logs, deduplicados entre arquivos."""
        return read_silver_records(self._storage, "logs")

    def _build_cross_domain_row(self, pid: str, agg: dict[str, int]) -> dict[str, Any]:
        n_total = agg["n_total"]
        n_fb = agg["n_fallbacks"]
        fallback_rate = round(n_fb / n_total, 4) if n_total else 0.0

        canonical = None
        try:
            canonical = self._canonical_provider(pid)
        except Exception as e:
            logger.warning("Falha ao obter canonical de %s: %s", pid, e)

        return {
            "project_id": pid,
            "n_total": n_total,
            "n_fallbacks": n_fb,
            "fallback_rate": fallback_rate,
            **{column: (canonical or {}).get(column) for column in FINANCIAL_COLUMNS},
        }

    def build(self) -> list[dict[str, Any]]:
        """Agrega fallback_rate por project_id e junta com o canonical resultado."""
        cubo = CuboLogs.from_silver(self._read_silver_logs())
        rows = cubo.query(
            group_by=["COALESCE(project_id, 'unknown') AS project_id"],
            aggs={
                "n_total": "COUNT(*)",
                "n_fallbacks": "COUNT(*) FILTER (WHERE fallback_type IS NOT NULL)",
            },
            order_by="project_id",
        )
        return [
            self._build_cross_domain_row(r["project_id"], {"n_total": r["n_total"], "n_fallbacks": r["n_fallbacks"]})
            for r in rows
        ]

    def write(self) -> str:
        """Persiste a tabela cross-domain em Gold como JSON. Retorna o path."""
        path = "observability/gold/cross_domain.json"
        data = self.build()
        self._storage.gravar_blob(path, json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))
        return path


def exact_financial_columns(canonical: Any) -> dict[str, Any]:
    """Colunas financeiras da linha Gold, só da visão exata (strings racionais exatas)."""
    from concilium.application.scheduling.exact_financial_view import AVALIADO, build_exact_financial_view

    view = build_exact_financial_view(canonical)
    if view.get("status") != AVALIADO:
        return {
            "financeiro_exato": view.get("status"),
            "custo_direto": None,
            "profit_layer_share": None,
            "gates_p21": None,
        }
    return {
        "financeiro_exato": AVALIADO,
        "custo_direto": (view.get("cost") or {}).get("direct"),
        "profit_layer_share": view.get("profit_layer_share"),
        "gates_p21": (view.get("gates") or {}).get("status"),
    }


def default_canonical_provider(benchmark_projects_root) -> CanonicalProvider:
    """Provider que lê canonical.json dos projetos de benchmark por project_id.

    Extrai as colunas exatas (`exact_financial_columns`). Retorna None se ausente.
    """
    from pathlib import Path

    root = Path(benchmark_projects_root)

    def _provider(project_id: str) -> dict[str, Any] | None:
        proj_dir = root / project_id
        if not proj_dir.exists():
            return None
        # Pega a versão mais recente com canonical
        canonicals = sorted(proj_dir.glob("v*/canonical.json"))
        if not canonicals:
            return None
        try:
            return exact_financial_columns(json.loads(canonicals[-1].read_text(encoding="utf-8")))
        except Exception as e:
            logger.warning("Falha ao ler canonical de %s: %s", project_id, e)
            return None

    return _provider
