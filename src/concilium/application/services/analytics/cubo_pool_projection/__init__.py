"""Projeções (faces) do Cubo de Pool Instancial — ADR-086 Fases 3-4.

Espelha o contrato de projeção do ADR-069 (CuboAnalitico):
``{face, granularidade, unit_type, chart_hint, columns[], rows[], operator_meta, totais, narrativa[]}``.

Separação rígida (ADR-086 H4):
  - Faces **físicas** (do CuboPoolInstancial): contagens do que cada slot fez, sem valor monetário.
  - Faces **monetárias** (#232, P23 N19): da decomposição exata do pool; ``economia_pool`` e
    ``causa_custo`` não têm testemunha exata e voltam sem linhas (N19.5).

Cada face inclui ``narrativa``: frases descritivas geradas dos próprios dados, com caveats explícitos.
"""

from ._dispatch import (
    _slice_cubo_por_filtros,
    _truncar_rows_projection,
    cubo_pool_projection_contract,
    resolve_cubo_pool_projection,
)
from ._faces_causais import _face_cadeia_perpetuacao
from ._faces_exatas import (
    FACES_EXATAS_POOL,
    FACES_SEM_TESTEMUNHA_POOL,
    exact_pool_totals,
    resolve_exact_pool_face,
)
from ._faces_fisicas import _face_atividade_instancia, _face_utilizacao_temporal
from ._shared import (
    _ESTADO_LABEL,
    _FACES,
    _GRANULARIDADES,
    _GRANULARIDADES_VALIDAS,
    _count_mob_demob_por_periodo,
    _fmt,
)

__all__ = [
    "FACES_EXATAS_POOL",
    "FACES_SEM_TESTEMUNHA_POOL",
    "_ESTADO_LABEL",
    "_FACES",
    "_GRANULARIDADES",
    "_GRANULARIDADES_VALIDAS",
    "_count_mob_demob_por_periodo",
    "_face_atividade_instancia",
    "_face_cadeia_perpetuacao",
    "_face_utilizacao_temporal",
    "_fmt",
    "_slice_cubo_por_filtros",
    "_truncar_rows_projection",
    "cubo_pool_projection_contract",
    "exact_pool_totals",
    "resolve_cubo_pool_projection",
    "resolve_exact_pool_face",
]
