import pandas as pd
df = pd.read_excel("tests_dataset/TE_labels.xlsx")
print(df["Simon Decision"].value_counts(dropna=False))
