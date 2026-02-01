def python_debug_knowledge_prompt(
    item: dict, with_bug_understanding: bool = True, with_actions: bool = True
):
    prompt = """Here I have a buggy code snippet that I need to fix. 
The code is expected to do the following task:
### Task
```plaintext
{task}
```
The input is 
```plaintext
{input}
```
and the expected output is 
```plaintext
{output}
```.
But the actual output is 
```plaintext
{actual_output}
```.
### Buggy Code Snippet
```python
{buggy_code}
```
### Fixed Code Snippet
```python
{fixed_code}
```
"""
    if with_actions:
        prompt += """The code can be fixed by taking the following actions:
### Actions
```python
{actions}
```
You can refer to these actions when you are analyzing the bug.
"""
    prompt += """Now I need you tell me if you are given the buggy code snippet, the input, the expected output and the actual output, how would you analyze the code to find the bug?""" 
    prompt += (
        "\n"
        + """Only the thought process is needed, no need to provide the fixed code.
Output your answer in the following format:"""
    )
    if with_bug_understanding:
        prompt += (
            "\n"
            + """### Bug Understanding
```plaintext
{{Your understanding of the bug}}
```"""
        )
    prompt += (
        "\n"
        + """### Debugging Thought
```plaintext
{{Your debugging thought process}}
```"""
    )
    if with_actions:
        prompt = prompt.format(
            buggy_code=item["buggy_code"],
            fixed_code=item["oracle_code"],
            task=item["description"],
            input=item["input"].strip("\n").strip(),
            output=item["output"].strip("\n").strip(),
            actual_output=item["actual_output"].strip("\n").strip(),
            actions=item["actions"],
        )
    else:
        prompt = prompt.format(
            buggy_code=item["buggy_code"],
            fixed_code=item["oracle_code"],
            task=item["description"],
            input=item["input"].strip("\n").strip(),
            output=item["output"].strip("\n").strip(),
            actual_output=item["actual_output"].strip("\n").strip(),
        )
    return prompt


def python_validate_understanding_prompt(item: dict):
    return """Here I have a buggy code snippet that I need to fix. 
The code is expected to do the following task:
### Task
```plaintext
{task}
```
The input is 
```plaintext
{input}
```
and the expected output is 
```plaintext
{output}
```.
But the actual output is 
```plaintext
{actual_output}
```.
### Buggy Code Snippet
```python
{buggy_code}
```
Please understand the code and give me your analysis about the bug.""".format(
        buggy_code=item["buggy_code"],
        task=item["description"],
        input=item["input"].strip("\n").strip(),
        output=item["output"].strip("\n").strip(),
        actual_output=item["actual_output"].strip("\n").strip(),
    )


def python_validate_repair_prompt():
    return """Based on the analysis, please fix the bug.
Please do as little modification as possible.
Output your repaired code snippet in the following format:
### Repaired Code:
```python
{{code}}
```"""


def python_fetch_repaired_code(reply: str):
    return reply.split("```python")[-1].split("```")[0].strip()
