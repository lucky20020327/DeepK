import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd

datasets = ["ACPR", "ACPR_Hard", "atcoder_abc", "atcoder_arc", "atcoder_agc"]
data_updated = {
    ("ThinkRepair", "GPT-4o"): [0.7466, 0.5767, 0.1700, 0.0414, 0.0184],
    ("ThinkRepair", "DeepSeek-V3"): [0.8418, 0.6933, 0.3667, 0.1751, 0.1179],
    ("Self-Repair", "GPT-4o"): [0.7041, 0.5600, 0.2400, 0.0678, 0.0331],
    ("Self-Repair", "DeepSeek-V3"): [0.8367, 0.7133, 0.4133, 0.1601, 0.0866],
    ("DeepK-T", "GPT-4o"): [0.7653, 0.5817, 0.2233, 0.0603, 0.0166],
    ("DeepK-T", "DeepSeek-V3"): [0.9056, 0.7675, 0.4200, 0.2655, 0.2155],
    ("DeepK-S", "GPT-4o"): [0.7449, 0.5800, 0.2900, 0.0989, 0.0580],
    ("DeepK-S", "DeepSeek-V3"): [0.8597, 0.7375, 0.4250, 0.1864, 0.1160],
}
df_updated = pd.DataFrame(data_updated, index=datasets)

# Build tidy table of improvements
rows = []
for ds in datasets:
    for backend in ["GPT-4o", "DeepSeek-V3"]:
        abs_T = (
            df_updated.loc[ds, ("DeepK-T", backend)]
            - df_updated.loc[ds, ("ThinkRepair", backend)]
        )
        rel_T = (abs_T / df_updated.loc[ds, ("ThinkRepair", backend)]) * 100
        abs_S = (
            df_updated.loc[ds, ("DeepK-S", backend)]
            - df_updated.loc[ds, ("Self-Repair", backend)]
        )
        rel_S = (abs_S / df_updated.loc[ds, ("Self-Repair", backend)]) * 100
        rows.append([ds, backend, "ThinkRepair→DeepK-T", abs_T, rel_T])
        rows.append([ds, backend, "Self-Repair→DeepK-S", abs_S, rel_S])

tidy_updated = pd.DataFrame(
    rows, columns=["dataset", "backend", "pair", "absolute_delta", "relative_%"]
)

plot_df = tidy_updated.copy()

# Plot aesthetics
sns.set(style="whitegrid", font_scale=1.1)

fig, axes = plt.subplots(2, 2, figsize=(14, 10), sharex=True)

# Relative improvements
sns.barplot(
    data=plot_df[plot_df.backend == "GPT-4o"],
    x="dataset",
    y="relative_%",
    hue="pair",
    ax=axes[0, 0],
    palette=["#1f77b4", "#ff7f0e"],
)
axes[0, 0].set_title("Relative Improvement (%) - GPT-4o")
axes[0, 0].axhline(0, color="black", linewidth=0.8)

sns.barplot(
    data=plot_df[plot_df.backend == "DeepSeek-V3"],
    x="dataset",
    y="relative_%",
    hue="pair",
    ax=axes[0, 1],
    palette=["#1f77b4", "#ff7f0e"],
)
axes[0, 1].set_title("Relative Improvement (%) - DeepSeek-V3")
axes[0, 1].axhline(0, color="black", linewidth=0.8)

# Absolute improvements
sns.barplot(
    data=plot_df[plot_df.backend == "GPT-4o"],
    x="dataset",
    y="absolute_delta",
    hue="pair",
    ax=axes[1, 0],
    palette=["#1f77b4", "#ff7f0e"],
)
axes[1, 0].set_title("Absolute Improvement (Δ) - GPT-4o")
axes[1, 0].axhline(0, color="black", linewidth=0.8)

sns.barplot(
    data=plot_df[plot_df.backend == "DeepSeek-V3"],
    x="dataset",
    y="absolute_delta",
    hue="pair",
    ax=axes[1, 1],
    palette=["#1f77b4", "#ff7f0e"],
)
axes[1, 1].set_title("Absolute Improvement (Δ) - DeepSeek-V3")
axes[1, 1].axhline(0, color="black", linewidth=0.8)

for ax in axes[1, :]:
    ax.set_xticklabels(ax.get_xticklabels(), rotation=30)

plt.tight_layout()
plt.show()
