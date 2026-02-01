import os
import json
import datetime
import argparse
from typing import Any, Dict, List, Tuple, Union, Iterable

from loguru import logger

import sys

pwd = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(pwd, ".."))

from utils.model_engine import model_factory
from utils.prompt.prompt_factory import (
    system_prompt_factory,
    debug_knowledge_prompt_factory,
)
from utils.editDescriptor import ast_edit_actions_factory


# Types
DatasetItem = Dict[str, Any]
Dataset = Union[Dict[str, DatasetItem], List[DatasetItem]]


def _ensure_parent_dir(path: str) -> None:
    """Ensure the parent directory of a file path exists."""
    parent = os.path.dirname(path)
    if parent and not os.path.exists(parent):
        os.makedirs(parent, exist_ok=True)


def _dataset_iter(
    dataset: Dataset,
) -> Iterable[Tuple[Union[int, str], DatasetItem]]:
    """Yield (key, item) pairs from both dict and list shaped datasets."""
    if isinstance(dataset, dict):
        for k, v in dataset.items():
            yield k, v
    else:
        for i, v in enumerate(dataset):
            yield i, v


def _dataset_set(
    dataset: Dataset, key: Union[int, str], value: DatasetItem
) -> None:
    if isinstance(dataset, dict):
        dataset[key] = value
    else:
        # key is int in list case
        dataset[int(key)] = value


def _all_have_field(dataset: Dataset, field: str) -> bool:
    for _, item in _dataset_iter(dataset):
        if field not in item:
            return False
    return True


def _merge_existing_results(dataset: Dataset, result_path: str) -> Dataset:
    """Merge existing results (if any) into the in-memory dataset, preferring result values."""
    if not os.path.exists(result_path):
        return dataset
    try:
        with open(result_path, "r") as f:
            existing = json.load(f)
    except Exception as e:
        logger.warning(
            f"Failed to load existing results from {result_path}: {e}"
        )
        return dataset

    if isinstance(dataset, dict) and isinstance(existing, dict):
        for k, v in existing.items():
            if isinstance(v, dict):
                dataset[k] = v
    elif isinstance(dataset, list) and isinstance(existing, list):
        # Align by index, up to the shortest length
        for i in range(min(len(dataset), len(existing))):
            if isinstance(existing[i], dict):
                dataset[i] = existing[i]
    else:
        logger.warning(
            "Dataset and existing results have mismatched shapes; skipping merge."
        )
    return dataset


def _generate_actions_if_needed(item: DatasetItem, language: str) -> None:
    """Populate item['actions'] when requested and missing."""
    if "actions" in item and item["actions"]:
        return
    try:
        get_actions_in_nl = ast_edit_actions_factory.get_actions_in_nl_factory(
            dataset=("acpr" if language == "python" else "defects4j")
        )
        nl_edited_actions = get_actions_in_nl(
            item.get("buggy_code", ""), item.get("oracle_code", "")
        )
        item["actions"] = nl_edited_actions or []
    except Exception as e:
        logger.error(f"Failed to get actions: {e}")
        item["actions"] = []


def _parse_reply(reply: str, with_bug_understanding: bool) -> Tuple[str, str]:
    """Return (bug_understanding, debug_strategy). bug_understanding may be empty when disabled."""
    bug_understanding = ""
    debug_strategy = ""
    try:
        if with_bug_understanding:
            bug_understanding = (
                reply.split("```plaintext")[1].split("```")[0].strip()
            )
            debug_strategy = (
                reply.split("```plaintext")[2].split("```")[0].strip()
            )
        else:
            debug_strategy = (
                reply.split("```plaintext")[1].split("```")[0].strip()
            )
    except Exception as e:
        logger.error(f"Failed to parse reply, falling back to raw message: {e}")
        debug_strategy = reply
    return bug_understanding, debug_strategy


def arg_parse():
    parser = argparse.ArgumentParser(
        description="validate correct debug thinking"
    )
    parser.add_argument(
        "--file_to_think",
        type=str,
        required=True,
        help="Name of file to validate",
    )
    parser.add_argument(
        "--api_key",
        type=str,
        required=True,
        help="API key for the model",
    )
    parser.add_argument(
        "--model",
        type=str,
        default="deepseek",
        choices=["deepseek", "qwen", "llama8b", "o1-mini", "gpt-4o"],
        help="Model to use",
    )
    parser.add_argument(
        "--language",
        type=str,
        required=True,
        help="language of the training file",
    )
    parser.add_argument(
        "--dataset_base_path",
        type=str,
        required=True,
        help="Base path of the dataset",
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
        help="Whether to include actions in the llm prompt",
    )
    args = parser.parse_args()
    return args


def generate_debug_knowledge(
    *,
    file_to_think: str,
    model_type: str,
    api_key: str,
    language: str,
    dataset_base_path: str,
    result_base_path: str,
    logfile_base_path: str = "./logs",
    with_bug_understanding: bool = True,
    with_actions: bool = True,
) -> str:
    """Generate debug knowledge for a given training split and persist results.

    Returns the path to the generated result dataset JSON.
    """

    now_time_str = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    # Set up logging
    logger.remove()
    logger.add(
        sys.stdout,
        format="{time} | {level} | {file}:{line} | {message}",
        level="INFO",
    )
    log_file = os.path.join(
        logfile_base_path,
        language,
        file_to_think,
        model_type,
        (
            f"generate_thinking"
            + ("_wo_bug_understanding" if not with_bug_understanding else "")
            + ("_wo_actions" if not with_actions else "")
            + "_logs"
        ),
        f"{now_time_str}.log",
    )
    _ensure_parent_dir(log_file)
    logger.add(
        log_file,
        format="{time} | {level} | {file}:{line} | {message}",
        level="DEBUG",
    )

    logger.info(
        f"args: file_to_think={file_to_think}, model={model_type}, language={language}"
    )
    client, model = model_factory(model_type, api_key)
    system_prompt = system_prompt_factory(language)
    thinking_prompt = debug_knowledge_prompt_factory(language)

    training_dataset_path = os.path.join(
        dataset_base_path, language, file_to_think + ".json"
    )
    result_dataset_path = os.path.join(
        result_base_path,
        language,
        model_type,
        (
            file_to_think
            + "_thinking"
            + ("_wo_bug_understanding" if not with_bug_understanding else "")
            + ("_wo_actions" if not with_actions else "")
            + ".json"
        ),
    )

    _ensure_parent_dir(result_dataset_path)

    with open(training_dataset_path, "r") as f:
        dataset: Dataset = json.load(f)

    # Merge any existing results upfront so we skip entries already processed
    dataset = _merge_existing_results(dataset, result_dataset_path)

    # Safety: avoid infinite loop; allow a few passes to retry transient failures
    max_passes = 3
    for pass_no in range(1, max_passes + 1):
        logger.info(f"Processing pass {pass_no}/{max_passes}")
        progress_made = False

        for key, item in _dataset_iter(dataset):
            if "debug_strategy" in item:
                logger.debug(
                    f"Entry {key} already has debug_strategy, skipping"
                )
                continue

            if with_actions:
                _generate_actions_if_needed(item, language)

            prompt = thinking_prompt(item, with_bug_understanding, with_actions)

            try:
                logger.info(f"Requesting response for entry {key}")
                logger.debug(f"Prompt for entry {key}: {prompt}")
                response = client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                    stream=False,
                )

                reply = response.choices[0].message.content
                logger.debug(f"Raw response for entry {key}: {reply}")
            except Exception as e:
                logger.error(
                    f"Failed to generate response for entry {key}: {e}"
                )
                continue

            bug_understanding, debug_strategy = _parse_reply(
                reply, with_bug_understanding
            )
            item["bug_understanding"] = bug_understanding
            item["debug_strategy"] = debug_strategy
            _dataset_set(dataset, key, item)
            progress_made = True

            # Persist after each item to allow interruption/resume
            with open(result_dataset_path, "w") as rf:
                json.dump(dataset, rf, indent=4)

        if _all_have_field(dataset, "debug_strategy"):
            logger.info("All entries now have debug_strategy. Finishing early.")
            break
        if not progress_made:
            logger.warning(
                "No progress made in this pass; stopping to avoid infinite loop."
            )
            break

    logger.info(f"Result dataset saved to {result_dataset_path}")
    return result_dataset_path


def main():
    args = arg_parse()
    generate_debug_knowledge(
        file_to_think=args.file_to_think,
        model_type=args.model,
        api_key=args.api_key,
        language=args.language,
        dataset_base_path=args.dataset_base_path,
        result_base_path=args.result_base_path,
        logfile_base_path=args.logfile_base_path,
        with_bug_understanding=(args.with_bug_understanding == "True"),
        with_actions=(args.with_actions == "True"),
    )


if __name__ == "__main__":
    main()
