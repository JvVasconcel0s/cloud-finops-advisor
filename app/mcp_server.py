"""Servidor MCP local (stdio, 100% gratuito) expondo ferramentas FinOps da GCP."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Literal

# Garante que o pacote `app` seja resolvido mesmo quando executado diretamente via stdio.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from mcp.server.mcpserver import MCPServer

from app.tools import (
    consultar_free_tier_gcp as _consultar_free_tier_gcp,
    estimar_custo_cloud as _estimar_custo_cloud,
)

mcp = MCPServer(
    name="cloud-finops-mcp",
    instructions=(
        "Servidor MCP local de FinOps para Google Cloud Platform (GCP). "
        "Fornece estimativas direcionais de custo (base e 2x tráfego) e "
        "consulta local de limites de Free Tier e referências GCP."
    ),
)


@mcp.tool()
def estimar_custo_cloud(
    modelo_computacao: Literal["cloud_run", "gke_autopilot", "compute_engine"],
    requests_mes: int,
    vcpu_horas_mes: float,
    gb_egress_mes: float,
    gb_storage_mes: float,
    banco_dados_fixo_usd: float = 0.0,
) -> dict:
    """Calcula uma estimativa direcional mensal de custo em USD na GCP (base e 2x tráfego).

    Use esta ferramenta sempre que precisar comparar custos entre topologias
    de computação e verificar a sensibilidade ao dobrar o tráfego (2x).
    Não faça contas de multiplicação manualmente; passe os parâmetros aqui.
    """
    return _estimar_custo_cloud(
        modelo_computacao=modelo_computacao,
        requests_mes=requests_mes,
        vcpu_horas_mes=vcpu_horas_mes,
        gb_egress_mes=gb_egress_mes,
        gb_storage_mes=gb_storage_mes,
        banco_dados_fixo_usd=banco_dados_fixo_usd,
    )


@mcp.tool()
def consultar_free_tier_gcp(servico: str = "todos") -> dict:
    """Consulta limites de Free Tier e referências direcionais FinOps da GCP no catálogo local.

    Use para verificar limites Always Free de cloud_run, gke_autopilot,
    compute_engine, cloud_storage, egress, cloud_sql ou "todos".
    """
    return _consultar_free_tier_gcp(servico=servico)


if __name__ == "__main__":
    mcp.run(transport="stdio")
