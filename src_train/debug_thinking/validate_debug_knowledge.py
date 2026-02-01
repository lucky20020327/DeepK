# validate the correct thinking in the training data

import os
import simplejson as json
import datetime
import traceback
import argparse

from openai import OpenAI
from loguru import logger

import sys

pwd = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(pwd, ".."))
from utils.evaluate.evaluator_fectory import evaluator_factory
from utils.model_engine import model_factory
from utils.prompt.prompt_factory import (
    system_prompt_factory,
    validate_prompt_factory,
    code_fetcher_factory,
)


def arg_parse():
    parser = argparse.ArgumentParser(description="validate correct debug thinking")
    parser.add_argument(
        "--file_to_validate",
        type=str,
        required=True,
        help="Name of file to validate",
    )
    parser.add_argument(
        "--model",
        type=str,
        default="deepseek",
        choices=["deepseek", "qwen", "llama8b", "o1-mini", "gpt-4o"],
        help="Model to use",
    )
    parser.add_argument(
        "--api_key",
        type=str,
        required=True,
        help="API key for the model",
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


def validate_debug_knowledge(
    *,
    file_to_validate: str,
    model_type: str,
    api_key: str,
    language: str,
    dataset_base_path: str,
    result_base_path: str,
    logfile_base_path: str = "./logs",
    with_bug_understanding: bool = True,
    with_actions: bool = True,
) -> str:

    now_time_str = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    # Set up logging
    logger.remove()
    logger.add(
        sys.stdout,
        format="{time} | {level} | {file}:{line} | {message}",
        level="INFO",
    )
    log_dir = os.path.join(
        logfile_base_path,
        language,
        file_to_validate,
        model_type,
        (
            f"validate_correct_thinking"
            + ("_wo_bug_understanding" if not with_bug_understanding else "")
            + ("_wo_actions" if not with_actions else "")
            + "_logs"
        ),
    )
    os.makedirs(log_dir, exist_ok=True)
    logger.add(
        os.path.join(log_dir, f"{now_time_str}.log"),
        format="{time} | {level} | {file}:{line} | {message}",
        level="DEBUG",
    )

    logger.info(
        f"args: file_to_validate={file_to_validate}, model={model_type}, language={language}"
    )
    client, model = model_factory(model_type, api_key)
    system_prompt = system_prompt_factory(language)
    action_prompt_generator, repair_prompt_generator = validate_prompt_factory(language)
    code_fetcher = code_fetcher_factory(language)
    run_validation = evaluator_factory(language)

    training_dataset_path = os.path.join(
        result_base_path,
        language,
        model_type,
        (
            file_to_validate
            + "_thinking"
            + ("_wo_bug_understanding" if not with_bug_understanding else "")
            + ("_wo_actions" if not with_actions else "")
            + ".json"
        ),
    )
    result_dataset_path = os.path.join(
        result_base_path,
        language,
        model_type,
        (
            file_to_validate
            + "_thinking"
            + ("_wo_bug_understanding" if not with_bug_understanding else "")
            + ("_wo_actions" if not with_actions else "")
            + "_validated.json"
        ),
    )
    os.makedirs(os.path.dirname(result_dataset_path), exist_ok=True)

    with open(training_dataset_path, "r") as f:
        training_data = json.load(f)

        # load the results existing
        for i_id, item in enumerate(
            training_data.items()
            if isinstance(training_data, dict)
            else enumerate(training_data)
        ):
            if isinstance(item, tuple):
                file_name, item = item
            if os.path.exists(result_dataset_path):
                with open(result_dataset_path, "r") as f:
                    correct_training_data = json.load(f)
                if isinstance(correct_training_data, dict):
                    if file_name in correct_training_data:
                        logger.debug(f"load {file_name} from result_dataset_path")
                        item = correct_training_data[file_name]
                        training_data[file_name] = item
                else:
                    if i_id < len(correct_training_data):
                        logger.debug(f"load {i_id} from result_dataset_path")
                        item = correct_training_data[i_id]
                        training_data[i_id] = item

        for i_id, item in enumerate(
            training_data.items()
            if isinstance(training_data, dict)
            else enumerate(training_data)
        ):
            if isinstance(item, tuple):
                i_id, item = item

            if "correct_thinking" in item:
                logger.debug(f"Entry {i_id} already has correct_thinking, skipping")
                continue
            messages = []
            # Get the debugging analysis for the test entry
            messages.extend(
                [
                    {
                        "role": "system",
                        "content": system_prompt,
                    },
                    {
                        "role": "user",
                        "content": action_prompt_generator(item),
                    },
                ]
            )

            messages.append({"role": "assistant", "content": item["debug_strategy"]})
            # Get the repaired code for the train entry
            messages.append({"role": "user", "content": repair_prompt_generator()})
            logger.info(
                f"Requesting response for entry {i_id}, prompt: {json.dumps(messages, indent=4)}"
            )
            try:
                response = client.chat.completions.create(
                    model=model, messages=messages, stream=False
                )
                repair_reply = response.choices[0].message.content
                logger.info(f"item: {i_id}, repair_reply: {repair_reply}")
            except Exception as e:
                logger.error(f"Failed to generate repair_reply for entry {i_id}: {e}")
                continue
            try:
                repaired_code = code_fetcher(repair_reply)
                logger.info(f"item: {i_id}, repaired_code: {repaired_code}")
                item["repaired_code"] = repaired_code
            except:
                logger.error("Can not extract repaired code from repair_reply")
                item["repaired_code"] = repair_reply

            repaired_results_bool = False
            repaired_results_content = "default no result"

            try:
                logger.info(
                    "Testing repaired code {} in {}".format(i_id, training_dataset_path)
                )
                repaired_results_bool, repaired_results_content = run_validation(
                    repaired_code,
                    item,
                    os.path.join(
                        os.path.dirname(result_dataset_path),
                        f"validate_patch",
                        str(i_id),
                    ),
                    os.path.join(dataset_base_path, language),
                    "WARNING",
                )
            except Exception as e:
                logger.error(
                    "Error in testing repaired code {} in {}".format(
                        i_id, training_dataset_path
                    )
                )
                logger.error(e)
                logger.error(traceback.format_exc())

            if repaired_results_bool:
                logger.info(
                    "Repaired code {} in {} is correct.".format(
                        i_id, training_dataset_path
                    )
                )
            else:
                logger.error(
                    "Repaired code {} in {} is incorrect.".format(
                        i_id, training_dataset_path
                    )
                )
            item["correct_thinking"] = repaired_results_bool
            item["repaired_code_result"] = repaired_results_content

            with open(result_dataset_path, "w") as f:
                json.dump(training_data, f, default=str, indent=4)
        logger.info(
            f"Correct thinking validated training data saved to {result_dataset_path}"
        )
    return result_dataset_path


def main():
    args = arg_parse()
    validate_debug_knowledge(
        file_to_validate=args.file_to_validate,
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
