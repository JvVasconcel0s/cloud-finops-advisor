"""Nós determinísticos de roteamento de escopo e recusa fora de escopo."""

from typing import Any

from google.adk.events.event import Event
from google.adk.workflow import node
from google.genai import types

from app.schemas import RequisitosEstruturados

MENSAGEM_FORA_DE_ESCOPO = (
    "Olá! Eu sou o **cloud_finops_advisor**, um especialista em decisões de arquitetura "
    "(ADR) e análise FinOps na **Google Cloud Platform (GCP)**.\n\n"
    "No momento só consigo ajudar com avaliação de topologias GCP e estimativas de custo. "
    "Para gerar um ADR completo, descreva o sistema informando (o que souber):\n"
    "- **Stack** (linguagem, framework, banco de dados, módulos/serviços)\n"
    "- **Volume estimado** (usuários, requisições/mês, egress e storage)\n"
    "- **SLA desejado** e requisitos de **compliance**\n"
    "- **Orçamento mensal alvo** em USD (ou BRL)"
)


@node(name="roteador_escopo")
def roteador_escopo(node_input: RequisitosEstruturados) -> Event:
    """Salva os requisitos estruturados na sessão e roteia conforme escopo."""
    requisitos_dict = node_input.model_dump()
    rota = "valido" if node_input.escopo_valido else "fora_de_escopo"
    return Event(
        output=requisitos_dict,
        state={"requisitos": requisitos_dict, "iteracao_revisao": 0},
        route=rota,
    )


@node(name="recusar_fora_de_escopo")
def recusar_fora_de_escopo(node_input: dict[str, Any]):
    """Recusa educadamente pedidos fora de escopo sem acionar especialistas ou tools."""
    yield Event(
        content=types.Content(
            role="model",
            parts=[types.Part.from_text(text=MENSAGEM_FORA_DE_ESCOPO)],
        )
    )
    yield Event(output=MENSAGEM_FORA_DE_ESCOPO)
