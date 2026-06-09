"""
LLM prompts for TE classification.
"""

VISION_ANALYSIS_PROMPT = """Analyze this Transposable Element (TE) PDF report image and provide a structured description.

Focus on:
1. Coverage pattern - describe the distribution across the consensus sequence
2. Coverage continuity - gaps, peaks, and discontinuities
3. Terminal regions - structure at sequence boundaries
4. Self-dotplot patterns - diagonal structures, repeated blocks, off-diagonal signals
5. Protein domains - organization, presence, completeness
6. Evidence of truncation - missing terminal regions or incomplete domains
7. Evidence of chimerism - fused elements, mixed domain architectures
8. Overall structural quality - completeness and consistency

Return ONLY valid JSON with no markdown fences or extra text:
{
  "coverage": "description of coverage pattern",
  "continuity": "gaps, peaks, and patterns",
  "terminal_regions": "structure at boundaries",
  "dotplot": "self-dotplot analysis",
  "protein_domains": "domain organization and completeness",
  "truncation_signs": "evidence of truncation",
  "chimerism_signs": "evidence of fusion/chimeric structure",
  "overall_quality": "structural assessment",
  "confidence": 0.0,
  "signals": ["key signal 1", "key signal 2", "key signal 3"]
}"""


EXPERT_DECISION_PROMPT = """You are a Transposable Element (TE) curator with expertise in sequence analysis and structural biology.

Classify this TE into one of:
- KEEP: bone-fide transposable element with complete structure
- REMOVE: false positive or artifact
- TRIM: chimeric, overextended, or fused element needing trimming

Current element visual description:
{current_description}

Most similar KEEP examples (bone-fide TEs):
{keep_examples}

Most similar REMOVE examples (false positives):
{remove_examples}

Most similar TRIM examples (chimeric/extended TEs):
{trim_examples}

Use this reasoning framework:
1. Coverage consistency - is coverage pattern continuous and consistent?
2. Coverage continuity - are there large uncovered regions or gaps?
3. Repeated blocks - presence and nature of repeated sequences
4. Dotplot quality - diagonal clarity and off-diagonal signals
5. Structural completeness - presence of all expected domains
6. Protein domains - consistency and completeness of domain architecture
7. Terminal structure - proper termination vs. truncation
8. Truncation evidence - incomplete terminals or domains
9. Chimeric evidence - fused domains, mixed architectures
10. Similarity to examples - how similar to curated examples?

Return ONLY valid JSON with no markdown fences or extra text:
{
  "decision": "KEEP|REMOVE|TRIM",
  "confidence": 0.0,
  "reasoning": "brief reasoning"
}"""


def format_examples_for_prompt(examples: list, class_name: str) -> str:
    """
    Format retrieved examples for the expert decision prompt.
    
    Args:
        examples: List of similar examples
        class_name: Classification class (KEEP/REMOVE/TRIM)
    
    Returns:
        Formatted string for prompt
    """
    if not examples:
        return f"No {class_name} examples available"
    
    formatted = f"Examples classified as {class_name}:\n"
    for i, example in enumerate(examples, 1):
        description = example.get('description', 'N/A')
        file_name = example.get('file', 'unknown')
        similarity = example.get('similarity', 0.0)
        formatted += f"\n{i}. {file_name} (similarity: {similarity:.2f})\n"
        formatted += f"   {description[:200]}...\n"
    
    return formatted


def format_current_description(description: dict) -> str:
    """
    Format current element description for prompt.
    
    Args:
        description: Visual description dictionary
    
    Returns:
        Formatted string
    """
    parts = []
    for key, value in description.items():
        if key != 'signals':
            if isinstance(value, list):
                value = ', '.join(str(v) for v in value)
            parts.append(f"{key}: {value}")
    
    return '\n'.join(parts)
