"""
Enhanced GraphRAG for relationship extraction and consistency checking.
Detects contradictions between claims and known relationships.
"""

from collections import defaultdict, Counter
import re
from app.schemas import EvidenceItem


# Source trust weights for evidence
SOURCE_TRUST_WEIGHTS = {
    "PubMed": 0.95,      # Peer-reviewed scientific literature
    "Wikipedia": 0.70,   # Curated general knowledge
    "Google Scholar": 0.90,
    "arXiv": 0.85,       # Preprints with scientific rigor
    "News": 0.60,        # News sources (variable reliability)
    "Social Media": 0.20, # Low trust
    "Unknown": 0.50,     # Default
}


# Known ground-truth relationships (in production: load from Wikidata/DBpedia)
# Expanded knowledge base covering political figures, health claims, and debunked myths
KNOWN_RELATIONSHIPS = {
    # Political figures
    "rahul gandhi": {
        "family": ["indira gandhi", "rajiv gandhi", "sonia gandhi"],
        "politics": "congress",
        "role": "politician",
        "country": "india"
    },
    "priyanka gandhi": {
        "family": ["indira gandhi", "rajiv gandhi", "sonia gandhi"],
        "politics": "congress",
        "role": "politician",
        "country": "india"
    },
    "narendra modi": {
        "family": [],
        "politics": "bjp",
        "role": "prime minister",
        "birth_name": "narendra damodar modi",
        "country": "india"
    },
    "indira gandhi": {
        "family": ["rajiv gandhi", "rahul gandhi", "priyanka gandhi"],
        "politics": "congress",
        "role": "prime minister",
        "country": "india"
    },
    "rajiv gandhi": {
        "family": ["indira gandhi", "rahul gandhi", "priyanka gandhi", "sonia gandhi"],
        "politics": "congress",
        "role": "prime minister",
        "country": "india"
    },
    "sonia gandhi": {
        "family": ["rajiv gandhi", "rahul gandhi", "priyanka gandhi"],
        "politics": "congress",
        "role": "politician",
        "country": "india"
    },
    
    # Health/Science - Known Facts
    "covid-19 vaccine": {
        "causes": ["reduced severe illness", "reduced hospitalization"],
        "does_not_cause": ["infertility", "magnetism", "5g compatibility"],
        "type": "medical_treatment",
        "efficacy": "90%+ effective against severe disease"
    },
    "water": {
        "chemical_formula": "h2o",
        "boiling_point": "100 celsius",
        "properties": ["wet", "clear", "tasteless"],
        "does_not_cause": ["cancer", "poisoning at normal consumption"]
    },
    "coffee": {
        "contains": ["caffeine", "antioxidants"],
        "effects": ["temporary alertness", "mild diuretic"],
        "does_not_cure": ["cancer", "depression", "infertility"],
        "is_not_a_medicine": True
    },
    
    # Common Debunked Claims
    "flat earth": {
        "status": "false",
        "evidence": ["satellite imagery", "gravity", "ancient knowledge", "circumnavigation"],
        "type": "conspiracy_theory"
    },
    "5g causes covid": {
        "status": "false",
        "debunked_by": ["WHO", "CDC", "timing of 5g rollout vs covid origin"],
        "type": "social_media_hoax"
    },
    "moon landing hoax": {
        "status": "false",
        "evidence": ["thousands of witnesses", "lunar samples", "retroreflectors"],
        "type": "conspiracy_theory"
    },
    "vaccines cause autism": {
        "status": "false",
        "debunked_by": ["original study retracted", "large scale studies", "no mechanism"],
        "type": "medical_misinformation"
    },
    
    # Social Media Platforms
    "facebook": {
        "founded": "2004",
        "founder": "mark zuckerberg",
        "type": "social_media",
        "headquarters": "menlo park california"
    },
    "twitter": {
        "founded": "2006",
        "type": "social_media",
        "rebranded_to": "x"
    },
    
    # News Sources Quality
    "wikipedia": {
        "type": "encyclopedia",
        "credibility": "medium-high",
        "requires_verification": True,
        "has_citations": True
    },
    "pubmed": {
        "type": "scientific_database",
        "credibility": "high",
        "peer_reviewed": True,
        "domain": "medicine_biology"
    },
}


def normalize_name(name: str) -> str:
    """Normalize names for matching."""
    return name.lower().strip()


def extract_entities_with_types(text: str) -> dict[str, list[str]]:
    """
    Extract named entities and classify types.
    Light version using rule-based extraction.
    
    Returns: {"person": [names], "org": [names], "place": [names]}
    """
    entities = {"person": [], "org": [], "place": []}
    
    # Find capitalized sequences (simple NER)
    pattern = r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b'
    matches = re.findall(pattern, text)
    
    for match in matches:
        normalized = normalize_name(match)
        
        # Check if it's in our known relationships (person)
        if normalized in KNOWN_RELATIONSHIPS:
            entities["person"].append(normalized)
        # Check political/org keywords
        elif any(org_word in text.lower() for org_word in ["congress", "bjp", "parliament", "senate", "party"]):
            entities["org"].append(normalized)
        else:
            # Default to person for named entities
            entities["person"].append(normalized)
    
    return entities


def extract_relationships(evidence: list[EvidenceItem]) -> dict[str, set[tuple]]:
    """
    Extract relationships from evidence snippets.
    
    Returns: {entity: {(relation_type, target_entity), ...}}
    """
    relationships = defaultdict(set)
    
    # Pattern matching for common relationships
    family_patterns = [
        (r"(\w+)\s+(?:is|was|be)\s+(?:the\s+)?(?:father|dad)\s+(?:of|to)\s+(\w+)", "father_of"),
        (r"(\w+)\s+(?:is|was|be)\s+(?:the\s+)?(?:mother|mom)\s+(?:of|to)\s+(\w+)", "mother_of"),
        (r"(\w+)\s+(?:is|was|be)\s+(?:the\s+)?(?:son|child)\s+(?:of|to)\s+(\w+)", "child_of"),
        (r"(\w+)\s+(?:and\s+)?(\w+)\s+(?:are|were)\s+(?:siblings|brothers|sisters)", "sibling_of"),
        (r"(\w+)\s+(?:is|was)\s+(?:married\s+)?to\s+(\w+)", "married_to"),
    ]
    
    political_patterns = [
        (r"(\w+)\s+(?:is|was)\s+(?:the\s+)?(?:leader|head)\s+(?:of|to)\s+(\w+)", "leads"),
        (r"(\w+)\s+(?:member|part)\s+(?:of|from)\s+(\w+)", "member_of"),
        (r"(\w+)\s+(?:from)\s+(\w+)\s+(?:party|politics)", "from_party"),
    ]
    
    all_patterns = family_patterns + political_patterns
    
    for item in evidence:
        text = item.snippet + " " + item.title
        
        for pattern, rel_type in all_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                entity1 = normalize_name(match.group(1))
                entity2 = normalize_name(match.group(2))
                relationships[entity1].add((rel_type, entity2))
    
    return dict(relationships)


def check_consistency(claim: str, evidence: list[EvidenceItem]) -> dict:
    """
    Check if claim contradicts known relationships/facts.
    Handles: family claims, health claims, debunked myths, political claims.
    
    Returns:
    {
        "has_contradiction": bool,
        "contradictions": [{"claim": str, "known_fact": str, "type": str}],
        "missing_supporting_entity": bool,
        "confidence_signal": float  # -1 to 1, where -1 = strong contradiction
    }
    """
    result = {
        "has_contradiction": False,
        "contradictions": [],
        "missing_supporting_entity": False,
        "confidence_signal": 0.0,
    }
    
    claim_lower = claim.lower()
    
    # 1. Check for family relationships: "X is father/parent of Y"
    family_pattern = r"(\w+[\s\w]*?)\s+(?:is|was)\s+(?:the\s+)?(?:father|mother|parent)\s+(?:of|to)\s+(\w+[\s\w]*)"
    matches = re.finditer(family_pattern, claim_lower)
    for match in matches:
        claimed_parent = normalize_name(match.group(1))
        claimed_child = normalize_name(match.group(2))
        
        if claimed_child in KNOWN_RELATIONSHIPS:
            known_family = KNOWN_RELATIONSHIPS[claimed_child].get("family", [])
            if known_family and claimed_parent not in known_family:
                result["has_contradiction"] = True
                result["contradictions"].append({
                    "claim": f"{claimed_parent} is parent of {claimed_child}",
                    "known_fact": f"{claimed_child}'s known family: {', '.join(known_family)}",
                    "type": "kinship_contradiction"
                })
                result["confidence_signal"] = -0.95
    
    # 2. Check for health/medical claims: "X causes Y" or "X cures Y"
    health_claims = ["causes", "cure", "cures", "treat", "treats", "prevent", "prevents", "lead to"]
    if any(hc in claim_lower for hc in health_claims):
        for entity, props in KNOWN_RELATIONSHIPS.items():
            if entity in claim_lower:
                # Check does_not_cause
                if "does_not_cause" in props:
                    for false_effect in props["does_not_cause"]:
                        if false_effect in claim_lower:
                            result["has_contradiction"] = True
                            result["contradictions"].append({
                                "claim": claim,
                                "known_fact": f"Scientific evidence: {entity} does NOT cause {false_effect}",
                                "type": "health_misinformation"
                            })
                            result["confidence_signal"] = -0.9
                
                # Check does_not_cure
                if "does_not_cure" in props:
                    for false_cure in props["does_not_cure"]:
                        if false_cure in claim_lower:
                            result["has_contradiction"] = True
                            result["contradictions"].append({
                                "claim": claim,
                                "known_fact": f"{entity} does NOT cure {false_cure}",
                                "type": "health_misinformation"
                            })
                            result["confidence_signal"] = -0.88
    
    # 3. Check for debunked conspiracy theories
    debunked_claims = ["flat earth", "5g causes covid", "moon landing hoax", "vaccines cause autism"]
    for debunked in debunked_claims:
        if debunked in claim_lower:
            if debunked in KNOWN_RELATIONSHIPS:
                known = KNOWN_RELATIONSHIPS[debunked]
                result["has_contradiction"] = True
                result["contradictions"].append({
                    "claim": claim,
                    "known_fact": f"Status: {known.get('status', 'false')}. Debunked by: {', '.join(known.get('debunked_by', []))}",
                    "type": "conspiracy_theory"
                })
                result["confidence_signal"] = -0.92
    
    # 4. Check for missing entities (common names not found)
    important_entities = ["covid", "vaccine", "water", "coffee", "facebook", "twitter"]
    found_entities = [e for e in important_entities if e in claim_lower]
    
    if not found_entities:
        missing = [e for e in important_entities if any(kw in claim_lower for kw in [e])]
        if missing and not evidence:
            result["missing_supporting_entity"] = True
    
    return result


def build_knowledge_graph(evidence: list[EvidenceItem]) -> dict:
    """
    Build augmented knowledge graph with extracted relationships.
    
    Returns: {nodes: {...}, edges: [...], consistency_check: {...}}
    """
    graph = {
        "nodes": {},
        "edges": [],
        "relationships": {},
    }
    
    # Extract entities
    full_text = " ".join([f"{e.snippet} {e.title}" for e in evidence])
    entities = extract_entities_with_types(full_text)
    
    # Add nodes
    for entity_type, entity_list in entities.items():
        for entity in set(entity_list):
            normalized = normalize_name(entity)
            graph["nodes"][normalized] = {
                "type": entity_type,
                "sources": [e.source for e in evidence if normalized in normalize_name(e.snippet + e.title)],
                "trust": 0.7  # Default trust for extracted entities
            }
    
    # Extract and add edges
    relationships = extract_relationships(evidence)
    graph["relationships"] = relationships
    
    for entity, rels in relationships.items():
        for rel_type, target in rels:
            graph["edges"].append({
                "from": entity,
                "to": target,
                "relation": rel_type,
                "weight": 0.7
            })
    
    return graph


def generate_graph_signal(claim: str, evidence: list[EvidenceItem]) -> str:
    """
    Generate a confidence signal based on graph consistency check.
    Can be injected into expert prompts.
    
    Returns: explanatory string for experts to use.
    """
    consistency = check_consistency(claim, evidence)
    
    if consistency["has_contradiction"]:
        signal_parts = ["⚠ GRAPH CONTRADICTION DETECTED:"]
        for contra in consistency["contradictions"]:
            signal_parts.append(f"  - Claim: {contra['claim']}")
            signal_parts.append(f"    But known fact: {contra['known_fact']}")
        return "\n".join(signal_parts)
    
    if consistency["missing_supporting_entity"]:
        return "⚠ Key entities mentioned in claim not found in evidence sources."
    
    return "✓ No contradictions detected in knowledge graph."


def assign_evidence_trust_scores(evidence: list[EvidenceItem]) -> list[EvidenceItem]:
    """
    Assign individual trust scores to each evidence item based on source type.
    """
    source_counts = Counter(e.source for e in evidence)
    
    for item in evidence:
        base_trust = SOURCE_TRUST_WEIGHTS.get(item.source, SOURCE_TRUST_WEIGHTS["Unknown"])
        
        # Repetition slightly reduces unique trust factor
        count = source_counts[item.source]
        repetition_factor = 1.0 - (0.05 * (count - 1))  # Diminishing returns
        
        item.trust_score = round(base_trust * repetition_factor, 3)
    
    return evidence
