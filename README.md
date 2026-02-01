# DeepK: Debugging Engine Enhanced by Prior Knowledge

DeepK is a framework for (1) extracting reusable, structured debugging knowledge from program repair training corpora and (2) leveraging that knowledge to enhance downstream automatic program repair (APR).  
It provides two usage phases:

1. Knowledge Extraction (training phase) — builds a validated knowledge base (KB) of debugging insights, strategies, and repair actions.
2. Knowledge-Guided Repair (inference phase) — augments LLM-based repair pipelines (ThinkRepair-style multi-step reasoning or Self-Repair iterative refinement) with retrieved KB entries.

---

## 1. Tested Environment

| Component | Version / Notes |
|-----------|-----------------|
| OS | macOS 14.7.4 |
| Hardware | MacBook Pro (Apple M2) |
| Python | 3.11.10 |

Other environments may work but are not guaranteed. Please open an issue if you encounter portability problems.

---

## 2. Installation

### 2.1 Create Environment
It is recommended to use a clean virtual environment (conda, venv, or uv).

```bash
conda create -n deepk python=3.11 -y
conda activate deepk
```

### 2.2 Install Dependencies
```bash
pip install -r requirements.txt
```

---

## 3. Repository Layout (High-Level)

```
.
├── src_train/                     # Knowledge extraction & validation
│   ├── main.py
│   ├── debug_thinking/            # Generation & validation scripts
│   ├── embedding/                 # Embedding builders
│   ├── evaluate/                  # Dataset-specific validators
│   ├── prompt/                    # Prompt templates
│   └── utils/                     # Retrieval, model adapters, edit descriptors
├── src_test/                      # Knowledge-guided repair pipelines
│   ├── ThinkRepair_with_deepk/    # DeepK-T (ThinkRepair variant)
│   └── self-repair_with_deepk/    # DeepK-S (Self-repair variant)
├── dataset/                       # (User-provided / generated) train & test corpora
├── plotting/                      # Experimental plotting scripts
├── requirements.txt
└── README.md
```

---

## 4. Phase I: Knowledge Extraction

All scripts for extraction and validation reside in `src_train`. A convenience shell script `run.sh` illustrates a full pipeline.

### 4.1 Inputs

You must provide (or generate) training datasets under a base path, e.g.:

```
<dataset_base_path>/train/python/train.json
<dataset_base_path>/train/python/train_hard.json
```

(Exact file names depend on your data preparation; see your dataset loader configuration.)

### 4.2 Required Configuration

Set (via env or explicit arguments):

| Parameter | Description | Example |
|-----------|-------------|---------|
| language | Programming language (currently only `python`) | python |
| model | LLM backend for extracting thinking (e.g. `deepseek`, `gpt-4o`) | deepseek |
| api_key | API key for chosen model | (string) |
| embedding_api_key | OpenAI (or compatible) key for embedding (if using remote embeddings) | (string) |
| dataset_base_path | Root path of raw datasets | /abs/path/to/dataset |
| result_base_path | Root path to store intermediate & final KB outputs | /abs/path/to/results |
| logfile_base_path | Directory for logs | ./logs |
| with_actions | Include edit/action descriptions in prompts (ablation toggle) | True / False |

### 4.3 Generated Artifacts

After a full run, the directory:
```
<result_base_path>/train/python/<model>/
```
will contain (suffixes may include `_wo_actions` if `with_actions=False`):

| File | Description |
|------|-------------|
| train_thinking.json | Raw reasoning / debugging knowledge from base training set |
| train_hard_thinking.json | Same for the “hard” subset |
| train_thinking_validated.json | Validated subset (repair test passed) of `train_thinking.json` |
| train_hard_thinking_validated.json | Validated subset of hard variant |
| python_kb.json | Merged, validated knowledge base |
| python_kb_embeddings.json | Vector embeddings of KB entries |

### 4.4 Validation Logic

Validated entries are those for which the LLM-proposed repaired code passes dataset-specific evaluation harnesses in `src_train/evaluate/`.  
The scripts now expose callable functions (no longer only shell entrypoints), enabling direct import in Python pipelines.

---

## 5. Phase II: Knowledge-Guided Repair

Two variants are provided:

| Variant | Location | Style |
|---------|----------|-------|
| DeepK-T | `src_test/ThinkRepair_with_deepk` | Multi-phase reasoning + retrieval |
| DeepK-S | `src_test/self-repair_with_deepk` | Iterative self-repair with KB injection |

Before running, copy or symlink the KB outputs into the test dataset area:

```
<result_base_path>/train/python/<model>/python_kb.json
<result_base_path>/train/python/<model>/python_kb_embeddings.json
→
$project_path/dataset/test/python_kb.json
$project_path/dataset/test/python_kb_embeddings.json
```

### 5.1 DeepK-T (ThinkRepair Variant)

Scripts: `src_test/ThinkRepair_with_deepk/run_repair_<model>.sh`

Key configurable arguments (inside those scripts):

| Arg | Meaning |
|-----|---------|
| dataset | One of: `acpr`, `acpr_hard`, `atcoder_agc`, `atcoder_arc`, `atcoder_abc` |
| llm_model | LLM backend (e.g. `deepseek`, `gpt-4o`) |
| api_key | API key for LLM |
| n_example | Number of KB entries retrieved |
| turn | Interaction turns (multi-round reasoning) |
| bug_understanding | Whether to inject bug understanding text |
| debug_strategy | Whether to inject debug strategy text |
| embedding_enable_list | `[use_task_similarity, use_ast_similarity, use_trace_similarity]` |

Outputs are written to:
```
<project_path>/src_test/ThinkRepair_with_deepk/Results/<llm_model>/<dataset>/
```
File naming pattern:
```
repair_1_<n_example>_embedding_<embedding_enable_list>_knowledge_<bug_understanding>_<debug_strategy>.json.<turn_index>
```

### 5.2 DeepK-S (Self-Repair Variant)

Path pattern:
```
src_test/self-repair_with_deepk/src/<dataset>_with_kb/
```
Currently included:
- `acpr_with_kb`
- `atcoder_with_kb`

Example script:  
`src_test/self-repair_with_deepk/src/acpr_with_kb/run_repair_deepseek.sh`

#### Script Parameters

| Parameter / Env | Source | Description | Default |
|-----------------|--------|------------|---------|
| --input | derived | Test dataset JSON | computed |
| --input_embedding | derived | Dataset embeddings JSON | computed |
| --kb | derived | Knowledge base JSON | python_kb.json |
| --kb_embedding | derived | Knowledge base embeddings | python_kb_embeddings.json |
| --output | derived | Output JSONL path | ./output/<model>/<example_num>/<dataset>.jsonl |
| --model | flag | LLM backend | deepseek |
| --api_key | flag | Supplied from env | required |
| --logdir | flag | Log directory | ./logs |
| --stop_if_at | flag | Early stop after first correct patch index | 1 |
| --turn | flag | Max iterative repair turns | 2 |


#### Output

```
src_test/self-repair_with_deepk/src/<dataset>_with_kb/output/<model>/<example_num>/<dataset>_turn_{turn_index}.jsonl
```
