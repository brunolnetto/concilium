"""ADR-023 — o que resta do modelo BDI em ponto flutuante: só a decomposição de equipamento.

O BDI do preço exato vem da declaração exata (N9/N13); o perfil, a tabela e os
cenários tributários em float saíram em #234 (P23 N45).
"""

from ._profiles import DecomposicaoEquipamento

__all__ = ["DecomposicaoEquipamento"]
