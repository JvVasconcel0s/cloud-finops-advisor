"""Callbacks determinísticos de tratamento de erros de ferramentas MCP."""

from typing import Any

from google.adk.tools import BaseTool, ToolContext


async def handle_finops_tool_error(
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
