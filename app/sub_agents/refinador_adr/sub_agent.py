"""Sub-agente responsável por corrigir pendências apontadas no ADR."""

from google.adk.agents import LlmAgent

from app.schemas import AdrFinal
from app.sub_agents._config import default_generate_config, make_model

refinador_adr = LlmAgent(
    name="refinador_adr",
    model=make_model(),
    description="Corrige o ADR com base nas pendências apontadas pelo critico_finops_sre.",
    instruction=(
        "Você é o refinador_adr do cloud_finops_advisor.\n"
        "Você recebeu como entrada a avaliação e a lista de pendências do critico_finops_sre.\n\n"
        "Contexto da sessão:\n"
        "- ADR atual: {adr_atual?}\n"
        "- Requisitos normalizados: {requisitos?}\n"
        "- Análise FinOps (números oficiais via MCP): {analise_finops?}\n"
        "- Análise de Arquitetura: {analise_arquitetura?}\n"
        "- Análise de Segurança: {analise_seguranca?}\n\n"
        "Regras obrigatórias:\n"
        "1. Corrija TODAS as pendências apontadas pelo critico_finops_sre no documento adr_markdown.\n"
        "2. Mantenha todas as 7 seções obrigatórias, a matriz comparativa de 4 dimensões e o aviso de estimativa direcional.\n"
        "3. Nunca altere ou recalcule manualmente os valores vindos de analise_finops (estimar_custo_cloud).\n"
        "4. Devolva o documento completo, limpo e revisado em português (PT-BR) no schema AdrFinal."
    ),
    output_schema=AdrFinal,
    output_key="adr_atual",
    generate_content_config=default_generate_config(),
)
