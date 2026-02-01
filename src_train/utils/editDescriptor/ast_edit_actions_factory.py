import os
import sys

pwd = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(pwd, ".."))  # add parent directory to path

from editDescriptor.py_ast_edit_actions import get_actions_in_nl_py
from editDescriptor.java_ast_edit_actions import get_actions_in_nl_java

def get_actions_in_nl_factory(dataset: str):
    """
    Factory function to get the appropriate action extraction function based on the dataset.
    Args:
        dataset (str): The name of the dataset.
    Returns:
        function: The action extraction function for the specified dataset.
    """
    if dataset == "defects4j":
        return get_actions_in_nl_java
    elif dataset == "acpr" or dataset == "atcoder":
        return get_actions_in_nl_py
    else:
        raise ValueError(f"Unsupported dataset: {dataset}")
