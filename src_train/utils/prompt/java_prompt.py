def java_debug_knowledge_prompt(item: dict, with_bug_understanding: bool = True):
    prompt = """Here I have a buggy code snippet that I need to fix. 
### Buggy Code Snippet
```java
{buggy_code}
```
The code can be fixed by taking the following actions:
### Actions
```json
{actions}
```
The fixed code is:
### Fixed Code Snippet
```java
{oracle_code}
```
Now I need you tell me if you are given the buggy code snippet, how would you analyze the code to find the bug?"""
    if with_bug_understanding:
        prompt += (
            "\n"
            + """Note that the bug can be fixed by taking the actions listed above, so you should first understand what the bug is."""
        )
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
    prompt = prompt.format(
        buggy_code=item["buggy_code"],
        actions=item["actions"],
        oracle_code=item["oracle_code"],
    )
    return prompt


def java_validate_understanding_prompt(item: dict):
    return """Here I have a buggy code snippet that I need to fix. 
### Buggy Code Snippet
```java
{buggy_code}
```
Please understand the code and give me your analysis about the bug.""".format(
        buggy_code=item["buggy_code"],
    )


def java_validate_repair_prompt():
    return """Based on the analysis, please fix the bug.
Please do as little modification as possible.
Output your repaired code snippet in the following format:
### Repaired Code:
```java
{{code}}
```"""


def java_fetch_repaired_code(reply: str):
    return reply.split("```java")[-1].split("```")[0].strip()
