"""Sub-agente responsável por avaliar segurança, compliance, lock-in e SPOFs."""

from google.adk.agents import LlmAgent

from app.schemas import AnaliseSeguranca
from app.sub_agents._config import default_generate_config, make_model

analista_seguranca = LlmAgent(
    name="analista_seguranca",
    model=make_model(),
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
    generate_content_config=default_generate_config(thinking_level="low"),
)
