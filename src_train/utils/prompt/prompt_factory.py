import sys
import os

pwd = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(pwd, ".."))

from prompt.java_prompt import (
    java_debug_knowledge_prompt,
    java_validate_repair_prompt,
    java_validate_understanding_prompt,
    java_fetch_repaired_code,
)
from prompt.python_prompt import (
    python_debug_knowledge_prompt,
    python_validate_repair_prompt,
    python_validate_understanding_prompt,
    python_fetch_repaired_code,
)


def debug_knowledge_prompt_factory(language: str):
    """Return the language-specific debug knowledge prompt builder."""
    if language == "python":
        return python_debug_knowledge_prompt
    elif language == "java":
        return java_debug_knowledge_prompt
    else:
        raise ValueError(f"Unknown dataset: {language}.")


def system_prompt_factory(language: str):
    """Return a concise system prompt by language."""
    if language == "python":
        return "You are an excellent python programmer!"
    elif language == "java":
        return "You are an excellent java programmer!"
    else:
        raise ValueError(f"Unknown dataset: {language}.")


def validate_prompt_factory(language: str):
    """Return (understanding_prompt_fn, repair_prompt_fn) for a language."""
    if language == "python":
        return python_validate_understanding_prompt, python_validate_repair_prompt
    elif language == "java":
        return java_validate_understanding_prompt, java_validate_repair_prompt
    else:
        raise ValueError(f"Unknown dataset: {language}.")


def code_fetcher_factory(language: str):
    """Return the reply->code extractor function for a language."""
    if language == "python":
        return python_fetch_repaired_code
    elif language == "java":
        return java_fetch_repaired_code
    else:
        raise ValueError(f"Unknown dataset: {language}.")
