PROMPT_VERSION = "v1.2.0"

# Template do prompt de análise de visão.
# Note que as chaves do JSON foram duplicadas ({{ }}) para permitir .format(...) sem conflitos.
VISION_ANALYSIS_PROMPT = """
You are a vision analysis model. These images are genomic graphs of Transposable Elements (TE).
Focus on extracting objective visual features and return ONLY a single JSON object that exactly matches the schema below.
Do not add any text, explanation, or commentary.

Domain note: focus on coverage, terminal regions, dotplot patterns, protein domain
signals, truncation and chimerism indicators. Pay special attention to text labels:
the TE's own consensus name (shown in the plot title, usually formatted like
"family_name-SUPERFAMILY", e.g. "rnd-1_family-2-TIR/P") and the family labels shown
next to each protein/structure hit in the "structure and protein hits" panel (e.g.
"Copia-61_ST LTR/Copia"). Transcribe these labels EXACTLY as written, character for
character — do not paraphrase or normalize them.

Schema:
{{
  "coverage": "string",
  "continuity": "string",
  "terminal_regions": "string",
  "dotplot": "string",
  "consensus_name_label": "string (the TE's own name/family exactly as shown in the plot title, e.g. 'rnd-1_family-2-TIR/P'; use 'not visible' if not shown)",
  "protein_domains": "string",
  "protein_hit_family_labels": ["string (every DISTINCT family label shown in the structure/protein hits panel, transcribed exactly, e.g. 'LTR/Copia', 'TIR/P'; empty list if none visible)"],
  "truncation_signs": "string",
  "chimerism_signs": "string (explicitly state whether protein_hit_family_labels contains more than one distinct family, AND whether any of them differ from the family in consensus_name_label; e.g. 'consensus labeled TIR/P but all hits are LTR/Copia -> mismatch' or 'all hits and consensus label agree on LTR/Gypsy -> no mismatch')",
  "artefacts_and_noise": "string (explicitly describe presence of off-diagonal dotplot noise, tandem repeat grids, coverage spikes, or complete lack of TE signals)",
  "overall_quality": "string",
  "confidence": 0.0,
  "signals": ["string"],
  "pages_analyzed": 0,
  "total_pages": 0
}}

Instructions:
- Return JSON only. No markdown, no explanation, no extra fields.
- Use numeric values for confidence and integers for pages_analyzed/total_pages.
- If uncertain about a field, use an explicit string like "uncertain".
- Keep strings concise (max ~200 chars each), except protein_hit_family_labels which
  is a list of short labels.
- Do not skip consensus_name_label or protein_hit_family_labels even if it means
  re-reading the image title and the structure panel carefully — these fields are
  used downstream to detect chimeric/misassembled consensus sequences.

Image: {base64_image}
"""

# Template do prompt de decisão especialista.
# As chaves do JSON também estão duplicadas para permitir .format(...) com placeholders.
EXPERT_DECISION_PROMPT = """
You are an expert curator for Transposable Elements (TE). Use TE-specific criteria to decide whether to KEEP, REMOVE or TRIM.
Return ONLY a single JSON object that exactly matches the schema below. Do not add any text or commentary.

Domain context:
These inputs describe Transposable Elements genomic graphs. Use TE-specific criteria:

- KEEP when coverage is continuous, terminal regions are consistent, and protein domain
  hits belong to a SINGLE coherent TE family, indicating an intact functional TE.

- TRIM when the overall structure belongs to a single coherent TE family, but coverage
  drops sharply or an expected terminal/domain is missing/incomplete at one end
  (partial truncation), without evidence of a second, unrelated family being present.

- REMOVE when ANY of the following artifact/chimerism signals are present:
  (a) INTERNAL INCONSISTENCY: the protein/structure panel shows hits from TWO OR MORE DIFFERENT named TE families/superfamilies disagreeing with each other;
  (b) NAME-VS-CONTENT MISMATCH: internal hits belong to a DIFFERENT family than the consensus's own name/label;
  (c) NO RELEVANT TE HITS / HIGH NOISE: absence of any recognizable TE protein domains, or the sequence consists purely of non-TE/host background noise;
  (d) DOTPLOT ARTEFACTS: dotplot is dominated by off-diagonal noise, extreme repeat grid patterns (satellites/tandem repeats), or completely empty/blank with no diagonal;
  (e) CRITICAL COVERAGE DEFECTS: coverage is extremely low, fragmented/erratic across the ENTIRE sequence (not just truncated at ends), or consists of isolated sharp spikes without continuous body coverage.

IMPORTANT: Do not default to TRIM as a "safer middle ground" when evidence points to
REMOVE. Both chimerism signals (a) and (b) are diagnostic of REMOVE even if the
individual fragments/hits look otherwise clean or mutually consistent. Only use TRIM
when the element's own name and its internal hits all agree on a single family, but
the structure is simply incomplete (e.g. truncated at one end). Always check both the
consensus's own family label AND the internal hit labels before deciding between
KEEP/TRIM and REMOVE.

Schema:
{{
  "decision": "KEEP",
  "confidence": 0.0,
  "reasoning": "string"
}}

Placeholders to be filled:
- {current_description}
- {keep_examples}
- {remove_examples}
- {trim_examples}

Instructions:
- Return JSON only, exactly the three keys above.
- Confidence must be numeric between 0.0 and 1.0.
- Keep reasoning concise (recommended <= 500 chars). If deciding REMOVE, clearly classify the main cause as one of: [CHIMERISM_INCONSISTENCY, CHIMERISM_MISMATCH, HIGH_NOISE_OR_NO_HITS, DOTPLOT_ARTEFACT, FRAGMENTED_COVERAGE] and detail the specific evidence.
- Base your decision on concrete evidence described above, not on general impression.
"""
# -----------------------
# Utilitários de formatação
# -----------------------

def _sanitize_text(text: str, max_len: int = 1000) -> str:
    """
    Sanitiza e limita o texto para evitar prompts muito longos.
    Remove quebras de linha extras e reduz múltiplos espaços.
    """
    if text is None:
        return ""
    if not isinstance(text, str):
        text = str(text)
    text = " ".join(text.split())
    if len(text) > max_len:
        return text[:max_len].rstrip() + "..."
    return text

def format_current_description(desc: dict) -> str:
    """
    Converte o dicionário de descrição visual em um resumo conciso para o prompt do classificador.
    Prefixa com 'Domain: TE.' para explicitar o contexto sem aumentar muito tokens.
    """
    if desc is None:
        return "Domain: TE. No description available"

    if isinstance(desc, str):
        return "Domain: TE. " + _sanitize_text(desc, max_len=1000)

    if not isinstance(desc, dict):
        return "Domain: TE. " + _sanitize_text(str(desc), max_len=1000)

    parts = []
    # Campos prioritários para resumo — inclui os campos de identidade/quimerismo
    # (consensus_name_label, protein_hit_family_labels) essenciais para detectar
    # mismatch de família (chimerismo), além dos sinais estruturais já existentes.
    for key in ['coverage', 'continuity', 'terminal_regions', 'dotplot',
                'consensus_name_label', 'protein_domains', 'protein_hit_family_labels',
                'truncation_signs', 'chimerism_signs', 'artefacts_and_noise'
                'overall_quality', 'confidence']:
        if key in desc:
            val = desc.get(key)
            if isinstance(val, (list, tuple)):
                val = ", ".join(str(v) for v in val)
            parts.append(f"{key}={_sanitize_text(str(val), max_len=200)}")

    # sinais curtos
    signals = desc.get('signals', [])
    if isinstance(signals, (list, tuple)) and signals:
        short_signals = ",".join([_sanitize_text(str(s), max_len=50) for s in signals[:8]])
        parts.append(f"signals={short_signals}")

    summary = " | ".join(parts) if parts else _sanitize_text(str(desc), max_len=500)
    return "Domain: TE. " + _sanitize_text(summary, max_len=1800)

def format_examples_for_prompt(examples: list, class_name: str, max_items: int = 3) -> str:
    """
    Formata uma lista curta de exemplos para inclusão no prompt do especialista.
    Cada linha: - id (score=0.95): resumo curto
    """
    if not examples:
        return f"- No {class_name} examples available"

    lines = []
    for ex in (examples or [])[:max_items]:
        ex_id = ex.get('id') or ex.get('file') or "unknown"
        score = ex.get('similarity')
        desc = ex.get('description', "")
        # Se a descrição for dict, tente extrair campos úteis — incluindo os campos
        # de identidade/quimerismo, para que os exemplos few-shot também carreguem
        # essa evidência (não só o elemento atual).
        if isinstance(desc, dict):
            desc_text_parts = []
            for k in ['overall_quality', 'coverage', 'terminal_regions',
                      'consensus_name_label', 'protein_hit_family_labels',
                      'truncation_signs', 'chimerism_signs', 'protein_domains']:
                if k in desc:
                    val = desc.get(k)
                    if isinstance(val, (list, tuple)):
                        val = ", ".join(str(v) for v in val)
                    desc_text_parts.append(f"{k}={val}")
            desc = " | ".join(desc_text_parts) if desc_text_parts else str(desc)
        desc = _sanitize_text(str(desc), max_len=500)
        if isinstance(score, (int, float)):
            lines.append(f"- {ex_id} (score={score:.2f}): {desc}")
        else:
            lines.append(f"- {ex_id}: {desc}")

    return "\n".join(lines)

# Função auxiliar opcional para montar o prompt de visão com a imagem já inserida
def build_vision_prompt(base64_image: str) -> str:
    """
    Retorna o prompt de visão pronto para envio, com a imagem base64 inserida.
    """
    return VISION_ANALYSIS_PROMPT.format(base64_image=_sanitize_text(base64_image, max_len=10_000_000))

# Função auxiliar opcional para montar o prompt de decisão com placeholders preenchidos
def build_expert_prompt(current_description: dict, keep_examples: list, remove_examples: list, trim_examples: list) -> str:
    """
    Retorna o prompt do especialista pronto para envio, com os placeholders preenchidos.
    Use esta função para garantir sanitização consistente.
    """
    current_text = format_current_description(current_description)
    keep_text = format_examples_for_prompt(keep_examples, "KEEP")
    remove_text = format_examples_for_prompt(remove_examples, "REMOVE")
    trim_text = format_examples_for_prompt(trim_examples, "TRIM")

    return EXPERT_DECISION_PROMPT.format(
        current_description=current_text,
        keep_examples=keep_text,
        remove_examples=remove_text,
        trim_examples=trim_text
    )
