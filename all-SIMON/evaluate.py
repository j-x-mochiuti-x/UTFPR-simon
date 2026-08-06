"""
Avaliação de métricas do pipeline de classificação de TEs.

Compara o results.csv gerado pelo pipeline contra o gabarito de curadoria
manual (TE_labels.xlsx), calculando matriz de confusão, F1 (macro e weighted),
precision e recall por classe.

Uso:
    python3 evaluate.py --results results_gemma3-12b.csv --gold tests_dataset/TE_labels.xlsx --output resultado.txt


Requisitos:
    pip install pandas openpyxl scikit-learn
"""

import argparse
import sys
from pathlib import Path

import pandas as pd
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)

# Mapeamento de rótulos do gabarito para o padrão do pipeline (KEEP/REMOVE/TRIM)
LABEL_MAP = {
    "keep": "KEEP",
    "remove": "REMOVE",
    "trim": "TRIM",
}

VALID_LABELS = {"KEEP", "REMOVE", "TRIM"}


def normalize_te_id(te_id: str) -> str:
    """Remove sufixos conhecidos (.fa.c2g) e normaliza espaços/caixa."""
    te_id = str(te_id).strip()
    if te_id.endswith(".fa.c2g"):
        te_id = te_id[: -len(".fa.c2g")]
    return te_id


def load_results(results_path: str) -> pd.DataFrame:
    """Carrega o results.csv do pipeline e normaliza o TE_id."""
    df = pd.read_csv(results_path)
    required_cols = {"TE_id", "Decision"}
    missing = required_cols - set(df.columns)
    if missing:
        raise ValueError(f"Colunas faltando em {results_path}: {missing}")

    df["te_key"] = df["TE_id"].apply(normalize_te_id)
    df["Decision"] = df["Decision"].str.strip().str.upper()

    invalid = set(df["Decision"]) - VALID_LABELS
    if invalid:
        print(f"AVISO: valores de Decision fora do esperado em {results_path}: {invalid}")

    return df


def load_gold(gold_path: str) -> pd.DataFrame:
    """Carrega o gabarito (TE_labels.xlsx) e normaliza colunas relevantes."""
    df = pd.read_excel(gold_path)
    required_cols = {"TE name", "Simon Decision"}
    missing = required_cols - set(df.columns)
    if missing:
        raise ValueError(f"Colunas faltando em {gold_path}: {missing}")

    df = df[["TE name", "Simon Decision"]].copy()
    df["te_key"] = df["TE name"].apply(normalize_te_id)

    df["gold_label"] = (
        df["Simon Decision"].astype(str).str.strip().str.lower().map(LABEL_MAP)
    )

    unmapped = df[df["gold_label"].isna()]
    if not unmapped.empty:
        print("AVISO: valores de 'Simon Decision' não reconhecidos (serão descartados):")
        print(unmapped[["TE name", "Simon Decision"]].to_string(index=False))
        df = df.dropna(subset=["gold_label"])

    return df


def merge_and_validate(results_df: pd.DataFrame, gold_df: pd.DataFrame) -> pd.DataFrame:
    """Faz o merge por te_key e reporta itens sem correspondência de cada lado."""
    merged = gold_df.merge(
        results_df[["te_key", "Decision"]],
        on="te_key",
        how="left",
        indicator=True,
    )

    missing_in_results = merged[merged["_merge"] == "left_only"]
    if not missing_in_results.empty:
        print(f"\nAVISO: {len(missing_in_results)} item(ns) do gabarito não encontrados no results.csv:")
        print(missing_in_results[["TE name"]].to_string(index=False))

    gold_keys = set(gold_df["te_key"])
    extra_in_results = results_df[~results_df["te_key"].isin(gold_keys)]
    if not extra_in_results.empty:
        print(f"\nINFO: {len(extra_in_results)} item(ns) do results.csv não têm rótulo no gabarito (ignorados na avaliação).")

    merged = merged[merged["_merge"] == "both"].copy()
    merged = merged.rename(columns={"Decision": "pred_label"})
    return merged[["te_key", "gold_label", "pred_label"]]


def compute_metrics(merged: pd.DataFrame, model_name: str) -> None:
    """Calcula e imprime a matriz de confusão e métricas de classificação."""
    y_true = merged["gold_label"]
    y_pred = merged["pred_label"]

    labels = ["KEEP", "REMOVE", "TRIM"]

    print("=" * 70)
    print(f"AVALIAÇÃO — modelo: {model_name}")
    print(f"Itens avaliados: {len(merged)}")
    print("=" * 70)

    print("\nDistribuição real (gabarito):")
    print(y_true.value_counts().reindex(labels, fill_value=0).to_string())

    print("\nMatriz de confusão (linhas=real, colunas=previsto):")
    cm = confusion_matrix(y_true, y_pred, labels=labels)
    cm_df = pd.DataFrame(cm, index=[f"real_{l}" for l in labels], columns=[f"pred_{l}" for l in labels])
    print(cm_df.to_string())

    print("\nRelatório por classe (precision / recall / f1-score / support):")
    print(classification_report(y_true, y_pred, labels=labels, zero_division=0))

    f1_macro = f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)
    f1_weighted = f1_score(y_true, y_pred, labels=labels, average="weighted", zero_division=0)
    precision_macro = precision_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)
    recall_macro = recall_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)

    print("Resumo:")
    print(f"  F1 macro:        {f1_macro:.3f}")
    print(f"  F1 weighted:      {f1_weighted:.3f}")
    print(f"  Precision macro: {precision_macro:.3f}")
    print(f"  Recall macro:    {recall_macro:.3f}")

    accuracy = (y_true == y_pred).mean()
    print(f"  Acurácia:        {accuracy:.3f}")

    n_trim = (y_true == "TRIM").sum()
    n_remove = (y_true == "REMOVE").sum()
    if n_trim < 10 or n_remove < 10:
        print(
            f"\nATENÇÃO: classes com poucas amostras no gabarito "
            f"(TRIM={n_trim}, REMOVE={n_remove}). F1 dessas classes tem alta variância "
            f"e não deve ser interpretado como estimativa estável."
        )
    print("=" * 70)


def main():
    parser = argparse.ArgumentParser(description="Avalia métricas do pipeline de classificação de TEs")
    parser.add_argument("--results", required=True, help="Caminho para o results.csv do pipeline")
    parser.add_argument("--gold", required=True, help="Caminho para o gabarito (TE_labels.xlsx)")
    parser.add_argument("--model-name", default=None, help="Nome do modelo/rodada (para exibição)")
    parser.add_argument("--output", default="evaluation_output.txt", help="Arquivo de saída (.txt)")
    args = parser.parse_args()

    if not Path(args.results).exists():
        print(f"ERRO: arquivo de resultados não encontrado: {args.results}")
        sys.exit(1)
    if not Path(args.gold).exists():
        print(f"ERRO: arquivo de gabarito não encontrado: {args.gold}")
        sys.exit(1)

    model_name = args.model_name or Path(args.results).stem

    results_df = load_results(args.results)
    gold_df = load_gold(args.gold)
    merged = merge_and_validate(results_df, gold_df)

    if merged.empty:
        print("ERRO: nenhum item em comum entre results.csv e gabarito. Verifique os nomes (TE_id vs TE name).")
        sys.exit(1)
        
    # Redireciona saída para arquivo
    with open(args.output, "w", encoding="utf-8") as f:
        sys.stdout = f

        compute_metrics(merged, model_name)


if __name__ == "__main__":
    main()
