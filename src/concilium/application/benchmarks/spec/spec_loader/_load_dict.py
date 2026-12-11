"""BenchmarkSpecLoader — load_from_dict (montagem completa do ProjectSpec)."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from ._project_spec import ProjectSpec, iso_weeks

if TYPE_CHECKING:
    from ._host_protocol import BenchmarkSpecLoaderHost as _Base
else:
    _Base = object


class _LoadDictMixin(_Base):
    def load_from_dict(self, ref: dict[str, Any], path: Path | str) -> ProjectSpec:
        """Carrega ProjectSpec a partir de um dict ja parseado (sem re-ler o disco)."""
        path = Path(path).resolve()
        ref = self._normalize_reference_schema(ref)

        raw_projeto = ref.get("projeto")
        projeto_block: dict[str, Any] = raw_projeto if isinstance(raw_projeto, dict) else {}
        projeto_nome = self._lfd_resolve_projeto_nome(ref, projeto_block, path)

        raw_meta = ref.get("meta")
        meta_block: dict[str, Any] = raw_meta if isinstance(raw_meta, dict) else {}
        contexto_id = self._lfd_resolve_contexto_id(ref, meta_block)
        _ctx_version, _perfil_id, _perfil_version = self._lfd_resolve_context(ref, contexto_id)

        data_ini, data_fim = self._lfd_resolve_datas(ref, projeto_block)
        weeks = iso_weeks(data_ini, data_fim)
        eap = self._extract_eap(ref)
        eap = self._enrich_eap_with_cpu_ids(eap, contexto_id)

        slug = ref.get("id") or self._infer_slug_from_path(path)
        num_equipes_por_item = self._input_deriver.derive_num_equipes_por_item(ref, eap, weeks)

        # #234 (P23 N51, D3): a referência não injeta mais dinheiro na Skill 06 (BDI em float,
        # `bdi_lucro_impostos`, `categorias_config` dos indiretos); a Skill 06 já os ignorava.
        extra_inputs: dict = {}

        # NEP-030 D3: planejamento_item_overrides NÃO é mais injetado da referência.
        # Per-item cost overrides substituem o cálculo do algoritmo.
        # Se necessário no futuro, deve ser um mecanismo explícito e separado do arquivo
        # de referência (ex: config/overrides/{projeto}/planejamento.json).

        # ADR-071: repassa rcpsp_spec para skill-05 para que possa calcular
        # contratos de pool e atribuir custos proporcionalmente ao uso.
        if ref.get("rcpsp_spec"):
            extra_inputs["05-equipes-e-alocacao"] = {"rcpsp_spec": ref["rcpsp_spec"]}

        localizacao, regime_trabalho = self._lfd_resolve_localizacao_regime(ref, projeto_block)

        return ProjectSpec(
            nome=projeto_nome,
            slug=slug,
            contexto_id=contexto_id,
            contexto_version=_ctx_version,
            perfil_id=_perfil_id,
            perfil_version=_perfil_version,
            referencia_path=path,
            inputs_escopo=self._lfd_build_inputs_escopo(
                projeto_nome, localizacao, regime_trabalho, data_ini, data_fim, eap, ref
            ),
            inputs_cronograma=self._lfd_build_inputs_cronograma(ref, num_equipes_por_item),
            extra_inputs=extra_inputs,
        )

    @staticmethod
    def _lfd_build_inputs_cronograma(ref: dict[str, Any], num_equipes_por_item: dict) -> dict[str, Any]:
        """Monta `inputs_cronograma` — passthrough opcional de `rcpsp_spec` (ADR-071) e
        `logistica_consumiveis` (ADR-151: provisionamento externo de déficit declarado
        na referência, mesmo padrão de passthrough de `rcpsp_spec`)."""
        inputs_cronograma: dict[str, Any] = {"num_equipes_por_item": num_equipes_por_item}
        if ref.get("rcpsp_spec"):
            inputs_cronograma["rcpsp_spec"] = ref["rcpsp_spec"]
        if ref.get("logistica_consumiveis"):
            inputs_cronograma["logistica_consumiveis"] = ref["logistica_consumiveis"]
        return inputs_cronograma

    @staticmethod
    def _infer_slug_from_path(path: Path) -> str:
        """Infere slug do benchmark a partir do caminho da referência.

        Casos suportados:
        - benchmarks/data/<SLUG>/referencia.json
        - benchmarks/data/<SLUG>/artifacts/inputs/referencia.json
        """
        parent = path.parent
        if parent.name.lower() == "inputs" and parent.parent.name.lower() == "artifacts":
            candidate = parent.parent.parent.name
            if candidate:
                return candidate
        return parent.name
