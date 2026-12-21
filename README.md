# ☁️ Cloud FinOps Advisor - Multi-Agent System

Este é um projeto de **sistema multi-agente** desenvolvido com o **Agent Development Kit (ADK) da Google**, com o objetivo de analisar requisitos de sistemas em nuvem, estimar custos e gerar **Architecture Decision Records (ADRs)** completos com foco em **Arquitetura**, **FinOps** e **Segurança** na **Google Cloud Platform (GCP)**.

---

## 📂 Estrutura de Pastas

```text
cloud-finops-advisor/
├── cloud-finops-advisor/
│   ├── app/
│   │   ├── app_utils/
│   │   │   ├── a2a.py
│   │   │   └── services.py
│   │   ├── nodes/
│   │   │   ├── __init__.py
│   │   │   ├── callbacks.py
│   │   │   ├── consolidacao.py
│   │   │   ├── revisao.py
│   │   │   ├── roteamento.py
│   │   │   └── saida.py
│   │   ├── sub_agents/
│   │   │   ├── __init__.py
│   │   │   ├── _config.py
│   │   │   ├── analista_seguranca/
│   │   │   │   ├── __init__.py
│   │   │   │   └── agent.py
│   │   │   ├── arquiteto_gcp/
│   │   │   │   ├── __init__.py
│   │   │   │   └── agent.py
│   │   │   ├── critico_finops_sre/
│   │   │   │   ├── __init__.py
│   │   │   │   └── agent.py
│   │   │   ├── decisor_adr/
│   │   │   │   ├── __init__.py
│   │   │   │   └── agent.py
│   │   │   ├── especialista_finops/
│   │   │   │   ├── __init__.py
│   │   │   │   └── agent.py
│   │   │   ├── normalizador_requisitos/
│   │   │   │   ├── __init__.py
│   │   │   │   └── agent.py
│   │   │   └── refinador_adr/
│   │   │       ├── __init__.py
│   │   │       └── agent.py
│   │   ├── __init__.py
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
│   ├── .env.example
│   ├── .gcloudignore
│   ├── Dockerfile
│   ├── pyproject.toml
│   └── uv.lock
├── .gitignore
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

No código, `app/agent.py` atua como ponto de entrada que monta o `Workflow`, enquanto cada sub-agente fica em `app/sub_agents/<agente>/` e os nós funcionais (callbacks, consolidação, revisão, roteamento e saída) ficam em `app/nodes/`.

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

## 🔌 API e Protocolo A2A

A comunicação do projeto separa claramente a orquestração interna da exposição externa:

- **Internamente (sem A2A):** os 7 agentes rodam no mesmo processo via grafo `Workflow` do ADK 2.x, consumindo as ferramentas FinOps pelo servidor MCP local (`app/mcp_server.py`).
- **Externamente (servidor A2A):** a API FastAPI (`app/fast_api_app.py` + `app/app_utils/a2a.py`, com `a2a-sdk`) expõe o agente pelo protocolo **Agent2Agent (A2A)**, pronto para ser consumido por outros agentes e clientes compatíveis (incluindo registro no Gemini Enterprise / Agent Registry).

### Endpoints A2A

- **Agent Card:** `GET /a2a/app/.well-known/agent-card.json`
- **JSON-RPC (com streaming):** `POST /a2a/app`

Ambos os endpoints são cobertos pelos testes E2E em `tests/integration/test_server_e2e.py`.

### Subindo o servidor FastAPI localmente

A partir do diretório `cloud-finops-advisor/`:

```bash
uv run uvicorn app.fast_api_app:app --host 0.0.0.0 --port 8000
```

> No container (`Dockerfile`), o mesmo servidor sobe na porta `8080`.

---

## ⚙️ Configuração Inicial

### Pré-requisitos

- Python 3.11+ (`< 3.14`)
- [uv](https://docs.astral.sh/uv/getting-started/installation/) (gerenciador de pacotes Python)
- Variáveis de ambiente (definidas no arquivo `.env`, utilizando `GEMINI_API_KEY` ou credenciais GCP)

---

### Instalação

1. **Clone o repositório e acesse o diretório do agente:**

```bash
git clone https://github.com/JvVasconcel0s/cloud-finops-advisor.git
cd cloud-finops-advisor/cloud-finops-advisor
```

2. **Configure as variáveis de ambiente:**

```bash
cp .env.example .env
```

Edite o arquivo `.env` informando sua `GEMINI_API_KEY` (Google AI Studio) ou as credenciais do seu projeto GCP (`GOOGLE_CLOUD_PROJECT` e `GOOGLE_CLOUD_LOCATION`). Opcionalmente, defina `MODEL_NAME` (padrão: `gemini-3.5-flash-lite`).

3. **Instale as dependências:**

```bash
uv sync
```

4. **Execute o projeto:**

```bash
uv run adk web
```

5. **Execute os testes (opcional):**

```bash
# Testes unitários (isolados)
uv run pytest tests/unit

# Testes de integração / E2E
uv run pytest tests/integration
```

> `tests/unit` roda de forma isolada (sem `.env` nem chamadas externas). Já `tests/integration` exige o `.env` configurado com `GEMINI_API_KEY` ou credenciais GCP, pois realiza chamadas reais ao modelo Gemini (incluindo o servidor FastAPI/A2A em `test_server_e2e.py`).

---

## 📌 Sobre o Projeto

Este projeto foi criado para fins de aprendizado, experimentação e apoio prático à tomada de decisões em arquitetura de nuvem e **FinOps na GCP**, utilizando **Google ADK**, **orquestração em grafo multi-agente**, **schemas tipados com Pydantic**, um **servidor MCP local** (sem chamadas externas à API de billing da GCP) e exposição como servidor **A2A via FastAPI**.
