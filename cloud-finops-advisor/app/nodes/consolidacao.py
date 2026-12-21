"""Nós de junção paralela e persistência de análises/rascunho no estado da sessão."""

from typing import Any

from google.adk.events.event import Event
from google.adk.workflow import JoinNode, node

from app.schemas import AdrFinal

consolidar_especialistas = JoinNode(name="consolidar_especialistas")


@node(name="salvar_analises_especialistas")
def salvar_analises_especialistas(node_input: dict[str, Any]) -> Event:
    """Persiste as saídas dos 3 especialistas no estado da sessão para o decisor e o loop."""
    return Event(
        output=node_input,
        state={
            "analise_arquitetura": node_input.get("arquiteto_gcp", {}),
            "analise_finops": node_input.get("especialista_finops", {}),
            "analise_seguranca": node_input.get("analista_seguranca", {}),
        },
    )


@node(name="salvar_rascunho_adr")
def salvar_rascunho_adr(node_input: AdrFinal) -> Event:
    """Persiste o rascunho de ADR na sessão antes da revisão FinOps/SRE."""
    adr_dict = node_input.model_dump()
    return Event(output=adr_dict, state={"adr_atual": adr_dict})
