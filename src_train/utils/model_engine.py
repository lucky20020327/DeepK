from typing import Tuple
from openai import OpenAI


def model_factory(model_type: str, api_key: str) -> Tuple[OpenAI, str]:
    if model_type == "deepseek":
        client = OpenAI(
            api_key=api_key,
            base_url="https://api.deepseek.com",
        )
        model_version = "deepseek-chat"
    elif model_type == "openai":
        raise NotImplementedError(
            "Use 'gpt-4o' for OpenAI; plain 'openai' is not supported."
        )
    elif model_type == "qwen":
        client = OpenAI(
            api_key=api_key,
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        )
        model_version = "qwen-max"
    elif model_type == "llama8b":
        client = OpenAI(
            api_key=api_key,
            base_url="https://api.llmapi.com/",
        )
        model_version = "llama3.1-8b"
    elif model_type == "o1-mini":
        client = OpenAI(api_key=api_key)
        model_version = "o1-mini"
    elif model_type == "gpt-4o":
        client = OpenAI(api_key=api_key)
        model_version = "gpt-4o"
    else:
        raise ValueError(f"Invalid model_type: {model_type}")

    return client, model_version
