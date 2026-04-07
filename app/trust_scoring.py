"""
Trust scoring for sources - assigns reliability scores based on source type and evidence consensus.
"""

from collections import Counter
from app.schemas import EvidenceItem


# Base trust scores by source type
SOURCE_TRUST_WEIGHTS = {
    "PubMed": 0.95,      # Peer-reviewed scientific literature
    "Wikipedia": 0.70,   # Curated general knowledge
    "Google Scholar": 0.90,
    "arXiv": 0.85,       # Preprints with scientific rigor
    "News": 0.60,        # News sources (variable reliability)
    "Social Media": 0.20, # Low trust
    "Unknown": 0.50,     # Default
}


def calculate_source_trust(evidence: list[EvidenceItem]) -> float:
    """
    Calculate overall trust score for evidence collection.
    
    Considers:
    1. Base trust of individual sources
    2. Consensus - repeated mentions increase trust
    3. Diversity - sources from different types is good
    """
    if not evidence:
        return 0.0
    
    # Calculate average base trust
    trust_scores = []
    source_counts = Counter()
    
    for item in evidence:
        base_trust = SOURCE_TRUST_WEIGHTS.get(item.source, SOURCE_TRUST_WEIGHTS["Unknown"])
        trust_scores.append(base_trust)
        source_counts[item.source] += 1
    
    # Boost trust if multiple sources agree
    consensus_bonus = min(len(source_counts) / 3.0, 0.2)  # Max +0.2 for diversity
    
    avg_trust = sum(trust_scores) / len(trust_scores) if trust_scores else 0.0
    final_trust = min(avg_trust + consensus_bonus, 1.0)
    
    return round(final_trust, 3)


def assign_evidence_trust_scores(evidence: list[EvidenceItem]) -> list[EvidenceItem]:
    """
    Assign individual trust scores to each evidence item.
    """
    source_counts = Counter(e.source for e in evidence)
    
    for item in evidence:
        base_trust = SOURCE_TRUST_WEIGHTS.get(item.source, SOURCE_TRUST_WEIGHTS["Unknown"])
        
        # Repetition slightly reduces unique trust factor
        count = source_counts[item.source]
        repetition_factor = 1.0 - (0.05 * (count - 1))  # Diminishing returns
        
        item.trust_score = round(base_trust * repetition_factor, 3)
    
    return evidence


def extract_entities(snippet: str) -> set[str]:
    """
    Simple entity extraction from snippet.
    Light version: just extract capitalized words (named entities).
    """
    words = snippet.split()
    entities = set()
    
    for word in words:
        # Remove punctuation and check if capitalized
        clean_word = ''.join(c for c in word if c.isalnum() or c == "'")
        if clean_word and clean_word[0].isupper() and len(clean_word) > 2:
            entities.add(clean_word.lower())
    
    return entities


def build_entity_graph(evidence: list[EvidenceItem]) -> dict:
    """
    Build a simple entity relationship graph from evidence.
    
    Light version: 
    - Nodes are entities (extracted from evidence)
    - Edges represent co-occurrence in same snippet
    - Edge weights = shared trust score
    """
    graph = {
        "nodes": {},
        "edges": [],
    }
    
    all_entities = {}
    
    for item in evidence:
        entities = extract_entities(item.snippet + " " + item.title)
        for entity in entities:
            if entity not in all_entities:
                all_entities[entity] = {
                    "sources": [],
                    "count": 0,
                    "trust": item.trust_score
                }
            all_entities[entity]["sources"].append(item.source)
            all_entities[entity]["count"] += 1
    
    # Add nodes
    for entity, info in all_entities.items():
        graph["nodes"][entity] = {
            "frequency": info["count"],
            "trust": round(sum(source_counts for source_counts in [info["trust"]]) / max(info["count"], 1), 3),
            "sources": list(set(info["sources"]))
        }
    
    # Add edges for co-occurring entities (simplified)
    entity_list = list(all_entities.keys())
    for i, e1 in enumerate(entity_list):
        for e2 in entity_list[i+1:]:
            # Edge weight based on how often they appear together
            graph["edges"].append({
                "from": e1,
                "to": e2,
                "weight": 0.5  # Light version: fixed weight
            })
    
    return graph
