# ☁️ Cloud FinOps Advisor - Multi-Agent System

Este é um projeto de **sistema multi-agente** desenvolvido com o **Agent Development Kit (ADK) da Google**, com o objetivo de analisar requisitos de sistemas em nuvem, estimar custos e gerar **Architecture Decision Records (ADRs)** completos com foco em **Arquitetura**, **FinOps** e **Segurança** na **Google Cloud Platform (GCP)**.

---

## 📂 Estrutura de Pastas

```text
cloud-finops-agent/
├── cloud-finops-advisor/
│   ├── app/
│   │   ├── app_utils/
│   │   │   ├── a2a.py
│   │   │   └── services.py
│   │   ├── agent.py
│   │   ├── fast_api_app.py
│   │   ├── mcp_server.py
│   │   ├── schemas.py
│   │   └── tools.py
│   ├── tests/
│   │   ├── unit/
│   │   │   ├── test_tools.py
│   │   │   └── test_workflow.py
│   │   ├── integration/
│   │   │   ├── test_agent.py
│   │   │   └── test_server_e2e.py
│   │   └── eval/
│   │       ├── datasets/
│   │       ├── eval_config.yaml
│   │       ├── finops_checks.py
│   │       ├── response_quality.py
│   │       └── run_local_eval.py
│   ├── agents-cli-manifest.yaml
│   ├── Dockerfile
│   ├── pyproject.toml
│   └── .env.example
└── README.md
```

---

## 🧠 Arquitetura dos Agentes

O sistema possui um **Agente Raiz (Root Agent / Workflow)** chamado `cloud_finops_advisor`, orquestrado em grafo (**ADK 2.x Workflow**), que coordena **7 agentes especializados** com execução paralela (`JoinNode`), roteamento determinístico de escopo e loop de revisão (máximo de 2 iterações):

- **Descrição:** Orquestrador principal que transforma a descrição de um sistema em um ADR executivo em Markdown (PT-BR), comparando topologias GCP (`Cloud Run`, `GKE Autopilot` e `Compute Engine`) em cenários de tráfego base e 2x.
- **Agentes coordenados:**
  - `normalizador_requisitos`
  - `arquiteto_gcp` *(execução paralela)*
  - `especialista_finops` *(execução paralela)*
  - `analista_seguranca` *(execução paralela)*
  - `decisor_adr`
  - `critico_finops_sre` *(loop de revisão)*
  - `refinador_adr` *(loop de revisão)*

---

### 📋 Agente: `normalizador_requisitos`

- **Responsável por:** Extrair e normalizar os requisitos do pedido do usuário (**stack**, **volume de requisições**, **egress**, **storage**, **SLA**, **compliance** e **orçamento**), registrar premissas conservadoras quando faltarem dados e validar se a solicitação está dentro do escopo de arquitetura e FinOps na GCP.

---

### 🏗️ Agente: `arquiteto_gcp`

- **Responsável por:** Propor e comparar **3 topologias viáveis na GCP** (`cloud_run`, `gke_autopilot` e `compute_engine`), detalhando serviços auxiliares, **complexidade operacional**, **escalabilidade**, **reversibilidade**, prós e contras.

---

### 💰 Agente: `especialista_finops`

- **Responsável por:** Calcular estimativas direcionais de custo mensal (**cenário base** e **2x tráfego**), comparar as opções frente ao orçamento alvo, sinalizar eventuais estouros e consultar limites de **Free Tier da GCP**.
- **Tools incluídas (via Servidor MCP local `app/mcp_server.py`):**
  - `estimar_custo_cloud`
  - `consultar_free_tier_gcp`

---

### 🔒 Agente: `analista_seguranca`

- **Responsável por:** Avaliar riscos de **IAM**, **exposição de rede**, **backup e DR**, **vendor lock-in**, **compliance** (ex.: LGPD) e **pontos únicos de falha (SPOFs)**, sugerindo controles concretos na GCP.

---

### 📝 Agente: `decisor_adr`

- **Responsável por:** Consolidar as análises paralelas dos três especialistas em um **ADR completo em Markdown (PT-BR)** com 7 seções padronizadas, tabela de custos base vs. 2x, matriz comparativa e recomendação principal com trade-offs.

---

### 🔍 Agente: `critico_finops_sre`

- **Responsável por:** Revisar criticamente o rascunho do ADR verificando se **egress**, **banco de dados**, **premissas de cálculo**, **orçamento** e **riscos/SPOFs** foram devidamente cobertos, aprovando o documento ou listando pendências objetivas.

---

### 🛠️ Agente: `refinador_adr`

- **Responsável por:** Corrigir todas as pendências apontadas pelo `critico_finops_sre`, preservando os valores exatos retornados pelas ferramentas MCP e a estrutura final do ADR (em até 2 ciclos de revisão controlados em código).

---

## ⚙️ Configuração Inicial

### Pré-requisitos

- Python 3.11+ (`< 3.14`)
- [uv](https://docs.astral.sh/uv/getting-started/installation/) (gerenciador de pacotes Python)
- Google Agent Development Kit (`google-adk`)
- Variáveis de ambiente (definidas no arquivo `.env`, utilizando `GEMINI_API_KEY` ou credenciais GCP)

---

### Instalação

1. **Acesse o diretório do agente:**

```bash
cd cloud-finops-advisor
```

2. **Configure as variáveis de ambiente:**

```bash
cp .env.example .env
```

Edite o arquivo `.env` informando sua `GEMINI_API_KEY` (Google AI Studio) ou as credenciais do seu projeto GCP (`GOOGLE_CLOUD_PROJECT` e `GOOGLE_CLOUD_LOCATION`). Opcionalmente, defina `MODEL_NAME` (padrão: `gemini-3.5-flash-lite`).

3. **Instale as dependências:**

```bash
uv sync
# ou (opcional, caso use agents-cli):
agents-cli install
```

4. **Execute o projeto:**

```bash
uv run adk web
# ou (opcional, caso use agents-cli):
agents-cli playground
```

5. **Execute os testes (opcional):**

```bash
uv run pytest tests/unit tests/integration
```

---

## 📌 Sobre o Projeto

Este projeto foi criado para fins de aprendizado, experimentação e apoio prático à tomada de decisões em arquitetura de nuvem e **FinOps na GCP**, utilizando **Google ADK**, **orquestração em grafo multi-agente**, **schemas tipados com Pydantic** e um **servidor MCP local** sem custos externos em nuvem.
