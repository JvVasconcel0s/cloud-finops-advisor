"""Sub-agente responsável por propor e comparar topologias na GCP."""

from google.adk.agents import LlmAgent

from app.schemas import AnaliseArquitetura
from app.sub_agents._config import default_generate_config, make_model

arquiteto_gcp = LlmAgent(
    name="arquiteto_gcp",
    model=make_model(),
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
    generate_content_config=default_generate_config(thinking_level="low"),
)
