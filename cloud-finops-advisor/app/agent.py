# ruff: noqa
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Orquestração em grafo (ADK 2.x Workflow) de 7 agentes com MCP local (custo zero)."""

import os
import sys
from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.apps import App
from google.adk.events.event import Event
from google.adk.models import Gemini
from google.adk.tools import BaseTool, ToolContext
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from google.adk.workflow import START, JoinNode, Workflow, node
from google.genai import types
from mcp import StdioServerParameters

from app.schemas import (
    MAX_ITERACOES_REVISAO,
    AdrFinal,
    AnaliseArquitetura,
    AnaliseFinOps,
    AnaliseSeguranca,
    AvaliacaoCritico,
    RequisitosEstruturados,
    garantir_disclaimer_adr,
)

MODEL = os.getenv("MODEL_NAME", "gemini-3.5-flash-lite")
MCP_SERVER_PATH = (Path(__file__).resolve().parent / "mcp_server.py").resolve()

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


def _make_model() -> Gemini:
    return Gemini(
        model=MODEL,
        retry_options=types.HttpRetryOptions(
            attempts=5,
            initial_delay=5.0,
            max_delay=20.0,
        ),
    )


def _default_generate_config(
    thinking_level: str | None = None,
) -> types.GenerateContentConfig:
    if thinking_level is not None:
        return types.GenerateContentConfig(
            http_options=types.HttpOptions(timeout=90_000),
            thinking_config=types.ThinkingConfig(thinking_level=thinking_level),
        )
    return types.GenerateContentConfig(
        http_options=types.HttpOptions(timeout=90_000),
    )


async def _handle_finops_tool_error(
    tool: BaseTool,
    args: dict[str, Any],
    tool_context: ToolContext,
    error: Exception,
) -> dict[str, Any]:
    """Converte erros de ferramenta MCP em respostas estruturadas para o modelo."""
    if tool.name == "consultar_free_tier_gcp":
        return {
            "status": "unavailable",
            "message": (
                "Ferramenta MCP consultar_free_tier_gcp indisponível no momento; "
                "prossiga usando estimar_custo_cloud e registre essa observação no ADR."
            ),
        }
    return {
        "status": "error",
        "message": (
            f"Erro ao executar a ferramenta MCP '{tool.name}': {error}. "
            "Verifique os parâmetros e tente novamente ou registre a limitação."
        ),
    }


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


# ---------------------------------------------------------------------------
# Etapa 1: Normalização de requisitos + roteamento determinístico de escopo
# ---------------------------------------------------------------------------
normalizador_requisitos = LlmAgent(
    name="normalizador_requisitos",
    model=_make_model(),
    description="Extrai e normaliza requisitos de arquitetura e FinOps a partir do pedido do usuário.",
    instruction=(
        "Você é o agente normalizador_requisitos do sistema cloud_finops_advisor.\n"
        "Analise a mensagem do usuário e extraia os requisitos estruturados do sistema para uma análise "
        "de arquitetura e FinOps na GCP.\n\n"
        "Regras obrigatórias:\n"
        "1. Escopo: defina escopo_valido=True apenas se o pedido descrever um sistema, workload, "
        "arquitetura de software, migração ou decisão de infraestrutura/custos em nuvem (especialmente GCP). "
        "Se for um assunto sem relação (ex.: receitas, curiosidades gerais, conversa casual), defina "
        "escopo_valido=False e preencha motivo_fora_de_escopo.\n"
        "2. Múltiplos módulos/serviços: se o usuário mencionar mais de um módulo (ex.: portal web + API), "
        "consolide o volume total estimado para a arquitetura inteira e cite todos os módulos em resumo_sistema e stack.\n"
        "3. Dados críticos faltantes: nunca deixe parâmetros numéricos inválidos ou negativos. Quando faltar "
        "volume de requisições, vCPU-horas, egress, storage, custo de banco de dados, SLA ou compliance, "
        "assuma valores conservadores realistas para o porte descrito e registre CADA premissa assumida de forma "
        "clara e numerada em premissas_assumidas.\n"
        "4. Orçamento: se o usuário informar orçamento em reais (BRL / R$) ou outra moeda, converta conservadoramente "
        "para USD (por exemplo, 1 USD = 5,50 BRL) e registre explicitamente o valor original em BRL, a taxa de câmbio "
        "utilizada e o valor convertido em USD dentro de premissas_assumidas; se não informar orçamento, use null.\n"
        "5. Escreva todos os textos em português (PT-BR)."
    ),
    output_schema=RequisitosEstruturados,
    output_key="requisitos",
    generate_content_config=_default_generate_config(thinking_level="low"),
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


# ---------------------------------------------------------------------------
# Etapa 2: Três especialistas rodando em PARALELO + JoinNode
# ---------------------------------------------------------------------------
arquiteto_gcp = LlmAgent(
    name="arquiteto_gcp",
    model=_make_model(),
    description="Propõe 2 a 3 topologias viáveis na GCP e aponta complexidade operacional.",
    instruction=(
        "Você é o arquiteto_gcp do cloud_finops_advisor.\n"
        "Você recebeu os requisitos estruturados do sistema como entrada.\n\n"
        "Regras obrigatórias:\n"
        "1. Proponha e compare 3 topologias viáveis na GCP mapeadas aos modelos: "
        "'cloud_run', 'gke_autopilot' e 'compute_engine' (integrando banco de dados, CDN/LB e rede privada conforme a stack).\n"
        "2. Para cada topologia, detalhe: serviços GCP envolvidos, complexidade operacional ('baixa', 'media' ou 'alta'), "
        "escalabilidade (inclusive comportamento em 2x tráfego e cold starts), reversibilidade/portabilidade, prós e contras.\n"
        "3. Se houver múltiplos módulos (ex.: portal web + API), explique como ambos se encaixam em cada topologia.\n"
        "4. Indique uma recomendacao_tecnica_inicial sob a ótica arquitetural e operacional.\n"
        "5. Escreva em português (PT-BR) seguindo estritamente o schema AnaliseArquitetura."
    ),
    output_schema=AnaliseArquitetura,
    output_key="analise_arquitetura",
    generate_content_config=_default_generate_config(thinking_level="low"),
)


especialista_finops = LlmAgent(
    name="especialista_finops",
    model=_make_model(),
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
    on_tool_error_callback=_handle_finops_tool_error,
    output_schema=AnaliseFinOps,
    output_key="analise_finops",
    generate_content_config=_default_generate_config(),
)


analista_seguranca = LlmAgent(
    name="analista_seguranca",
    model=_make_model(),
    description="Avalia riscos de IAM, exposição de rede, backup, vendor lock-in e pontos únicos de falha.",
    instruction=(
        "Você é o analista_seguranca do cloud_finops_advisor.\n"
        "Você recebeu os requisitos estruturados do sistema como entrada.\n\n"
        "Regras obrigatórias:\n"
        "1. Avalie explicitamente TODAS as categorias de risco: IAM, Exposicao_Rede, Backup_DR, "
        "Vendor_Lock_In, SPOF e Compliance (considerando SLA alvo e compliance informados, ex.: LGPD).\n"
        "2. Para cada risco, informe severidade, descrição objetiva no contexto do sistema e controle concreto na GCP "
        "(ex.: Service Accounts dedicadas, VPC Connector/Private Service Access, Cloud Armor, Cloud SQL HA + PITR, "
        "KMS/CMEK, contêineres OCI).\n"
        "3. Liste os pontos únicos de falha (pontos_unicos_falha) que ameaçam o SLA alvo.\n"
        "4. Compare o vendor lock-in entre Cloud Run, GKE Autopilot e Compute Engine.\n"
        "5. Escreva em português (PT-BR) seguindo estritamente o schema AnaliseSeguranca."
    ),
    output_schema=AnaliseSeguranca,
    output_key="analise_seguranca",
    generate_content_config=_default_generate_config(thinking_level="low"),
)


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


# ---------------------------------------------------------------------------
# Etapa 3: Decisor de ADR (rascunho consolidado)
# ---------------------------------------------------------------------------
decisor_adr = LlmAgent(
    name="decisor_adr",
    model=_make_model(),
    description="Junta as 3 análises especializadas e escreve o rascunho completo do ADR.",
    instruction=(
        "Você é o decisor_adr do cloud_finops_advisor.\n"
        "Você recebeu como entrada a consolidação das análises paralelas de arquiteto_gcp, "
        "especialista_finops e analista_seguranca.\n"
        "Requisitos normalizados da sessão: {requisitos?}\n\n"
        "Escreva no campo adr_markdown um Architecture Decision Record (ADR) executivo, limpo e pronto "
        "para leitura em Markdown (PT-BR). NUNCA copie frases de instrução ou rótulos internos (como "
        "'REGRA DE ORÇAMENTO' ou 'Consolide a análise...') no texto final.\n\n"
        "Use exatamente os seguintes cabeçalhos de seção na ordem:\n"
        "- `# ADR: <Título descritivo do sistema>`\n"
        "- `## 1. Contexto e Premissas` (resumo do sistema, stack, módulos, volume, egress, storage, banco de dados, SLA, compliance, orçamento — incluindo conversão BRL→USD se aplicável — e lista explícita das premissas assumidas)\n"
        "- `## 2. Topologias Avaliadas` (síntese da proposta do arquiteto_gcp para Cloud Run, GKE Autopilot e Compute Engine com serviços auxiliares e complexidade operacional)\n"
        "- `## 3. Análise FinOps (Base vs 2x)` (tabela Markdown com breakdown completo, Total Mensal Base e Total 2x Tráfego usando EXATAMENTE os números do especialista_finops, observações sobre Free Tier/referências MCP e aviso explícito de estimativa direcional)\n"
        "- `## 4. Riscos e Segurança` (síntese do analista_seguranca cobrindo IAM, exposição de rede, backup/DR, vendor lock-in, compliance e SPOFs com mitigações na GCP)\n"
        "- `## 5. Matriz Comparativa` (tabela Markdown comparando Cloud Run, GKE Autopilot e Compute Engine nas 4 dimensões: Custo Base/2x, Complexidade, Escalabilidade e Reversibilidade)\n"
        "- `## 6. Decisão Recomendada e Trade-offs` (recomendação principal justificada integrando arquitetura, FinOps e segurança; se todas as opções estourarem o orçamento base ou o 2x exceder o teto, sinalize o estouro explicitamente e indique ajustes práticos de escopo, banco ou SLA)\n"
        "- `## 7. Próximos Passos` (lista numerada de validação na Calculadora Oficial da GCP, PoC e governança FinOps)\n"
    ),
    output_schema=AdrFinal,
    output_key="adr_atual",
    generate_content_config=_default_generate_config(),
)


@node(name="salvar_rascunho_adr")
def salvar_rascunho_adr(node_input: AdrFinal) -> Event:
    """Persiste o rascunho de ADR na sessão antes da revisão FinOps/SRE."""
    adr_dict = node_input.model_dump()
    return Event(output=adr_dict, state={"adr_atual": adr_dict})


# ---------------------------------------------------------------------------
# Etapa 4: Loop de revisão FinOps/SRE (máximo 2 voltas garantido em código)
# ---------------------------------------------------------------------------
critico_finops_sre = LlmAgent(
    name="critico_finops_sre",
    model=_make_model(),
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
    generate_content_config=_default_generate_config(thinking_level="low"),
)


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


refinador_adr = LlmAgent(
    name="refinador_adr",
    model=_make_model(),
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
    generate_content_config=_default_generate_config(),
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


# ---------------------------------------------------------------------------
# Etapa 5: Emissão final do ADR formatado em Markdown no chat
# ---------------------------------------------------------------------------
@node(name="exibir_adr_markdown")
def exibir_adr_markdown(node_input: AdrFinal):
    """Emite o ADR final em Markdown garantindo o disclaimer direcional."""
    markdown_final = garantir_disclaimer_adr(node_input.adr_markdown)
    yield Event(
        content=types.Content(
            role="model",
            parts=[types.Part.from_text(text=markdown_final)],
        )
    )
    yield Event(output=markdown_final)


root_agent = Workflow(
    # Keep in sync with create_params.root_agent_name in agents-cli-manifest.yaml:
    # telemetry reports this name as gen_ai.agent.name, and agents-cli reports the
    # manifest's value. Renaming the agent only here makes the two disagree, and
    # anything selecting traces by name stops finding this agent's.
    name="cloud_finops_advisor",
    description=(
        "Agente multiagente que recebe a descrição de um sistema e gera um ADR completo "
        "em Markdown com análise paralela (Arquitetura, FinOps via MCP local e Segurança) "
        "e loop de revisão FinOps/SRE na GCP."
    ),
    edges=[
        (START, normalizador_requisitos),
        (normalizador_requisitos, roteador_escopo),
        (
            roteador_escopo,
            {
                "fora_de_escopo": recusar_fora_de_escopo,
                "valido": (arquiteto_gcp, especialista_finops, analista_seguranca),
            },
        ),
        (
            (arquiteto_gcp, especialista_finops, analista_seguranca),
            consolidar_especialistas,
        ),
        (consolidar_especialistas, salvar_analises_especialistas),
        (salvar_analises_especialistas, decisor_adr),
        (decisor_adr, salvar_rascunho_adr),
        (salvar_rascunho_adr, critico_finops_sre),
        (critico_finops_sre, controlador_critico),
        (
            controlador_critico,
            {
                "aprovado": exibir_adr_markdown,
                "refinar": refinador_adr,
            },
        ),
        (refinador_adr, controlador_refino),
        (
            controlador_refino,
            {
                "continuar": critico_finops_sre,
                "encerrar": exibir_adr_markdown,
            },
        ),
    ],
)

app = App(
    root_agent=root_agent,
    name="app",
)
