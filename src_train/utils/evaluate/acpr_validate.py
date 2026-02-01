import ast
import simplejson as json
from typing import *
import code
import os
import re
import signal
import datetime
import traceback
import xlsxwriter
import matplotlib.pyplot as plt
import numpy as np
import sys
import subprocess
from sys import stdin


from io import StringIO
from loguru import logger


# Define the signal handler
def timeout_handler(signum, frame):
    raise TimeoutError("The operation timed out!")


def acpr_run_validation(
    patch: str,
    item: dict,
    file_to_store_patch: str,
    dataset_folder: str,
    log_level="ERROR",
):
    """
    Input:
        - args: the arguments for the program
        - patch: the patch content. i.e. the current version of fixed code of item
        - item: the item being fixed
        - file_to_store_patch: the path to store the patch
        - dataset_folder: the folder where the dataset is located
        - log_level: the log level for the logger, default is "ERROR"
    Output:
        - True if the validation is successful, False otherwise
        - The feedback message for the validation
    """

    if log_level == "ERROR":
        log_func = logger.error
    elif log_level == "WARNING":
        log_func = logger.warning
    else:
        raise ValueError("Invalid log level.")

    input_str = item["input"]
    output_str = item["output"]

    # The code snippet to be tested
    if "imports" in item:
        code_to_test = item["imports"] + "\n" + patch
    else:
        code_to_test = patch

    # Execute the program
    # Execute the code snippet
    try:
        result = subprocess.run(
            ["python3", "-c", code_to_test],
            input=input_str,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=1,
            text=True,
        )
    except Exception as e:
        log_func("Error in executing the code snippet.")
        log_func(e)
        log_func(traceback.format_exc())

        return False, e
    except SystemExit:
        logger.info("The code snippet called sys.exit().")
        return False, "The code snippet called sys.exit()."

    if result.returncode != 0:
        error_msg = result.stderr
        error_msg = error_msg.strip().strip("\n")
        log_func("Error in executing the code snippet.")

        # match "File \"<string>\", line (.*)" in the error message
        # if matched, extract the line number and append the corresponding line in the code snippet

        error_msg_lines = error_msg.split("\n")
        code_lines = code_to_test.split("\n")
        error_msg_lines_with_code_line = []
        for line in error_msg_lines:
            error_msg_lines_with_code_line.append(line)
            match = re.search(r"File \"<string>\", line (\d+)", line)
            if match:
                line_number = int(match.group(1))
                error_msg_lines_with_code_line.append(code_lines[line_number - 1])
        error_msg = "\n".join(error_msg_lines_with_code_line)
        log_func(error_msg)

        return False, error_msg

    output = result.stdout
    output = output.strip().strip("\n")
    output_str = output_str.strip().strip("\n")

    if output != output_str:
        log_func("Output mismatch.")
        log_func("Expected output:")
        log_func(output_str)
        log_func("Actual output:")
        log_func(output)
        return False, "Output mismatch, expected: {}, actual: {}".format(
            output_str, output
        )

    return True, output


if __name__ == "__main__":
    pass
