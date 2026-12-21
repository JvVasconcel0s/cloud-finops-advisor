# ruff: noqa
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Ponto de entrada do grafo ADK 2.x (Workflow) do cloud_finops_advisor."""

from google.adk.apps import App
from google.adk.workflow import START, Workflow

from app.nodes import (
    consolidar_especialistas,
    controlador_critico,
    controlador_refino,
    exibir_adr_markdown,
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
    normalizador_requisitos,
    refinador_adr,
)

root_agent = Workflow(
    # Keep in sync with create_params.root_agent_name in agents-cli-manifest.yaml:
    # telemetry reports this name as gen_ai.agent.name, and agents-cli reports the
    # manifest's value. Renaming the agent only here makes the two disagree, and
    # anything selecting traces by name stops finding this agent's.
    name="cloud_finops_advisor",
    description=(
        "Agente multiagente que recebe a descrição de um sistema e gera um ADR completo "
        "em Markdown com análise paralela (Arquitetura, FinOps via MCP local e Segurança) "
        "e loop de revisão FinOps/SRE na GCP."
    ),
    edges=[
        (START, normalizador_requisitos),
        (normalizador_requisitos, roteador_escopo),
        (
            roteador_escopo,
            {
                "fora_de_escopo": recusar_fora_de_escopo,
                "valido": (arquiteto_gcp, especialista_finops, analista_seguranca),
            },
        ),
        (
            (arquiteto_gcp, especialista_finops, analista_seguranca),
            consolidar_especialistas,
        ),
        (consolidar_especialistas, salvar_analises_especialistas),
        (salvar_analises_especialistas, decisor_adr),
        (decisor_adr, salvar_rascunho_adr),
        (salvar_rascunho_adr, critico_finops_sre),
        (critico_finops_sre, controlador_critico),
        (
            controlador_critico,
            {
                "aprovado": exibir_adr_markdown,
                "refinar": refinador_adr,
            },
        ),
        (refinador_adr, controlador_refino),
        (
            controlador_refino,
            {
                "continuar": critico_finops_sre,
                "encerrar": exibir_adr_markdown,
            },
        ),
    ],
)

app = App(
    root_agent=root_agent,
    name="app",
)
