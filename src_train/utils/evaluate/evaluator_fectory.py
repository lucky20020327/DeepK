import sys
import os

pwd = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(pwd, ".."))

from evaluate.acpr_validate import acpr_run_validation
from evaluate.defects4j_validate import defects4j_run_validation


def evaluator_factory(language: str):
    """
    Factory function to create an evaluator based on the problem type.
    """
    if language == "python":
        return acpr_run_validation
    elif language == "java":
        return defects4j_run_validation
    else:
        raise ValueError(f"Unknown dataset: {language}.")
