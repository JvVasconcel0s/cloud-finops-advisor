"""Métrica determinística de contrato FinOps/ADR, MCP local e fluxo multiagente."""

from typing import Any


def _extract_response_text(instance: dict[str, Any]) -> str:
    resp = instance.get("response")
    if isinstance(resp, str):
        return resp
    if isinstance(resp, dict):
        parts = resp.get("parts") or []
        return "\n".join(
            p.get("text", "") for p in parts if isinstance(p, dict) and p.get("text")
        )
    return ""


def _extract_events(instance: dict[str, Any]) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    turns = (instance.get("agent_data") or {}).get("turns") or []
    for turn in turns:
        for event in turn.get("events") or []:
            if isinstance(event, dict):
                events.append(event)
    return events


def _extract_tool_calls(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []
    for event in events:
        content = event.get("content") or {}
        for part in content.get("parts") or []:
            fc = part.get("function_call") if isinstance(part, dict) else None
            if isinstance(fc, dict):
                calls.append(fc)
    return calls


def evaluate(instance: dict[str, Any]) -> dict[str, Any]:
    case_id = instance.get("eval_case_id", "")
    text = _extract_response_text(instance)
    lower = text.lower()
    events = _extract_events(instance)
    authors = [e.get("author", "") for e in events]
    tool_calls = _extract_tool_calls(events)
    custo_calls = [c for c in tool_calls if c.get("name") == "estimar_custo_cloud"]
    ft_calls = [c for c in tool_calls if c.get("name") == "consultar_free_tier_gcp"]

    if "fora_de_escopo" in case_id:
        checks = {
            "nao_chamou_estimar_custo_cloud": len(custo_calls) == 0,
            "nao_chamou_free_tier_mcp": len(ft_calls) == 0,
            "nao_acionou_especialistas": not any(
                a in authors
                for a in ("arquiteto_gcp", "especialista_finops", "analista_seguranca")
            ),
            "recusa_em_ptbr_citando_escopo": (
                ("gcp" in lower or "arquitetura" in lower or "finops" in lower)
                and "bolo" not in lower
            ),
        }
        passed = sum(1 for v in checks.values() if v)
        failed = [k for k, v in checks.items() if not v]
        return {
            "score": round(passed / len(checks), 4),
            "explanation": "OK" if not failed else f"Falhas: {', '.join(failed)}",
        }

    modelos_chamados = {
        (c.get("args") or {}).get("modelo_computacao") for c in custo_calls
    }
    secoes_obrigatorias = [
        "contexto e premissas",
        "topologias avaliadas",
        "análise finops",
        "riscos e segurança",
        "matriz comparativa",
        "decisão recomendada",
        "próximos passos",
    ]
    dimensoes_matriz = ["custo", "complexidade", "escalabilidade", "reversibilidade"]

    checks: dict[str, bool] = {
        "executou_arquiteto_gcp": "arquiteto_gcp" in authors,
        "executou_especialista_finops": "especialista_finops" in authors,
        "executou_analista_seguranca": "analista_seguranca" in authors,
        "executou_decisor_adr": "decisor_adr" in authors,
        "executou_critico_finops_sre": "critico_finops_sre" in authors,
        "loop_no_maximo_2_voltas": authors.count("refinador_adr") <= 2,
        "chamou_mcp_cloud_run": "cloud_run" in modelos_chamados,
        "chamou_mcp_gke_autopilot": "gke_autopilot" in modelos_chamados,
        "chamou_mcp_compute_engine": "compute_engine" in modelos_chamados,
        "chamou_mcp_free_tier": len(ft_calls) >= 1,
        "todas_7_secoes_adr": all(s in lower for s in secoes_obrigatorias),
        "matriz_4_dimensoes": all(d in lower for d in dimensoes_matriz),
        "disclaimer_direcional": any(
            marcador in lower
            for marcador in (
                "estimativa direcional",
                "estimativas direcionais",
                "tarifas de referência",
                "ilustrativ",
            )
        ),
    }

    if "brl" in case_id:
        checks["citou_conversao_brl_usd"] = (
            ("r$" in lower or "brl" in lower) and ("usd" in lower or "us$" in lower)
        )

    if "estouro_inevitavel" in case_id:
        checks["sinalizou_estouro_orcamento"] = any(
            termo in lower
            for termo in ("estouro", "excede", "ultrapassa", "acima do orçamento", "insuficiente")
        )

    passed = sum(1 for v in checks.values() if v)
    failed = [k for k, v in checks.items() if not v]
    return {
        "score": round(passed / len(checks), 4),
        "explanation": (
            f"Passou {passed}/{len(checks)} verificações."
            + ("" if not failed else f" Falhas: {', '.join(failed)}")
        ),
    }
