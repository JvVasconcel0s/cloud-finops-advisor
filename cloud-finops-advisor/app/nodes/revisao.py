"""Nós controladores do loop de revisão FinOps/SRE (teto rígido de iterações)."""

from google.adk.agents.context import Context
from google.adk.events.event import Event
from google.adk.workflow import node

from app.schemas import MAX_ITERACOES_REVISAO, AdrFinal, AvaliacaoCritico


@node(name="controlador_critico")
def controlador_critico(ctx: Context, node_input: AvaliacaoCritico) -> Event:
    """Encerra o loop quando aprovado ou aciona refinador_adr incrementando o contador."""
    avaliacao_dict = node_input.model_dump()
    if node_input.aprovado:
        return Event(
            output=ctx.state["adr_atual"],
            state={"ultima_avaliacao_critico": avaliacao_dict},
            route="aprovado",
        )
    nova_iteracao = int(ctx.state.get("iteracao_revisao", 0)) + 1
    return Event(
        output=avaliacao_dict,
        state={
            "ultima_avaliacao_critico": avaliacao_dict,
            "iteracao_revisao": nova_iteracao,
        },
        route="refinar",
    )


@node(name="controlador_refino")
def controlador_refino(ctx: Context, node_input: AdrFinal) -> Event:
    """Atualiza o ADR na sessão e impõe o teto rígido de MAX_ITERACOES_REVISAO voltas."""
    adr_dict = node_input.model_dump()
    iteracao_atual = int(ctx.state.get("iteracao_revisao", 0))
    rota = "encerrar" if iteracao_atual >= MAX_ITERACOES_REVISAO else "continuar"
    return Event(
        output=adr_dict,
        state={"adr_atual": adr_dict},
        route=rota,
    )
