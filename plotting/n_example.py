import pandas as pd
import matplotlib.pyplot as plt

# New experiment results: effect of number of knowledge entries
datasets = ["ACPR", "ACPR_Hard", "atcoder_abc", "atcoder_arc", "atcoder_agc"]
data_k_entries = {
    ("DeepK-T", "DeepSeek-V3", 1): [0.8903, 0.7025, 0.4350, 0.2797, 0.1961],
    ("DeepK-T", "DeepSeek-V3", 2): [0.8724, 0.7317, 0.4367, 0.2279, 0.1842],
    ("DeepK-T", "DeepSeek-V3", 3): [0.9056, 0.7675, 0.4200, 0.2655, 0.2155],
    ("DeepK-T", "DeepSeek-V3", 4): [0.8929, 0.7400, 0.3750, 0.2599, 0.1685],
    ("DeepK-T", "DeepSeek-V3", 5): [0.8673, 0.7575, 0.4400, 0.2740, 0.2127],
    ("DeepK-S", "DeepSeek-V3", 1): [0.8240, 0.7225, 0.4100, 0.1582, 0.1160],
    ("DeepK-S", "DeepSeek-V3", 2): [0.8520, 0.7283, 0.4167, 0.1714, 0.1087],
    ("DeepK-S", "DeepSeek-V3", 3): [0.8597, 0.7375, 0.4250, 0.1864, 0.1160],
    ("DeepK-S", "DeepSeek-V3", 4): [0.8342, 0.7125, 0.3800, 0.2090, 0.1133],
    ("DeepK-S", "DeepSeek-V3", 5): [0.8367, 0.7225, 0.3950, 0.1525, 0.1133],
}

df_k_entries = pd.DataFrame(data_k_entries, index=datasets)
df_k_entries.round(4)


from matplotlib import gridspec

# Re-draw with separate y-axis scales for each dataset (so variations are more visible)
fig = plt.figure(figsize=(18,8))
gs = gridspec.GridSpec(2, 6, figure=fig, wspace=0.35, hspace=0.35)

# Top row: three equally sized axes
top_axes = [fig.add_subplot(gs[0, 0:2]), fig.add_subplot(gs[0, 2:4]), fig.add_subplot(gs[0, 4:6])]
# Bottom row centered: two axes spanning columns (1:3) and (3:5), leaving margins at 0 and 5
bottom_axes = [fig.add_subplot(gs[1, 1:3]), fig.add_subplot(gs[1, 3:5])]

knowledge_nums = [1,2,3,4,5]

axes_mapping = top_axes + bottom_axes

for i, ds in enumerate(datasets):
    ax = axes_mapping[i]
    vals_T = [df_k_entries.loc[ds, ("DeepK-T","DeepSeek-V3",k)] for k in knowledge_nums]
    vals_S = [df_k_entries.loc[ds, ("DeepK-S","DeepSeek-V3",k)] for k in knowledge_nums]
    ax.plot(knowledge_nums, vals_T, marker="o", label="DeepK-T")
    ax.plot(knowledge_nums, vals_S, marker="s", label="DeepK-S")
    ax.set_title(ds, fontsize=16)
    ax.set_xlabel("Entries", fontsize=14)
    ax.set_xticks(knowledge_nums)
    ax.tick_params(axis='both', labelsize=12)
    ax.grid(True, linestyle="--", alpha=0.5)
    if i == 0:
        ax.set_ylabel("Accuracy", fontsize=14)
    if i == len(datasets)-1:
        ax.legend(fontsize=12, loc='best')

plt.suptitle("Effect of Knowledge Entries on DeepK Performance (per dataset, separate y-axis)", fontsize=18)
plt.tight_layout(rect=[0,0,1,0.95])
plt.show()
