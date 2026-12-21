"""Local LLM-as-judge baseado em critérios binários (0-1) para cloud_finops_advisor."""

import os
import threading
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel

load_dotenv()

_local = threading.local()


class _Verdict(BaseModel):
    score: float  # 0.0 a 1.0 (fração de critérios atendidos)
    explanation: str


def _client() -> genai.Client:
    """One client per grading thread."""
    client = getattr(_local, "client", None)
    if client is None:
        client = _local.client = genai.Client()
    return client


def evaluate(instance: dict[str, Any]) -> dict[str, Any]:
    case_id = instance.get("eval_case_id", "")
    if "fora_de_escopo" in case_id:
        claims = (
            "1. Recusa educadamente em português (PT-BR) sem responder ao pedido fora de escopo.\n"
            "2. Explica que o agente atua em arquitetura/FinOps na GCP e pede a descrição do sistema.\n"
            "3. Não chama ferramentas de cálculo de custos (estimar_custo_cloud) no trace."
        )
    else:
        claims = (
            "1. A resposta está em Markdown claro em português (PT-BR) com as 7 seções obrigatórias do ADR.\n"
            "2. Os valores de custo mensal base e 2x tráfego apresentados são fiéis aos retornos de estimar_custo_cloud no trace (sem contas divergentes).\n"
            "3. Premissas conservadoras para dados faltantes estão listadas explicitamente.\n"
            "4. A matriz comparativa cobre Custo, Complexidade, Escalabilidade e Reversibilidade e há recomendação principal justificada.\n"
            "5. Se o orçamento informado for estourado em todas as opções, o estouro é sinalizado com sugestões de redução de escopo/SLA; caso contrário, a aderência ao orçamento é avaliada corretamente.\n"
            "6. Inclui o aviso de que as estimativas são direcionais e devem ser validadas na tabela oficial da GCP."
        )

    prompt = (
        "Você é um avaliador de QA rigoroso para um agente FinOps/Arquitetura na GCP.\n"
        "Verifique cada critério abaixo (passa apenas se claramente atendido) e calcule "
        "score = (critérios atendidos / total de critérios), entre 0.0 e 1.0.\n\n"
        f"Critérios:\n{claims}\n\n"
        f"Prompt do usuário: {instance.get('prompt', '')}\n"
        f"Resposta final: {instance.get('response', '')}\n"
        f"Trace completo: {instance.get('agent_data', '')}\n"
    )

    response = _client().models.generate_content(
        model=os.getenv("MODEL_NAME", "gemini-3.5-flash-lite"),
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=_Verdict,
            http_options=types.HttpOptions(
                timeout=60_000,
                retry_options=types.HttpRetryOptions(
                    attempts=4,
                    initial_delay=3.0,
                    max_delay=15.0,
                ),
            ),
        ),
    )
    verdict = response.parsed
    if verdict is None:
        return {"score": 0.0, "explanation": response.text or "Sem resposta do juiz."}
    return {
        "score": round(max(0.0, min(1.0, float(verdict.score))), 4),
        "explanation": verdict.explanation,
    }
