import os
import sys
import argparse
import json
from typing import List

from embedding.acpr_embedding import acpr_embedding
from debug_thinking.debug_knowledge_generator import generate_debug_knowledge
from debug_thinking.validate_debug_knowledge import validate_debug_knowledge


def run_script(*_: str) -> None:
    # No-op placeholder retained for compatibility; now using direct function calls.
    return


def arg_parse():
    parser = argparse.ArgumentParser(description="knowledge base generation")
    parser.add_argument(
        "--language",
        type=str,
        required=True,
        choices=["java", "python"],
        help="Language of the knowledge base",
    )
    parser.add_argument(
        "--model",
        type=str,
        default="deepseek",
        choices=["deepseek", "gpt-4o"],
        help="Model to use, default to be deepseek",
    )
    parser.add_argument(
        "--dataset_base_path",
        type=str,
        required=True,
        help="Base path of the dataset",
    )
    parser.add_argument(
        "--api_key",
        type=str,
        required=True,
        help="API key for the model",
    )
    parser.add_argument(
        "--embeddings_api_key",
        type=str,
        default=None,
        help="API key for embeddings (OpenAI); defaults to --api_key",
    )
    parser.add_argument(
        "--result_base_path",
        type=str,
        required=True,
        help="Base path of the results",
    )
    parser.add_argument(
        "--logfile_base_path",
        type=str,
        default="./logs",
        help="Base path of the logs",
    )
    parser.add_argument(
        "--with_bug_understanding",
        type=str,
        choices=["True", "False"],
        default="True",
        help="Whether to include bug understanding in the llm output",
    )
    parser.add_argument(
        "--with_actions",
        type=str,
        choices=["True", "False"],
        default="True",
        help="Whether to include edit actions in the LLM prompt",
    )
    args = parser.parse_args()
    return args


def main():
    args = arg_parse()
    language = args.language
    model_type = args.model
    api_key = args.api_key
    embeddings_api_key = args.embeddings_api_key or api_key
    dataset_base_path = args.dataset_base_path
    result_base_path = args.result_base_path
    logfile_base_path = args.logfile_base_path
    with_bug_understanding = args.with_bug_understanding
    with_actions = args.with_actions

    # Run the reasoning generation script
    generate_debug_knowledge(
        file_to_think="train",
        model_type=model_type,
        api_key=api_key,
        language=language,
        dataset_base_path=dataset_base_path,
        result_base_path=result_base_path,
        logfile_base_path=logfile_base_path,
        with_bug_understanding=(with_bug_understanding == "True"),
        with_actions=(with_actions == "True"),
    )

    generate_debug_knowledge(
        file_to_think="train_hard",
        model_type=model_type,
        api_key=api_key,
        language=language,
        dataset_base_path=dataset_base_path,
        result_base_path=result_base_path,
        logfile_base_path=logfile_base_path,
        with_bug_understanding=(with_bug_understanding == "True"),
        with_actions=(with_actions == "True"),
    )

    # Run the validate debug reasoning script
    validate_debug_knowledge(
        file_to_validate="train",
        model_type=model_type,
        api_key=api_key,
        language=language,
        dataset_base_path=dataset_base_path,
        result_base_path=result_base_path,
        logfile_base_path=logfile_base_path,
        with_bug_understanding=(with_bug_understanding == "True"),
        with_actions=(with_actions == "True"),
    )

    validate_debug_knowledge(
        file_to_validate="train_hard",
        model_type=model_type,
        api_key=api_key,
        language=language,
        dataset_base_path=dataset_base_path,
        result_base_path=result_base_path,
        logfile_base_path=logfile_base_path,
        with_bug_understanding=(with_bug_understanding == "True"),
        with_actions=(with_actions == "True"),
    )

    if with_actions == "True":
        train_thinking_validated_path = os.path.join(
            result_base_path,
            language,
            model_type,
            "train_thinking_validated.json",
        )
        train_hard_thinking_validated_path = os.path.join(
            result_base_path,
            language,
            model_type,
            "train_hard_thinking_validated.json",
        )
    else:
        train_thinking_validated_path = os.path.join(
            result_base_path,
            language,
            model_type,
            "train_thinking_validated_wo_actions.json",
        )
        train_hard_thinking_validated_path = os.path.join(
            result_base_path,
            language,
            model_type,
            "train_hard_thinking_validated_wo_actions.json",
        )

    # Build the knowledge base from validated results
    with open(train_thinking_validated_path, "r") as f:
        train_thinking_validated = json.load(f)
    with open(train_hard_thinking_validated_path, "r") as f:
        train_hard_thinking_validated = json.load(f)
    kb = []

    # Handle list or dict shaped datasets
    def _iter(ds):
        return ds.values() if isinstance(ds, dict) else ds

    for item in _iter(train_thinking_validated):
        if item.get("correct_thinking"):
            kb.append(item)
    for item in _iter(train_hard_thinking_validated):
        if item.get("correct_thinking"):
            kb.append(item)

    # Save the knowledge base without bug types
    if with_actions == "True":
        kb_filename = f"{language}_kb.json"
    else:
        kb_filename = f"{language}_kb_wo_actions.json"
    kb_path = os.path.join(result_base_path, language, model_type, kb_filename)
    with open(kb_path, "w") as f:
        json.dump(kb, f, indent=4)

    # call acpr_embedding to generate the embedding
    acpr_embedding(kb_path, embeddings_api_key)


if __name__ == "__main__":
    main()
