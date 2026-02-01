import random
from typing import Dict, List, Sequence

import numpy as np
from sklearn.metrics.pairwise import cosine_similarity


def fetch_samples(
    test_entry: Dict,
    train_dataset: Sequence[Dict],
    example_number: int = 3,
    sample_strategy: str = "random",
) -> List[Dict]:
    """Fetch similar samples from train_dataset.

    - random: uniform sampling of example_number items
    - rerank: rank by combined embedding similarity and return top example_number
    """
    if not train_dataset:
        return []

    if sample_strategy == "random":
        if len(train_dataset) <= example_number:
            return list(train_dataset)
        return random.sample(list(train_dataset), example_number)
    elif sample_strategy == "rerank":
        ranked = rerank_samples(test_entry, list(train_dataset))
        return ranked[:example_number]
    else:
        raise ValueError(f"Invalid sample_strategy: {sample_strategy}")


# RRF
# set the hyper-parameter to be 60, 30, 30 to weeken the influence of the first rank, which is task description similarity
def calculate_rrf_score(ranks: List[int], cs: List[int] = [60, 50, 40]) -> float:
    assert len(ranks) == len(cs)
    return float(sum(1 / (rank + c) for rank, c in zip(ranks, cs)))


def get_embedding_similarity(test_embedding: List[float], train_embeddings: List[List[float]]):
    return cosine_similarity([test_embedding], train_embeddings)[0]


def rerank_samples(test_entry: Dict, train_samples: List[Dict]) -> List[Dict]:
    features = ["description_embedding", "executed_lines_embedding", "ast_embedding"]
    # collect similarities index rankings per feature
    ranks_per_feature: List[np.ndarray] = []
    valid_indices = list(range(len(train_samples)))
    for feature_name in features:
        test_embedding = test_entry.get(feature_name)
        if not isinstance(test_embedding, list):
            continue
        train_embeddings = [s.get(feature_name) for s in train_samples]
        indices = [i for i, e in enumerate(train_embeddings) if isinstance(e, list)]
        if not indices:
            continue
        sims = get_embedding_similarity(
            test_embedding, [train_embeddings[i] for i in indices]
        )
        # Map back to full space with inf for missing
        full = np.full(len(train_samples), -np.inf)
        full[np.array(indices, dtype=int)] = sims
        # argsort descending
        ranks = np.argsort(-full)
        ranks_per_feature.append(ranks)
    if not ranks_per_feature:
        return train_samples

    # compute RRF scores using position of each index in each ranking
    rrf_scores: List[float] = []
    for idx in range(len(train_samples)):
        positions: List[int] = []
        for ranks in ranks_per_feature:
            # position of idx in ranks
            pos = int(np.where(ranks == idx)[0][0]) if idx in ranks else 10**9
            positions.append(pos)
        rrf_scores.append(calculate_rrf_score(positions))

    order = np.argsort(-np.array(rrf_scores))
    return [train_samples[i] for i in order]
