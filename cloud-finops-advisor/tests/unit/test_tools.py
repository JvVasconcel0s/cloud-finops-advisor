"""Testes unitários das ferramentas FinOps e do catálogo local de Free Tier GCP."""

import math

import pytest

from app.tools import (
    DISCLAIMER_DIRECIONAL,
    consultar_free_tier_gcp,
    estimar_custo_cloud,
)


@pytest.mark.parametrize(
    ("modelo", "base_esperado", "dobro_esperado"),
    [
        ("cloud_run", 70.64, 89.28),
        ("gke_autopilot", 136.45, 147.90),
        ("compute_engine", 88.30, 97.60),
    ],
)
def test_estimar_custo_cloud_modelos_validos(
    modelo: str, base_esperado: float, dobro_esperado: float
) -> None:
    res = estimar_custo_cloud(
        modelo_computacao=modelo,  # type: ignore[arg-type]
        requests_mes=10_000_000,
        vcpu_horas_mes=100.0,
        gb_egress_mes=50.0,
        gb_storage_mes=100.0,
        banco_dados_fixo_usd=50.0,
    )
    assert res["status"] == "success"
    assert res["modelo"] == modelo
    assert res["total_mensal_base_usd"] == base_esperado
    assert res["total_mensal_2x_trafego_usd"] == dobro_esperado
    assert res["nota"] == DISCLAIMER_DIRECIONAL
    assert set(res["breakdown_usd"].keys()) == {
        "base_fixa",
        "requisicoes",
        "computacao_vcpu",
        "egress_rede",
        "storage",
        "banco_dados",
    }


def test_estimar_custo_cloud_valores_zero() -> None:
    res = estimar_custo_cloud(
        modelo_computacao="cloud_run",
        requests_mes=0,
        vcpu_horas_mes=0.0,
        gb_egress_mes=0.0,
        gb_storage_mes=0.0,
    )
    assert res["status"] == "success"
    assert res["total_mensal_base_usd"] == 0.0
    assert res["total_mensal_2x_trafego_usd"] == 0.0


def test_estimar_custo_cloud_modelo_invalido() -> None:
    res = estimar_custo_cloud(
        modelo_computacao="aws_lambda",  # type: ignore[arg-type]
        requests_mes=1_000,
        vcpu_horas_mes=10.0,
        gb_egress_mes=5.0,
        gb_storage_mes=10.0,
    )
    assert res["status"] == "error"
    assert "aws_lambda" in res["message"]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"requests_mes": -1, "vcpu_horas_mes": 10.0, "gb_egress_mes": 5.0, "gb_storage_mes": 10.0},
        {"requests_mes": 100, "vcpu_horas_mes": -0.5, "gb_egress_mes": 5.0, "gb_storage_mes": 10.0},
        {"requests_mes": 100, "vcpu_horas_mes": 10.0, "gb_egress_mes": -1.0, "gb_storage_mes": 10.0},
        {"requests_mes": 100, "vcpu_horas_mes": 10.0, "gb_egress_mes": 5.0, "gb_storage_mes": -2.0},
        {
            "requests_mes": 100,
            "vcpu_horas_mes": 10.0,
            "gb_egress_mes": 5.0,
            "gb_storage_mes": 10.0,
            "banco_dados_fixo_usd": -10.0,
        },
    ],
)
def test_estimar_custo_cloud_valores_negativos(kwargs: dict) -> None:
    res = estimar_custo_cloud(modelo_computacao="cloud_run", **kwargs)
    assert res["status"] == "error"
    assert "maiores ou iguais a zero" in res["message"]


@pytest.mark.parametrize("valor_invalido", [None, "dez", True, math.nan, math.inf])
def test_estimar_custo_cloud_valores_nao_numericos_ou_nao_finitos(
    valor_invalido: object,
) -> None:
    res = estimar_custo_cloud(
        modelo_computacao="cloud_run",
        requests_mes=1_000,
        vcpu_horas_mes=valor_invalido,  # type: ignore[arg-type]
        gb_egress_mes=5.0,
        gb_storage_mes=10.0,
    )
    assert res["status"] == "error"


def test_consultar_free_tier_gcp_todos() -> None:
    res = consultar_free_tier_gcp("todos")
    assert res["status"] == "success"
    assert set(res["referencias"].keys()) >= {
        "cloud_run",
        "gke_autopilot",
        "compute_engine",
        "cloud_storage",
        "egress",
        "cloud_sql",
    }
    assert res["nota"] == DISCLAIMER_DIRECIONAL


@pytest.mark.parametrize(
    ("entrada", "chave_esperada"),
    [
        ("Cloud Run", "cloud_run"),
        ("PostgreSQL", "cloud_sql"),
        ("gke-autopilot", "gke_autopilot"),
        ("rede", "egress"),
        ("GCS", "cloud_storage"),
    ],
)
def test_consultar_free_tier_gcp_aliases(entrada: str, chave_esperada: str) -> None:
    res = consultar_free_tier_gcp(entrada)
    assert res["status"] == "success"
    assert res["chave"] == chave_esperada
    assert "free_tier_mensal" in res


def test_consultar_free_tier_gcp_erros() -> None:
    res_vazio = consultar_free_tier_gcp("   ")
    assert res_vazio["status"] == "error"

    res_inexistente = consultar_free_tier_gcp("aws_s3")
    assert res_inexistente["status"] == "not_found"
    assert "cloud_run" in res_inexistente["servicos_disponiveis"]
