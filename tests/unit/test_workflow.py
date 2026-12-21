"""Testes unitários determinísticos da orquestração Workflow (Fase 2 + MCP local)."""

import json
from types import SimpleNamespace

import pytest
from google.adk.agents.context import Context
from google.adk.apps import App
from google.adk.runners import InMemoryRunner
from google.adk.tools.mcp_tool import McpToolset
from google.adk.workflow import START, JoinNode, Workflow, node
from google.genai import types

from app.agent import app as prod_app
from app.agent import root_agent
from app.nodes import (
    MENSAGEM_FORA_DE_ESCOPO,
    controlador_critico,
    controlador_refino,
    exibir_adr_markdown,
    handle_finops_tool_error,
    recusar_fora_de_escopo,
    roteador_escopo,
    salvar_analises_especialistas,
    salvar_rascunho_adr,
)
from app.sub_agents import (
    analista_seguranca,
    arquiteto_gcp,
    critico_finops_sre,
    decisor_adr,
    especialista_finops,
    refinador_adr,
)
from app.sub_agents.especialista_finops import (
    MCP_SERVER_PATH,
    create_finops_mcp_toolset,
)
from app.schemas import (
    MAX_ITERACOES_REVISAO,
    AdrFinal,
    AvaliacaoCritico,
    RequisitosEstruturados,
    garantir_disclaimer_adr,
)
from app.tools import DISCLAIMER_DIRECIONAL


def test_configuracao_estrutural_agentes_e_mcp() -> None:
    assert root_agent.name == "cloud_finops_advisor"
    assert prod_app.name == "app"
    assert MAX_ITERACOES_REVISAO == 2
    assert MCP_SERVER_PATH.is_absolute()
    assert MCP_SERVER_PATH.exists()

    assert arquiteto_gcp.name == "arquiteto_gcp"
    assert especialista_finops.name == "especialista_finops"
    assert analista_seguranca.name == "analista_seguranca"
    assert decisor_adr.name == "decisor_adr"
    assert critico_finops_sre.name == "critico_finops_sre"
    assert refinador_adr.name == "refinador_adr"
    # especialista_finops usa McpToolset local (sem google_search)
    assert any(isinstance(t, McpToolset) for t in especialista_finops.tools)


@pytest.mark.asyncio
async def test_mcp_toolset_discovery_and_execution() -> None:
    toolset = create_finops_mcp_toolset()
    try:
        tools = await toolset.get_tools()
        by_name = {t.name: t for t in tools}
        assert set(by_name.keys()) == {"estimar_custo_cloud", "consultar_free_tier_gcp"}

        res_custo = await by_name["estimar_custo_cloud"].run_async(
            args={
                "modelo_computacao": "cloud_run",
                "requests_mes": 10_000_000,
                "vcpu_horas_mes": 100.0,
                "gb_egress_mes": 50.0,
                "gb_storage_mes": 100.0,
                "banco_dados_fixo_usd": 50.0,
            },
            tool_context=None,  # type: ignore[arg-type]
        )
        assert res_custo["isError"] is False
        payload_custo = json.loads(res_custo["content"][0]["text"])
        assert payload_custo["status"] == "success"
        assert payload_custo["total_mensal_base_usd"] == 70.64
        assert payload_custo["total_mensal_2x_trafego_usd"] == 89.28

        res_ft = await by_name["consultar_free_tier_gcp"].run_async(
            args={"servico": "cloud_run"},
            tool_context=None,  # type: ignore[arg-type]
        )
        assert res_ft["isError"] is False
        payload_ft = json.loads(res_ft["content"][0]["text"])
        assert payload_ft["status"] == "success"
        assert payload_ft["chave"] == "cloud_run"
    finally:
        await toolset.close()


def test_garantir_disclaimer_adr() -> None:
    sem_disclaimer = "# ADR: API SaaS\n\nConteúdo sem nota."
    com_disclaimer = garantir_disclaimer_adr(sem_disclaimer)
    assert DISCLAIMER_DIRECIONAL in com_disclaimer

    apenas_calculadora = (
        "# ADR: API SaaS\n\n"
        "## 7. Próximos Passos\n"
        "1. Validar na Calculadora Oficial da GCP."
    )
    com_nota_reforcada = garantir_disclaimer_adr(apenas_calculadora)
    assert DISCLAIMER_DIRECIONAL in com_nota_reforcada

    ja_com_disclaimer = f"# ADR: API SaaS\n\n{DISCLAIMER_DIRECIONAL}"
    assert garantir_disclaimer_adr(ja_com_disclaimer) == ja_com_disclaimer


@pytest.mark.asyncio
async def test_workflow_roteamento_fora_de_escopo() -> None:
    chamou_ramo_valido = False

    @node(name="fake_normalizador_invalido")
    def fake_normalizador(node_input: object) -> dict:
        return RequisitosEstruturados(
            escopo_valido=False,
            motivo_fora_de_escopo="Pedido sobre receita culinária.",
        ).model_dump()

    @node(name="fake_ramo_valido")
    def fake_ramo_valido(node_input: dict) -> str:
        nonlocal chamou_ramo_valido
        chamou_ramo_valido = True
        return "não deveria executar"

    wf = Workflow(
        name="test_out_of_scope",
        edges=[
            (START, fake_normalizador),
            (fake_normalizador, roteador_escopo),
            (
                roteador_escopo,
                {
                    "fora_de_escopo": recusar_fora_de_escopo,
                    "valido": fake_ramo_valido,
                },
            ),
        ],
    )
    runner = InMemoryRunner(app=App(name="app", root_agent=wf))
    session = await runner.session_service.create_session(app_name="app", user_id="u1")

    events = [
        ev
        async for ev in runner.run_async(
            user_id="u1",
            session_id=session.id,
            new_message=types.Content(
                role="user", parts=[types.Part.from_text(text="Receita de bolo")]
            ),
        )
    ]

    assert not chamou_ramo_valido
    mensagens = [
        part.text
        for ev in events
        if ev.content and ev.content.parts
        for part in ev.content.parts
        if part.text
    ]
    assert MENSAGEM_FORA_DE_ESCOPO in mensagens

    updated_session = await runner.session_service.get_session(
        app_name="app", user_id="u1", session_id=session.id
    )
    assert updated_session is not None
    assert updated_session.state["requisitos"]["escopo_valido"] is False


def _build_deterministic_phase2_workflow(aprovacoes_critico: list[bool]):
    """Constrói uma cópia determinística do grafo Fase 2 para testar paralelo + loop."""
    contadores = {"critico": 0, "refinador": 0}

    @node(name="fake_normalizador")
    def fake_normalizador(node_input: object) -> dict:
        return RequisitosEstruturados(
            escopo_valido=True,
            resumo_sistema="API FastAPI + PostgreSQL",
            stack="Python FastAPI, PostgreSQL",
            requests_mes=5_000_000,
            orcamento_mensal_usd=250.0,
            premissas_assumidas=["vCPU estimada conservadoramente em 730h/mês"],
        ).model_dump()

    @node(name="arquiteto_gcp")
    def fake_arquiteto(node_input: dict) -> dict:
        return {"topologias": ["cloud_run", "gke_autopilot", "compute_engine"]}

    @node(name="especialista_finops")
    def fake_finops(node_input: dict) -> dict:
        return {"total_cloud_run": 120.0}

    @node(name="analista_seguranca")
    def fake_seguranca(node_input: dict) -> dict:
        return {"riscos": ["IAM", "SPOF"]}

    join = JoinNode(name="test_join")

    @node(name="fake_decisor")
    def fake_decisor(node_input: dict) -> dict:
        assert set(node_input.keys()) == {
            "arquiteto_gcp",
            "especialista_finops",
            "analista_seguranca",
        }
        return AdrFinal(
            titulo="ADR v0",
            topologia_recomendada="cloud_run",
            estouro_orcamento=False,
            adr_markdown="# ADR v0\n\nRascunho inicial.",
        ).model_dump()

    @node(name="fake_critico")
    def fake_critico(node_input: dict) -> dict:
        idx = contadores["critico"]
        contadores["critico"] += 1
        aprovado = aprovacoes_critico[min(idx, len(aprovacoes_critico) - 1)]
        return AvaliacaoCritico(
            aprovado=aprovado,
            checou_egress=aprovado,
            checou_banco_dados=True,
            checou_premissas_calculo=True,
            checou_orcamento=True,
            pendencias=[] if aprovado else [f"Detalhar egress (volta {idx + 1})"],
            resumo_revisao="Aprovado" if aprovado else "Precisa ajustar egress",
        ).model_dump()

    @node(name="fake_refinador")
    def fake_refinador(ctx: Context, node_input: dict) -> dict:
        contadores["refinador"] += 1
        v = contadores["refinador"]
        return AdrFinal(
            titulo=f"ADR v{v}",
            topologia_recomendada="cloud_run",
            estouro_orcamento=False,
            adr_markdown=f"# ADR v{v}\n\nVersão refinada #{v} com egress detalhado.",
        ).model_dump()

    wf = Workflow(
        name="test_phase2_wf",
        edges=[
            (START, fake_normalizador),
            (fake_normalizador, roteador_escopo),
            (
                roteador_escopo,
                {
                    "fora_de_escopo": recusar_fora_de_escopo,
                    "valido": (fake_arquiteto, fake_finops, fake_seguranca),
                },
            ),
            ((fake_arquiteto, fake_finops, fake_seguranca), join),
            (join, salvar_analises_especialistas),
            (salvar_analises_especialistas, fake_decisor),
            (fake_decisor, salvar_rascunho_adr),
            (salvar_rascunho_adr, fake_critico),
            (fake_critico, controlador_critico),
            (
                controlador_critico,
                {
                    "aprovado": exibir_adr_markdown,
                    "refinar": fake_refinador,
                },
            ),
            (fake_refinador, controlador_refino),
            (
                controlador_refino,
                {
                    "continuar": fake_critico,
                    "encerrar": exibir_adr_markdown,
                },
            ),
        ],
    )
    return wf, contadores


@pytest.mark.asyncio
async def test_workflow_fase2_aprovado_primeira_volta() -> None:
    wf, contadores = _build_deterministic_phase2_workflow([True])
    runner = InMemoryRunner(app=App(name="app", root_agent=wf))
    session = await runner.session_service.create_session(app_name="app", user_id="u1")

    events = [
        ev
        async for ev in runner.run_async(
            user_id="u1",
            session_id=session.id,
            new_message=types.Content(
                role="user", parts=[types.Part.from_text(text="API FastAPI")]
            ),
        )
    ]

    assert contadores == {"critico": 1, "refinador": 0}
    model_texts = [
        part.text
        for ev in events
        if ev.content and ev.content.role == "model" and ev.content.parts
        for part in ev.content.parts
        if part.text
    ]
    assert len(model_texts) == 1
    assert "# ADR v0" in model_texts[0]
    assert DISCLAIMER_DIRECIONAL in model_texts[0]

    s = await runner.session_service.get_session(
        app_name="app", user_id="u1", session_id=session.id
    )
    assert s is not None
    assert s.state["analise_arquitetura"] == {
        "topologias": ["cloud_run", "gke_autopilot", "compute_engine"]
    }
    assert s.state["analise_finops"] == {"total_cloud_run": 120.0}
    assert s.state["analise_seguranca"] == {"riscos": ["IAM", "SPOF"]}
    assert s.state["iteracao_revisao"] == 0


@pytest.mark.asyncio
async def test_workflow_fase2_aprovado_segunda_volta() -> None:
    wf, contadores = _build_deterministic_phase2_workflow([False, True])
    runner = InMemoryRunner(app=App(name="app", root_agent=wf))
    session = await runner.session_service.create_session(app_name="app", user_id="u1")

    events = [
        ev
        async for ev in runner.run_async(
            user_id="u1",
            session_id=session.id,
            new_message=types.Content(
                role="user", parts=[types.Part.from_text(text="API FastAPI")]
            ),
        )
    ]

    assert contadores == {"critico": 2, "refinador": 1}
    model_texts = [
        part.text
        for ev in events
        if ev.content and ev.content.role == "model" and ev.content.parts
        for part in ev.content.parts
        if part.text
    ]
    assert len(model_texts) == 1
    assert "# ADR v1" in model_texts[0]
    assert DISCLAIMER_DIRECIONAL in model_texts[0]


@pytest.mark.asyncio
async def test_workflow_fase2_limite_rigido_duas_voltas() -> None:
    wf, contadores = _build_deterministic_phase2_workflow([False, False, False])
    runner = InMemoryRunner(app=App(name="app", root_agent=wf))
    session = await runner.session_service.create_session(app_name="app", user_id="u1")

    events = [
        ev
        async for ev in runner.run_async(
            user_id="u1",
            session_id=session.id,
            new_message=types.Content(
                role="user", parts=[types.Part.from_text(text="API FastAPI")]
            ),
        )
    ]

    assert contadores == {"critico": 2, "refinador": 2}
    model_texts = [
        part.text
        for ev in events
        if ev.content and ev.content.role == "model" and ev.content.parts
        for part in ev.content.parts
        if part.text
    ]
    assert len(model_texts) == 1
    assert "# ADR v2" in model_texts[0]
    assert DISCLAIMER_DIRECIONAL in model_texts[0]


@pytest.mark.asyncio
async def test_handle_finops_tool_error_fallback() -> None:
    fake_ft_tool = SimpleNamespace(name="consultar_free_tier_gcp")
    res_ft = await handle_finops_tool_error(
        fake_ft_tool,  # type: ignore[arg-type]
        {},
        None,  # type: ignore[arg-type]
        RuntimeError("stdio closed"),
    )
    assert res_ft["status"] == "unavailable"
    assert "estimar_custo_cloud" in res_ft["message"]

    fake_other_tool = SimpleNamespace(name="estimar_custo_cloud")
    res_other = await handle_finops_tool_error(
        fake_other_tool,  # type: ignore[arg-type]
        {},
        None,  # type: ignore[arg-type]
        ValueError("bad arg"),
    )
    assert res_other["status"] == "error"
    assert "estimar_custo_cloud" in res_other["message"]
