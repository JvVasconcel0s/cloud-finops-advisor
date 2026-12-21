"""Sub-agente FinOps conectado ao servidor MCP local (stdio, custo zero)."""

import sys

from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters

from app.nodes.callbacks import handle_finops_tool_error
from app.schemas import AnaliseFinOps
from app.sub_agents._config import MCP_SERVER_PATH, default_generate_config, make_model


def create_finops_mcp_toolset() -> McpToolset:
    """Cria o McpToolset conectado ao servidor MCP local (stdio, 100% gratuito)."""
    return McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(
                command=sys.executable,
                args=[str(MCP_SERVER_PATH)],
            ),
            timeout=15.0,
        ),
        tool_filter=["estimar_custo_cloud", "consultar_free_tier_gcp"],
    )


finops_mcp_toolset = create_finops_mcp_toolset()

especialista_finops = LlmAgent(
    name="especialista_finops",
    model=make_model(),
    description="Calcula custos base/2x e consulta Free Tier GCP via ferramentas MCP locais.",
    instruction=(
        "Você é o especialista_finops do cloud_finops_advisor.\n"
        "Você recebeu os requisitos estruturados do sistema como entrada e dispõe das ferramentas MCP locais "
        "`estimar_custo_cloud` e `consultar_free_tier_gcp`.\n\n"
        "Regras obrigatórias:\n"
        "1. Chame a ferramenta MCP `estimar_custo_cloud` EXATAMENTE para as três topologias: "
        "'cloud_run', 'gke_autopilot' e 'compute_engine', usando os parâmetros numéricos "
        "(requests_mes, vcpu_horas_mes, gb_egress_mes, gb_storage_mes, banco_dados_fixo_usd) dos requisitos.\n"
        "2. PROIBIDO calcular multiplicações ou totais manualmente: copie exatamente os valores retornados "
        "por `estimar_custo_cloud` (breakdown_usd, total_mensal_base_usd e total_mensal_2x_trafego_usd).\n"
        "3. Chame a ferramenta MCP `consultar_free_tier_gcp(servico='todos')` uma única vez para checar "
        "os limites de Free Tier e referências de egress/Cloud SQL, resumindo os pontos relevantes ao caso "
        "no campo `observacoes_referencias_mcp`.\n"
        "4. Compare `total_mensal_base_usd` de cada topologia com `orcamento_mensal_usd` (se informado). "
        "Se TODAS as topologias ultrapassarem o orçamento no cenário base, marque `todas_opcoes_estouram_orcamento=True` "
        "e liste ações concretas em `sugestoes_otimizacao_orcamento` (redução de escopo, ajuste de SLA, tier de banco, free tier, CDN).\n"
        "5. Mantenha `disclaimer_direcional` fiel à nota retornada por `estimar_custo_cloud`.\n"
        "6. Responda em português (PT-BR) seguindo estritamente o schema AnaliseFinOps."
    ),
    tools=[finops_mcp_toolset],
    on_tool_error_callback=handle_finops_tool_error,
    output_schema=AnaliseFinOps,
    output_key="analise_finops",
    generate_content_config=default_generate_config(),
)
