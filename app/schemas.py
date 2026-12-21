"""Modelos Pydantic e utilitários determinísticos do fluxo cloud_finops_advisor."""

from typing import Literal

from pydantic import BaseModel, Field

from app.tools import DISCLAIMER_DIRECIONAL

ModeloComputacao = Literal["cloud_run", "gke_autopilot", "compute_engine"]
MAX_ITERACOES_REVISAO = 2


class RequisitosEstruturados(BaseModel):
    """Requisitos normalizados extraídos do pedido do usuário."""

    escopo_valido: bool = Field(
        description=(
            "True se o pedido envolver arquitetura de software, escolha de infraestrutura "
            "ou análise FinOps na GCP; False se for totalmente fora de escopo."
        )
    )
    motivo_fora_de_escopo: str = Field(
        default="",
        description="Motivo objetivo caso escopo_valido seja False; vazio caso contrário.",
    )
    resumo_sistema: str = Field(
        default="",
        description="Resumo claro do sistema e de todos os módulos/componentes descritos.",
    )
    stack: str = Field(
        default="Não especificada (assumida API HTTP conteinerizada + banco relacional)",
        description="Stack tecnológica informada ou assumida conservadoramente.",
    )
    usuarios_estimados: str = Field(
        default="Não informado (assumido porte inicial moderado)",
        description="Volume estimado de usuários ou padrão de uso.",
    )
    requests_mes: int = Field(
        default=1_000_000,
        ge=0,
        description="Quantidade total estimada de requisições HTTP por mês.",
    )
    vcpu_horas_mes: float = Field(
        default=730.0,
        ge=0.0,
        description="Total estimado de vCPU-horas consumidas no mês.",
    )
    gb_egress_mes: float = Field(
        default=100.0,
        ge=0.0,
        description="Volume estimado de egress de rede em GB por mês.",
    )
    gb_storage_mes: float = Field(
        default=50.0,
        ge=0.0,
        description="Armazenamento total estimado em GB por mês.",
    )
    banco_dados_fixo_usd: float = Field(
        default=50.0,
        ge=0.0,
        description="Custo mensal fixo estimado do banco de dados gerenciado em USD.",
    )
    sla_alvo: str = Field(
        default="99,9%",
        description="SLA alvo informado ou assumido conservadoramente.",
    )
    orcamento_mensal_usd: float | None = Field(
        default=None,
        ge=0.0,
        description="Orçamento mensal máximo em USD, ou null se não informado.",
    )
    compliance: list[str] = Field(
        default_factory=lambda: ["Nenhum requisito regulatório específico informado"],
        description="Requisitos de compliance, privacidade ou segurança informados.",
    )
    premissas_assumidas: list[str] = Field(
        default_factory=list,
        description=(
            "Lista explícita de cada premissa conservadora assumida quando algum dado "
            "crítico não foi informado pelo usuário."
        ),
    )


class TopologiaProposta(BaseModel):
    """Proposta arquitetural de uma topologia GCP."""

    modelo: ModeloComputacao = Field(
        description="Topologia GCP: cloud_run, gke_autopilot ou compute_engine."
    )
    nome_exibicao: str = Field(
        description="Nome legível da topologia (ex.: Cloud Run + Cloud SQL)."
    )
    componentes_gcp: list[str] = Field(
        description="Serviços GCP envolvidos (ex.: Cloud Run, Cloud SQL, Cloud CDN, VPC Connector)."
    )
    complexidade_operacional: Literal["baixa", "media", "alta"] = Field(
        description="Nível de complexidade operacional para o time."
    )
    escalabilidade: str = Field(
        description="Comportamento de escala (cold start, scale-to-zero, picos 2x)."
    )
    reversibilidade: str = Field(
        description="Facilidade de migrar ou reverter a decisão (ex.: contêiner OCI)."
    )
    pros: list[str] = Field(description="Principais vantagens arquiteturais.")
    contras: list[str] = Field(description="Principais limitações ou trade-offs.")


class AnaliseArquitetura(BaseModel):
    """Saída estruturada do agente arquiteto_gcp."""

    topologias: list[TopologiaProposta] = Field(
        description="Lista com 2 a 3 topologias viáveis na GCP (incluindo Cloud Run, GKE Autopilot e Compute Engine)."
    )
    recomendacao_tecnica_inicial: ModeloComputacao = Field(
        description="Topologia tecnicamente preferida sob a ótica de arquitetura e operação."
    )
    justificativa_arquitetural: str = Field(
        description="Síntese técnica comparando complexidade operacional e adequação à stack."
    )


class EstimativaTopologia(BaseModel):
    """Resultado de custo retornado por estimar_custo_cloud para uma topologia."""

    modelo: ModeloComputacao = Field(
        description="Identificador da topologia: cloud_run, gke_autopilot ou compute_engine."
    )
    custo_base_fixa_usd: float = Field(ge=0.0)
    custo_requisicoes_usd: float = Field(ge=0.0)
    custo_computacao_vcpu_usd: float = Field(ge=0.0)
    custo_egress_rede_usd: float = Field(ge=0.0)
    custo_storage_usd: float = Field(ge=0.0)
    custo_banco_dados_usd: float = Field(ge=0.0)
    total_mensal_base_usd: float = Field(ge=0.0)
    total_mensal_2x_trafego_usd: float = Field(ge=0.0)
    cabe_no_orcamento: bool | None = Field(
        default=None,
        description="True/False se orcamento_mensal_usd foi informado; null caso contrário.",
    )
    observacoes_finops: str = Field(
        default="",
        description="Observações sobre drivers de custo, elasticidade e impacto em 2x tráfego.",
    )


class AnaliseFinOps(BaseModel):
    """Consolidação FinOps das 3 topologias GCP (base vs 2x tráfego)."""

    estimativas: list[EstimativaTopologia] = Field(
        description="Estimativas obtidas via estimar_custo_cloud para cloud_run, gke_autopilot e compute_engine."
    )
    todas_opcoes_estouram_orcamento: bool = Field(
        default=False,
        description="True se houver orçamento informado e todas as topologias o ultrapassarem no cenário base.",
    )
    sugestoes_otimizacao_orcamento: list[str] = Field(
        default_factory=list,
        description="Ações práticas para otimizar custos ou ajustar escopo/SLA caso o orçamento esteja apertado.",
    )
    observacoes_referencias_mcp: str = Field(
        default="Consulta ao catálogo local MCP não realizada.",
        description=(
            "Resumo dos limites de Free Tier e referências FinOps retornados pela "
            "ferramenta MCP consultar_free_tier_gcp (catálogo local sem custo externo)."
        ),
    )
    disclaimer_direcional: str = Field(
        default=DISCLAIMER_DIRECIONAL,
        description="Aviso obrigatório de que as tarifas são estimativas direcionais.",
    )


class RiscoSeguranca(BaseModel):
    """Item estruturado de risco avaliado pelo analista_seguranca."""

    categoria: Literal[
        "IAM",
        "Exposicao_Rede",
        "Backup_DR",
        "Vendor_Lock_In",
        "SPOF",
        "Compliance",
    ] = Field(description="Categoria do risco avaliado.")
    severidade: Literal["baixa", "media", "alta", "critica"] = Field(
        description="Severidade do risco."
    )
    descricao: str = Field(description="Descrição objetiva do risco no contexto do sistema.")
    mitigacao_gcp: str = Field(
        description="Controle ou mecanismo concreto na GCP para mitigar o risco."
    )


class AnaliseSeguranca(BaseModel):
    """Saída estruturada do agente analista_seguranca."""

    riscos: list[RiscoSeguranca] = Field(
        description="Riscos cobrindo IAM, exposição de rede, backup/DR, vendor lock-in, SPOFs e compliance."
    )
    pontos_unicos_falha: list[str] = Field(
        description="Pontos únicos de falha identificados frente ao SLA alvo."
    )
    impacto_compliance: str = Field(
        description="Resumo das obrigações regulatórias (ex.: LGPD) e controles exigidos na GCP."
    )
    avaliacao_vendor_lock_in: str = Field(
        description="Comparação do risco de vendor lock-in entre Cloud Run, GKE Autopilot e Compute Engine."
    )


class AdrFinal(BaseModel):
    """ADR consolidado em Markdown PT-BR."""

    titulo: str = Field(description="Título do ADR.")
    topologia_recomendada: ModeloComputacao = Field(
        description="Topologia principal recomendada."
    )
    estouro_orcamento: bool = Field(
        default=False,
        description="True se a recomendação ultrapassar o orçamento mensal informado.",
    )
    adr_markdown: str = Field(
        description="Documento ADR completo formatado em Markdown (PT-BR) com todas as 7 seções obrigatórias."
    )


class AvaliacaoCritico(BaseModel):
    """Validação FinOps/SRE emitida por critico_finops_sre sobre o rascunho de ADR."""

    aprovado: bool = Field(
        description=(
            "True apenas se o ADR cobriu corretamente egress, banco de dados, premissas "
            "de cálculo (base e 2x fiéis à tool), orçamento, segurança/SPOFs e todas as 7 seções."
        )
    )
    checou_egress: bool = Field(
        description="True se o ADR considerou egress no custo base/2x e trade-offs."
    )
    checou_banco_dados: bool = Field(
        description="True se o ADR incluiu custo e arquitetura/HA/backup do banco de dados."
    )
    checou_premissas_calculo: bool = Field(
        description="True se as premissas de cálculo e os números base/2x batem com a análise FinOps."
    )
    checou_orcamento: bool = Field(
        description="True se o ADR confrontou as opções com o orçamento informado (e sinalizou estouro se aplicável)."
    )
    pendencias: list[str] = Field(
        default_factory=list,
        description="Lista objetiva de correções obrigatórias quando aprovado=False; vazia se aprovado=True.",
    )
    resumo_revisao: str = Field(
        description="Síntese curta da revisão FinOps/SRE."
    )


def garantir_disclaimer_adr(adr_markdown: str) -> str:
    """Garante deterministicamente a presença do aviso de estimativa direcional no ADR."""
    texto = adr_markdown.strip()
    marcadores = (
        "estimativa direcional",
        "estimativas direcionais",
        "tarifas de referência",
        "ilustrativ",
    )
    if any(m in texto.lower() for m in marcadores):
        return texto
    return f"{texto}\n\n> **Nota FinOps:** {DISCLAIMER_DIRECIONAL}"
