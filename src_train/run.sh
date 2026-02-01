#!/usr/bin/env bash
set -euo pipefail

project_path="${project_path:-}"
if [[ -z "${project_path}" ]]; then
    echo "Error: project_path env var is not set." >&2
    exit 1
fi

deepseek_key="${deepseek_key:-}"
if [[ -z "${deepseek_key}" ]]; then
    echo "Error: deepseek_key env var is not set." >&2
    exit 1
fi

openai_key="${openai_key:-}"
if [[ -z "${openai_key}" ]]; then
    echo "Error: openai_key env var is not set. This is required for embedding" >&2
    exit 1
fi

script_dir="$(cd "$(dirname "$0")" && pwd)"

python "${script_dir}/main.py" \
    --language python \
    --model deepseek \
    --api_key "${deepseek_key}" \
    --embeddings_api_key "${openai_key}" \
    --dataset_base_path "${project_path}/dataset/train" \
    --result_base_path "${project_path}/result/train" \
    --logfile_base_path "${project_path}/logs/train" \
    --with_actions True