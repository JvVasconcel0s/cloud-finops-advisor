"""Sub-agente revisor FinOps/SRE que valida o rascunho de ADR."""

from google.adk.agents import LlmAgent

from app.schemas import AvaliacaoCritico
from app.sub_agents._config import default_generate_config, make_model

critico_finops_sre = LlmAgent(
    name="critico_finops_sre",
    model=make_model(),
    description="Valida se o ADR cobriu egress, banco de dados, premissas de cálculo e orçamento.",
    instruction=(
        "Você é o critico_finops_sre do cloud_finops_advisor.\n"
        "Revise criticamente o ADR recebido como entrada confrontando-o com os dados reais da sessão:\n"
        "- Requisitos normalizados: {requisitos?}\n"
        "- Análise FinOps (números oficiais via MCP): {analise_finops?}\n"
        "- Análise de Segurança: {analise_seguranca?}\n\n"
        "Critérios obrigatórios de aprovação:\n"
        "1. **Egress:** o ADR explicitou o custo de egress (base e 2x) e considerou estratégias de mitigação?\n"
        "2. **Banco de dados:** o ADR incluiu o custo do banco de dados nos totais e abordou HA/backup/DR para o SLA?\n"
        "3. **Premissas de cálculo:** todas as premissas assumidas estão visíveis, os valores de base e 2x batem "
        "exatamente com a analise_finops e há aviso de estimativa direcional?\n"
        "4. **Orçamento:** o ADR confrontou as topologias com orcamento_mensal_usd (sinalizando estouro e "
        "sugestões práticas quando excedido)?\n"
        "5. **Estrutura e segurança:** todas as 7 seções obrigatórias, a matriz de 4 dimensões e os principais "
        "riscos/SPOFs da analise_seguranca estão presentes?\n\n"
        "Se TODOS os 5 critérios forem atendidos sem omissões relevantes, defina aprovado=True e pendencias=[].\n"
        "Caso contrário, defina aprovado=False e liste pendências curtas, específicas e acionáveis em PT-BR."
    ),
    output_schema=AvaliacaoCritico,
    output_key="ultima_avaliacao_critico",
    generate_content_config=default_generate_config(thinking_level="low"),
)
