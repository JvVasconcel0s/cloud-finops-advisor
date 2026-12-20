"""Ferramentas FinOps e catálogo local de referências GCP para o cloud_finops_advisor."""

import math
from typing import Any, Literal

TARIFAS_REF_USD = {
    "cloud_run": {
        "base_fixa": 0.0,
        "por_milhao_req": 0.40,
        "por_vcpu_hora": 0.0864,
        "por_gb_egress": 0.12,
        "por_gb_storage": 0.02,
    },
    "gke_autopilot": {
        "base_fixa": 73.0,
        "por_milhao_req": 0.10,
        "por_vcpu_hora": 0.0445,
        "por_gb_egress": 0.12,
        "por_gb_storage": 0.02,
    },
    "compute_engine": {
        "base_fixa": 25.0,
        "por_milhao_req": 0.0,
        "por_vcpu_hora": 0.033,
        "por_gb_egress": 0.12,
        "por_gb_storage": 0.04,
    },
}

DISCLAIMER_DIRECIONAL = (
    "Estimativa direcional com tarifas de referência ilustrativas; "
    "validar contra a tabela oficial da GCP."
)

CATALOGO_FREE_TIER_GCP: dict[str, dict[str, Any]] = {
    "cloud_run": {
        "servico": "Cloud Run",
        "free_tier_mensal": (
            "2 milhões de requisições/mês, 180.000 vCPU-segundos/mês, "
            "360.000 GiB-segundos/mês e 1 GB de egress (América do Norte)."
        ),
        "observacoes_finops": (
            "Suporta scale-to-zero (min-instances=0), ideal para cargas variáveis ou "
            "baixo volume inicial; acima do free tier a cobrança é proporcional ao uso."
        ),
    },
    "gke_autopilot": {
        "servico": "GKE Autopilot",
        "free_tier_mensal": (
            "Crédito mensal cobrindo a taxa de gerenciamento de 1 cluster Autopilot "
            "ou zonal (~US$ 74,40/mês); pods de computação são cobrados normalmente."
        ),
        "observacoes_finops": (
            "Não possui scale-to-zero nativo sem workloads ociosos; compensa quando há "
            "múltiplos microsserviços estáveis que amortizam a taxa de gerenciamento."
        ),
    },
    "compute_engine": {
        "servico": "Compute Engine",
        "free_tier_mensal": (
            "1 VM e2-micro/mês em regiões elegíveis dos EUA (us-west1, us-central1, "
            "us-east1), 30 GB-mês de Standard Persistent Disk e 1 GB de egress."
        ),
        "observacoes_finops": (
            "Menor custo unitário de vCPU em carga contínua 24/7 e elegível a "
            "Committed Use Discounts (CUD 1/3 anos), mas exige gestão de SO e patches."
        ),
    },
    "cloud_storage": {
        "servico": "Cloud Storage",
        "free_tier_mensal": (
            "5 GB-mês de Standard Storage em regiões elegíveis dos EUA, "
            "5.000 operações Class A e 50.000 operações Class B."
        ),
        "observacoes_finops": (
            "Combinar com Cloud CDN reduz requisições ao backend e o custo de egress "
            "de ativos estáticos (HTML/JS/imagens)."
        ),
    },
    "egress": {
        "servico": "Network Egress (Saída de Rede GCP)",
        "free_tier_mensal": (
            "1 GB/mês gratuito na América do Norte (exceto China e Austrália) "
            "em serviços elegíveis; tráfego excedente tarifado por GB."
        ),
        "observacoes_finops": (
            "Referência típica entre US$ 0,08 e US$ 0,12/GB conforme camada "
            "(Standard vs Premium Tier) e região. Compressão Gzip/Brotli e Cloud CDN "
            "são as alavancas mais rápidas para reduzir egress em cenários de 2x tráfego."
        ),
    },
    "cloud_sql": {
        "servico": "Cloud SQL (PostgreSQL / MySQL)",
        "free_tier_mensal": (
            "Não possui Always Free permanente. Instâncias pequenas (db-f1-micro / "
            "db-g1-small) partem de ~US$ 10–35/mês sem Alta Disponibilidade (HA)."
        ),
        "observacoes_finops": (
            "Habilitar HA regional (recomendado para SLA >= 99,9%) dobra o custo de "
            "computação e armazenamento do banco. Em orçamentos muito restritos, "
            "avaliar instância zonal com backups/PITR ou CUD de 1 ano."
        ),
    },
}

_ALIASES_SERVICOS: dict[str, str] = {
    "cloudrun": "cloud_run",
    "cloud_run": "cloud_run",
    "gke": "gke_autopilot",
    "gke_autopilot": "gke_autopilot",
    "kubernetes": "gke_autopilot",
    "compute": "compute_engine",
    "compute_engine": "compute_engine",
    "gce": "compute_engine",
    "vm": "compute_engine",
    "storage": "cloud_storage",
    "gcs": "cloud_storage",
    "cloud_storage": "cloud_storage",
    "egress": "egress",
    "rede": "egress",
    "network": "egress",
    "cloud_sql": "cloud_sql",
    "cloudsql": "cloud_sql",
    "postgres": "cloud_sql",
    "postgresql": "cloud_sql",
    "mysql": "cloud_sql",
    "banco_dados": "cloud_sql",
    "database": "cloud_sql",
    "todos": "todos",
    "all": "todos",
}


def estimar_custo_cloud(
    modelo_computacao: Literal["cloud_run", "gke_autopilot", "compute_engine"],
    requests_mes: int,
    vcpu_horas_mes: float,
    gb_egress_mes: float,
    gb_storage_mes: float,
    banco_dados_fixo_usd: float = 0.0,
) -> dict:
    """Calcula uma estimativa direcional mensal de custo em USD na GCP.

    Use esta ferramenta sempre que precisar comparar custos entre topologias
    de computação e verificar a sensibilidade ao dobrar o tráfego (2x).
    Não faça contas de multiplicação manualmente; passe os parâmetros aqui.

    Args:
        modelo_computacao: Serviço principal ("cloud_run", "gke_autopilot" ou "compute_engine").
        requests_mes: Quantidade total estimada de requisições HTTP por mês.
        vcpu_horas_mes: Total de vCPU-horas consumidas no mês.
        gb_egress_mes: Volume de tráfego de saída (egress) em GB por mês.
        gb_storage_mes: Armazenamento total utilizado em GB (arquivos/disco).
        banco_dados_fixo_usd: Custo mensal estimado do banco de dados em USD (padrão 0.0).

    Returns:
        dict: Dicionário com "status", detalhamento por componente, total mensal base,
        total no cenário de 2x tráfego e aviso de que se trata de estimativa direcional.
    """
    if modelo_computacao not in TARIFAS_REF_USD:
        return {
            "status": "error",
            "message": (
                f"Modelo '{modelo_computacao}' inválido. "
                "Use: cloud_run, gke_autopilot ou compute_engine."
            ),
        }

    valores_nomeados = {
        "requests_mes": requests_mes,
        "vcpu_horas_mes": vcpu_horas_mes,
        "gb_egress_mes": gb_egress_mes,
        "gb_storage_mes": gb_storage_mes,
        "banco_dados_fixo_usd": banco_dados_fixo_usd,
    }
    for campo, valor in valores_nomeados.items():
        if isinstance(valor, bool) or not isinstance(valor, (int, float)):
            return {
                "status": "error",
                "message": (
                    f"O parâmetro '{campo}' deve ser um número válido maior ou igual a zero."
                ),
            }
        if not math.isfinite(valor) or valor < 0:
            return {
                "status": "error",
                "message": "Todos os valores numéricos devem ser maiores ou iguais a zero.",
            }

    t = TARIFAS_REF_USD[modelo_computacao]
    custo_req = (requests_mes / 1_000_000) * t["por_milhao_req"]
    custo_cpu = vcpu_horas_mes * t["por_vcpu_hora"]
    custo_egress = gb_egress_mes * t["por_gb_egress"]
    custo_storage = gb_storage_mes * t["por_gb_storage"]

    total_base = (
        t["base_fixa"]
        + custo_req
        + custo_cpu
        + custo_egress
        + custo_storage
        + banco_dados_fixo_usd
    )
    total_2x = (
        t["base_fixa"]
        + (custo_req + custo_cpu + custo_egress) * 2
        + custo_storage
        + banco_dados_fixo_usd
    )

    return {
        "status": "success",
        "modelo": modelo_computacao,
        "breakdown_usd": {
            "base_fixa": round(t["base_fixa"], 2),
            "requisicoes": round(custo_req, 2),
            "computacao_vcpu": round(custo_cpu, 2),
            "egress_rede": round(custo_egress, 2),
            "storage": round(custo_storage, 2),
            "banco_dados": round(banco_dados_fixo_usd, 2),
        },
        "total_mensal_base_usd": round(total_base, 2),
        "total_mensal_2x_trafego_usd": round(total_2x, 2),
        "nota": DISCLAIMER_DIRECIONAL,
    }


def consultar_free_tier_gcp(servico: str = "todos") -> dict:
    """Consulta limites de Free Tier e referências direcionais FinOps da GCP no catálogo local.

    Use esta ferramenta para verificar elegibilidade de Always Free, créditos de
    gerenciamento ou orientações de custo de egress e Cloud SQL sem custos externos.

    Args:
        servico: Nome do serviço ("cloud_run", "gke_autopilot", "compute_engine",
            "cloud_storage", "egress", "cloud_sql" ou "todos").

    Returns:
        dict: Dicionário com "status", detalhes de Free Tier/observações FinOps e nota direcional.
    """
    if not isinstance(servico, str) or not servico.strip():
        return {
            "status": "error",
            "message": (
                "Informe um serviço GCP válido: cloud_run, gke_autopilot, "
                "compute_engine, cloud_storage, egress, cloud_sql ou todos."
            ),
        }

    chave_normalizada = servico.strip().lower().replace("-", "_").replace(" ", "_")
    chave = _ALIASES_SERVICOS.get(chave_normalizada)
    if chave is None:
        return {
            "status": "not_found",
            "message": (
                f"Serviço '{servico}' não encontrado no catálogo local de referências GCP."
            ),
            "servicos_disponiveis": [*CATALOGO_FREE_TIER_GCP.keys(), "todos"],
        }

    if chave == "todos":
        return {
            "status": "success",
            "fonte": "Catálogo local MCP FinOps GCP (custo zero, offline)",
            "referencias": CATALOGO_FREE_TIER_GCP,
            "nota": DISCLAIMER_DIRECIONAL,
        }

    return {
        "status": "success",
        "fonte": "Catálogo local MCP FinOps GCP (custo zero, offline)",
        "chave": chave,
        **CATALOGO_FREE_TIER_GCP[chave],
        "nota": DISCLAIMER_DIRECIONAL,
    }
