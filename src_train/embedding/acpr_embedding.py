import json
import ast
import os
import sys
from typing import Any, Dict, List, Optional

from loguru import logger

try:
    import torch
    from transformers import AutoTokenizer, AutoModel
except Exception:
    torch = None  # type: ignore
    AutoTokenizer = AutoModel = None  # type: ignore

pwd = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(pwd, ".."))

from utils.trace_py import get_executed_lines

tokenizer = None
model = None
device = None


def load_model(model_name: str = "Salesforce/codet5p-220m-py", token: Optional[str] = None) -> None:
    """Lazy-load a small local encoder model for code/text embedding."""
    global tokenizer, model, device

    os.environ["TOKENIZERS_PARALLELISM"] = "false"

    if model is None and tokenizer is None:
        if AutoTokenizer is None or torch is None:
            raise RuntimeError(
                "transformers/torch not available. Please install to enable local embeddings."
            )
        logger.info("Loading local embedding model and tokenizer...")
        try:
            tokenizer = AutoTokenizer.from_pretrained(model_name, token=token)
            model = AutoModel.from_pretrained(model_name, token=token)
            model.eval()
            device = (
                torch.device("cuda") if torch.cuda.is_available() else torch.device("cpu")
            )
            model.to(device)
        except Exception as e:
            logger.error(f"Error loading model: {e}")
            raise


def extract_ast_structure(code: str) -> str:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return "SyntaxError"

    def _simplify(node: ast.AST | Any) -> str:
        if isinstance(node, ast.AST):
            node_type = type(node).__name__
            children = [_simplify(child) for child in ast.iter_child_nodes(node)]
            return f"{node_type}({', '.join(children)})" if children else node_type
        return ""

    return _simplify(tree)


def get_code_embedding(text: str) -> List[float]:
    load_model()
    assert tokenizer is not None and model is not None and device is not None
    inputs = tokenizer(
        text, return_tensors="pt", truncation=True, padding=True, max_length=512
    ).to(device)
    with torch.no_grad():  # type: ignore
        outputs = model.encoder(**inputs)  # type: ignore
        embedding = outputs.last_hidden_state.mean(dim=1).squeeze().cpu().tolist()  # type: ignore
    return embedding  # type: ignore[return-value]


def get_description_embedding(description: str, openai_key: str) -> List[float]:
    # Use OpenAI client per requirements (openai>=1.x)
    from openai import OpenAI

    client = OpenAI(api_key=openai_key)
    resp = client.embeddings.create(model="text-embedding-3-small", input=description)
    return list(resp.data[0].embedding)


def acpr_embedding(input_path: str, openai_key: str) -> str:
    """Generate embeddings for ACPR knowledge base entries.

    Returns the path of the embeddings JSON file.
    """

    logger.info(f"Generating embedding for {input_path}...")
    output_path = input_path.replace(".json", "_embeddings.json")

    embeddings: Dict[str, Dict[str, List[float]]] = {}
    if os.path.exists(output_path):
        logger.info(f"Loading existing embeddings from {output_path}...")
        try:
            embeddings = json.load(open(output_path, "r", encoding="utf-8"))
        except Exception:
            logger.warning("Failed to load existing embeddings, starting fresh.")
            embeddings = {}

    with open(input_path, "r", encoding="utf-8") as f:
        data_list: List[Dict[str, Any]] = json.load(f)

    # Precompute AST/executed lines
    for i, item in enumerate(data_list):
        key = str(i)
        if key in embeddings:
            continue
        code = (item.get("imports", "") + "\n" + item.get("buggy_code", "")).strip()
        ast_structure = extract_ast_structure(code)
        input_str = (item.get("input", "") or "").strip().strip("\n")
        executed = "\n".join(get_executed_lines(code, input_str))
        item["ast_structure"] = ast_structure
        item["executed_lines"] = executed

    # Compute vector embeddings and persist incrementally
    for i, item in enumerate(data_list):
        key = str(i)
        if key in embeddings:
            continue
        try:
            ast_embedding = get_code_embedding(item.get("ast_structure", ""))
            executed_lines_embedding = get_code_embedding(item.get("executed_lines", ""))
            description_embedding = get_description_embedding(item.get("description", ""), openai_key)
        except Exception as e:
            logger.error(f"Embedding failed for item {i}: {e}")
            continue
        embeddings[key] = {
            "ast_embedding": ast_embedding,
            "executed_lines_embedding": executed_lines_embedding,
            "description_embedding": description_embedding,
        }
        try:
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(embeddings, f, indent=4)
        except Exception as e:
            logger.error(f"Error writing to {output_path}: {e}")
            raise

    logger.info(f"Embeddings saved to {output_path}")
    return output_path


if __name__ == "__main__":
    print(get_executed_lines("x = 1\nprint('Done!')", ""))
