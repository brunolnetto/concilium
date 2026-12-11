"""Commands: bdi show, bdi update.

Permite ao Engenheiro Sênior visualizar e atualizar a declaração exata de BDI de
um projeto via HiL (Human-in-the-Loop). A declaração é um snapshot imutável
versionado. O perfil em ponto flutuante não é mais gravado (#234, P23 N45).

`bdi show` exibe o que o preço exato lê (N9.1, #206): a declaração exata salva
e as camadas efetivas por categoria. O perfil em ponto flutuante só é
identificado como legado; os seus valores não são exibidos nem convertidos.

"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import typer
from rich import print as rprint
from rich.console import Console

from concilium.application.scheduling.exact_pricing_declaration import (
    PROJECT_SCHEMA,
    PricingDeclarationError,
    validate_project_declaration,
)
from concilium.application.scheduling.project_bdi_exact_status import (
    ESTADO_TEXTO,
    EXACT,
    exact_project_bdi_status,
    load_project_profile,
)
from concilium.application.scheduling.project_bdi_exact_store import (
    ProjectBdiExactError,
    save_exact_project_bdi,
    version_path,
)
from concilium.presentation.cli.shared import resolve_project

app = typer.Typer(
    name="bdi",
    help="Gestão do perfil BDI do projeto (ADR-023 §D6).",
    no_args_is_help=True,
)


def _load_profile(project: Any) -> tuple[str | None, dict[str, Any] | None, str | None]:
    """Perfil da construtora do contexto do projeto: `(perfil_id, perfil, motivo)`."""
    from concilium.application.runtime import Runtime
    from concilium.presentation.cli.shared import _config_root

    return load_project_profile(Runtime(_config_root()), project.meta)


_ORIGEM = {"profile": "perfil", "project": "projeto"}

def _campo(nome: str, campo: dict[str, str]) -> str:
    return f"{nome}={campo['valor']} [{_ORIGEM[campo['origem']]}]"


def bdi_status_lines(projeto: str, status: dict[str, Any]) -> list[str]:
    """Linhas de texto simples de `bdi show` a partir do status exato do projeto."""
    estado = status["estado"]
    lines = [f"Perfil BDI — {projeto}", f"Estado: {estado} — {ESTADO_TEXTO[estado]}"]
    if status["motivo"]:
        lines.append(f"Motivo: {status['motivo']}")
    registro = status["registro"]
    if registro is not None:
        lines += [
            f"  Versão:          {registro['versao']}",
            f"  Confirmado por:  {registro['confirmado_por']}",
            f"  Data:            {registro['confirmado_em']}",
            f"  Content hash:    {registro['content_hash']}",
        ]
        if registro.get("motivo_revisao"):
            lines.append(f"  Motivo revisão:  {registro['motivo_revisao']}")
        lines.append(f"  Fonte:           {status['declaracao']['fonte']}")
        lines.append("Campos declarados pelo projeto (os demais são do perfil da construtora):")
        lines += [f"  {c['linha']}.{c['campo']} = {c['valor']}" for c in status["campos_declarados"]]
    camadas = status["camadas"]
    if camadas is not None:
        lines.append(
            f"Camadas efetivas por categoria (perfil '{status['perfil_id']}' fundido com o projeto; "
            "valores exatos, origem entre colchetes):"
        )
        for categoria, c in camadas["categorias"].items():
            lines.append(
                f"  {categoria} (linha {c['linha']}, {c['natureza']}): markup = {c['markup']} "
                f"(≈ {c['markup_aprox']}, aproximado)"
            )
            lines.append(f"    overhead: {_campo('ac', c['ac'])}  {_campo('rsg', c['rsg'])}  {_campo('df', c['df'])}")
            lines.append(f"    lucro:    {_campo('l', c['l'])}")
            lines.append("    tributos: " + "  ".join(_campo(nome, t) for nome, t in c["tributos"].items()))
    elif status["camadas_motivo"]:
        lines.append(f"Camadas efetivas não exibidas: {status['camadas_motivo']}")
    legado = status["perfil_legado"]
    if legado["existe"]:
        lines.append(
            f"Perfil legado em ponto flutuante: bdi/perfil_bdi.json v{legado.get('versao', '?')} "
            f"(confirmado por {legado.get('confirmado_por', '?')}) — não é usado pelo preço exato e nunca é convertido."
        )
    if estado != EXACT:
        lines.append(
            f"Para declarar em forma exata: concilium bdi update {projeto} --from-file exato.json "
            f"--confirmado-por <nome> (JSON com schema {PROJECT_SCHEMA}, números como strings exatas)."
        )
    return lines


@app.command("show")
def bdi_show(
    projeto: str = typer.Argument(..., help="Nome ou UUID do projeto."),
) -> None:
    """Exibe a declaração exata de BDI do projeto e as camadas efetivas por categoria (N9.1)."""
    project = resolve_project(projeto)
    perfil_id, perfil, motivo = _load_profile(project)
    status = exact_project_bdi_status(project, perfil, perfil_id=perfil_id, perfil_motivo=motivo)
    console = Console()
    for line in bdi_status_lines(projeto, status):
        console.print(line, markup=False, highlight=False, soft_wrap=True)


def _bu_update_exato(
    projeto: str, declaracao: dict[str, Any], confirmado_por: str, motivo: str | None, yes: bool
) -> None:
    """Valida e salva a declaração exata do projeto (N9.1) em `bdi/perfil_bdi_exato*.json`."""
    try:
        validate_project_declaration(declaracao)
    except PricingDeclarationError as e:
        rprint(f"[red]Declaração exata inválida: {e}[/red]")
        raise typer.Exit(1) from None

    project = resolve_project(projeto)
    rprint(f"\n[bold]Declaração exata de BDI do projeto[/bold] — fonte: {declaracao['fonte']}")
    for linha, campos in declaracao["linhas"].items():
        if "l" in campos:
            rprint(f"  {linha}.l = {campos['l']}")
        for tributo, entrada in campos.get("tributos", {}).items():
            valor = entrada["aliquota"] if entrada["aplicavel"] else "não aplicável"
            rprint(f"  {linha}.{tributo} = {valor}")
    if not yes and not typer.confirm(f"\nConfirmar declaração exata de BDI para '{projeto}'?", default=False):
        rprint("[yellow]Operação cancelada.[/yellow]")
        raise typer.Exit(0)
    try:
        salvo = save_exact_project_bdi(
            project,
            str(project.meta["id"]),
            declaracao,
            confirmado_por=confirmado_por,
            motivo_revisao=motivo,
        )
    except ProjectBdiExactError as e:
        rprint(f"[red]Declaração exata não salva: {e}[/red]")
        raise typer.Exit(1) from None
    rprint(f"\n[green][OK][/green] Declaração exata de BDI v{salvo['versao']} salva.")
    rprint(f"  Hash: {salvo['content_hash']}")
    rprint(f"  Path: {version_path(salvo['versao'])}")
    for campo in (salvo.get("diff") or {}).get("campos_alterados", []):
        rprint(f"  [yellow]alterado[/yellow]: {campo}")


@app.command("update")
def bdi_update(
    projeto: str = typer.Argument(..., help="Nome ou UUID do projeto."),
    from_file: Path = typer.Option(
        ...,
        "--from-file",
        "-f",
        help="JSON com a declaração exata de BDI (schema concilium.projeto.bdi-exato.v1).",
        exists=True,
        readable=True,
    ),
    confirmado_por: str = typer.Option(
        ...,
        "--confirmado-por",
        "-u",
        help="Nome do Engenheiro Sênior responsável.",
    ),
    motivo: str | None = typer.Option(
        None,
        "--motivo",
        "-m",
        help="Motivo da revisão (obrigatório se já existe um perfil).",
    ),
    yes: bool = typer.Option(False, "--yes", "-y", help="Confirma sem prompt interativo."),
) -> None:
    """Atualiza a declaração exata de BDI do projeto (snapshot imutável versionado, N9.1).

    Só aceita a declaração exata (schema concilium.projeto.bdi-exato.v1). O perfil em
    ponto flutuante (tributario + lucro) foi removido em #234 (P23 N45): um arquivo
    nesse formato é recusado e nada é gravado.
    """
    # Lê novo perfil do arquivo
    try:
        novo_raw: dict[str, Any] = json.loads(from_file.read_text(encoding="utf-8"))
    except Exception as e:
        rprint(f"[red]Falha ao ler arquivo: {e}[/red]")
        raise typer.Exit(1) from None

    # N9.1: só a declaração exata é gravada — é a única que o preço exato lê.
    if isinstance(novo_raw, dict) and novo_raw.get("schema") == PROJECT_SCHEMA:
        _bu_update_exato(projeto, novo_raw, confirmado_por, motivo, yes)
        return
    rprint(
        f"[red]Arquivo recusado: o perfil BDI em ponto flutuante (tributario + lucro) não é mais aceito "
        f"(#234, P23 N45). Declare o BDI em decimais exatos com o schema {PROJECT_SCHEMA}.[/red]"
    )
    raise typer.Exit(1)
