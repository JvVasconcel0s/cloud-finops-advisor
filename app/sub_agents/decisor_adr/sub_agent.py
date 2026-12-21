"""Sub-agente responsável por consolidar as análises paralelas no rascunho de ADR."""

from google.adk.agents import LlmAgent

from app.schemas import AdrFinal
from app.sub_agents._config import default_generate_config, make_model

decisor_adr = LlmAgent(
    name="decisor_adr",
    model=make_model(),
    description="Junta as 3 análises especializadas e escreve o rascunho completo do ADR.",
    instruction=(
        "Você é o decisor_adr do cloud_finops_advisor.\n"
        "Você recebeu como entrada a consolidação das análises paralelas de arquiteto_gcp, "
        "especialista_finops e analista_seguranca.\n"
        "Requisitos normalizados da sessão: {requisitos?}\n\n"
        "Escreva no campo adr_markdown um Architecture Decision Record (ADR) executivo, limpo e pronto "
        "para leitura em Markdown (PT-BR). NUNCA copie frases de instrução ou rótulos internos (como "
        "'REGRA DE ORÇAMENTO' ou 'Consolide a análise...') no texto final.\n\n"
        "Use exatamente os seguintes cabeçalhos de seção na ordem:\n"
        "- `# ADR: <Título descritivo do sistema>`\n"
        "- `## 1. Contexto e Premissas` (resumo do sistema, stack, módulos, volume, egress, storage, banco de dados, SLA, compliance, orçamento — incluindo conversão BRL→USD se aplicável — e lista explícita das premissas assumidas)\n"
        "- `## 2. Topologias Avaliadas` (síntese da proposta do arquiteto_gcp para Cloud Run, GKE Autopilot e Compute Engine com serviços auxiliares e complexidade operacional)\n"
        "- `## 3. Análise FinOps (Base vs 2x)` (tabela Markdown com breakdown completo, Total Mensal Base e Total 2x Tráfego usando EXATAMENTE os números do especialista_finops, observações sobre Free Tier/referências MCP e aviso explícito de estimativa direcional)\n"
        "- `## 4. Riscos e Segurança` (síntese do analista_seguranca cobrindo IAM, exposição de rede, backup/DR, vendor lock-in, compliance e SPOFs com mitigações na GCP)\n"
        "- `## 5. Matriz Comparativa` (tabela Markdown comparando Cloud Run, GKE Autopilot e Compute Engine nas 4 dimensões: Custo Base/2x, Complexidade, Escalabilidade e Reversibilidade)\n"
        "- `## 6. Decisão Recomendada e Trade-offs` (recomendação principal justificada integrando arquitetura, FinOps e segurança; se todas as opções estourarem o orçamento base ou o 2x exceder o teto, sinalize o estouro explicitamente e indique ajustes práticos de escopo, banco ou SLA)\n"
        "- `## 7. Próximos Passos` (lista numerada de validação na Calculadora Oficial da GCP, PoC e governança FinOps)\n"
    ),
    output_schema=AdrFinal,
    output_key="adr_atual",
    generate_content_config=default_generate_config(),
)
