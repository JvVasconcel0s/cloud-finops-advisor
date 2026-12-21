"""Sub-agente responsável por normalizar requisitos e classificar escopo."""

from google.adk.agents import LlmAgent

from app.schemas import RequisitosEstruturados
from app.sub_agents._config import default_generate_config, make_model

normalizador_requisitos = LlmAgent(
    name="normalizador_requisitos",
    model=make_model(),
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
    generate_content_config=default_generate_config(thinking_level="low"),
)
