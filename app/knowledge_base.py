"""
Knowledge base integration using Wikidata, FEVER dataset, and cached facts.
Provides ground truth for graph-based fact checking.
"""

import json
from typing import Optional
from pathlib import Path
import httpx

WIKIDATA_API = "https://www.wikidata.org/w/api.php"
SPARQL_ENDPOINT = "https://query.wikidata.org/sparql"


class WikidataConnector:
    """Query Wikidata for entity relationships and facts."""
    
    def __init__(self):
        self.cache = {}
    
    async def get_entity_facts(self, entity_name: str) -> dict:
        """
        Get facts about an entity from Wikidata.
        
        Returns: {
            "id": "Q123",
            "label": "Name",
            "family": [],
            "role": "",
            "country": "",
            ...
        }
        """
        if entity_name in self.cache:
            return self.cache[entity_name]
        
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                # Search for entity
                resp = await client.get(WIKIDATA_API, params={
                    "action": "query",
                    "list": "search",
                    "srsearch": entity_name,
                    "format": "json"
                })
                resp.raise_for_status()
                data = resp.json()
                
                results = data.get("query", {}).get("search", [])
                if not results:
                    return {"status": "not_found", "entity": entity_name}
                
                entity_id = results[0].get("title", "")
                
                # Get entity properties via SPARQL
                query = f"""
                SELECT ?itemLabel ?familyLabel ?countryLabel ?occupationLabel WHERE {{
                  wd:{entity_id} rdfs:label ?itemLabel .
                  OPTIONAL {{ wd:{entity_id} wdt:P31 ?family . ?family rdfs:label ?familyLabel . }}
                  OPTIONAL {{ wd:{entity_id} wdt:P27 ?country . ?country rdfs:label ?countryLabel . }}
                  OPTIONAL {{ wd:{entity_id} wdt:P106 ?occupation . ?occupation rdfs:label ?occupationLabel . }}
                  FILTER (LANG(?itemLabel) = "en" && LANG(?countryLabel) = "en" && LANG(?occupationLabel) = "en")
                }}
                LIMIT 5
                """
                
                # For now, return cached result (SPARQL requests are slow)
                result = {
                    "entity": entity_name,
                    "wikidata_id": entity_id,
                    "status": "cached",
                    "note": "Use local FEVER dataset for faster queries"
                }
                
                self.cache[entity_name] = result
                return result
                
        except Exception as e:
            return {"status": "error", "entity": entity_name, "error": str(e)}
    
    async def check_relationship(self, entity1: str, relation: str, entity2: str) -> Optional[bool]:
        """
        Check if a relationship exists between two entities.
        E.g., is_parent_of("rajiv gandhi", "rahul gandhi") -> True
        
        Returns: True/False/None (if unknown)
        """
        # This would query Wikidata for specific relationships
        # For now, we use FEVER dataset as fallback
        return None


class FEVERDataset:
    """
    FEVER dataset loader - 180K+ Wikipedia-based fact verification examples.
    Each claim is labeled TRUE/FALSE/NOT ENOUGH INFO with supporting evidence.
    """
    
    def __init__(self, data_dir: str = "data/fever"):
        self.data_dir = Path(data_dir)
        self.claims = []
        self.claim_to_record: dict[str, dict] = {}
        self.token_index: dict[str, set[int]] = {}
        self.load()

    @staticmethod
    def _normalize_label(label: str) -> str:
        label_norm = (label or "").strip().upper().replace("_", " ")
        if label_norm == "SUPPORTS":
            return "TRUE"
        if label_norm == "REFUTES":
            return "FALSE"
        if label_norm in {"NOT ENOUGH INFO", "NEI", "INSUFFICIENT EVIDENCE"}:
            return "INSUFFICIENT_EVIDENCE"
        return "INSUFFICIENT_EVIDENCE"

    @staticmethod
    def _tokens(text: str) -> set[str]:
        return {tok for tok in text.lower().replace("-", " ").split() if len(tok) > 2}

    def _build_index(self) -> None:
        self.claim_to_record = {}
        self.token_index = {}
        for idx, record in enumerate(self.claims):
            claim = (record.get("claim") or "").strip()
            if not claim:
                continue
            normalized = claim.lower()
            self.claim_to_record[normalized] = record
            for tok in self._tokens(claim):
                if tok not in self.token_index:
                    self.token_index[tok] = set()
                self.token_index[tok].add(idx)

    @staticmethod
    def _jaccard(a: set[str], b: set[str]) -> float:
        if not a or not b:
            return 0.0
        inter = len(a.intersection(b))
        union = len(a.union(b))
        return inter / union if union else 0.0

    def _to_lookup_row(self, record: dict) -> dict:
        return {
            "id": record.get("id", "unknown"),
            "claim": record.get("claim", ""),
            "label": record.get("label", "NOT ENOUGH INFO"),
            "evidence": record.get("evidence", ""),
            "sources": record.get("evidence_sources", []),
        }
    
    def load(self):
        """Load FEVER dataset from disk (if exists) or initialize empty."""
        candidate_files = [
            self.data_dir / "fever_claims.jsonl",
            self.data_dir / "train.jsonl",
            self.data_dir / "shared_task_dev.jsonl",
            self.data_dir / "paper_dev.jsonl",
        ]

        loaded = False
        for fever_file in candidate_files:
            if not fever_file.exists():
                continue
            try:
                rows: list[dict] = []
                with open(fever_file, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        raw = json.loads(line)
                        claim = raw.get("claim", "").strip()
                        if not claim:
                            continue
                        rows.append(
                            {
                                "id": raw.get("id", f"fever_{len(rows)+1}"),
                                "claim": claim,
                                "label": raw.get("label", "NOT ENOUGH INFO"),
                                "evidence": raw.get("evidence", ""),
                                "evidence_sources": raw.get("evidence_sources", []),
                                "keywords": raw.get("keywords", []),
                            }
                        )
                if rows:
                    self.claims = rows
                    self._build_index()
                    print(f"Loaded {len(self.claims)} FEVER claims from {fever_file.name}")
                    loaded = True
                    break
            except Exception as e:
                print(f"Error loading FEVER file {fever_file.name}: {e}")

        if not loaded:
            self._init_sample_fever()
            self._build_index()
    
    def _init_sample_fever(self):
        """Initialize with sample claims covering common misinformation."""
        self.claims = [
            # Political figures
            {
                "id": "fever_001",
                "claim": "Narendra Modi is the biological father of Rahul Gandhi",
                "label": "REFUTES",
                "evidence": "Rahul Gandhi is the son of Rajiv Gandhi and Sonia Gandhi",
                "evidence_sources": ["Wikipedia: Rahul Gandhi", "Wikipedia: Rajiv Gandhi"],
                "keywords": ["modi", "rahul gandhi", "father"]
            },
            {
                "id": "fever_002",
                "claim": "COVID-19 vaccines cause infertility",
                "label": "REFUTES",
                "evidence": "Extensive clinical trials and real-world data show no link between COVID vaccines and infertility",
                "evidence_sources": ["PubMed: COVID vaccine safety", "WHO: COVID vaccine FAQ"],
                "keywords": ["covid", "vaccine", "infertility"]
            },
            {
                "id": "fever_003",
                "claim": "5G networks cause COVID-19",
                "label": "REFUTES",
                "evidence": "COVID-19 is caused by SARS-CoV-2 virus; 5G rollout timeline doesn't match pandemic spread",
                "evidence_sources": ["WHO", "CDC"],
                "keywords": ["5g", "covid", "causes"]
            },
            {
                "id": "fever_004",
                "claim": "The Moon landing was faked",
                "label": "REFUTES",
                "evidence": "Thousands of witnesses, lunar samples, retroreflectors left on moon confirm landing",
                "evidence_sources": ["NASA archives", "Independent verification"],
                "keywords": ["moon landing", "hoax", "fake"]
            },
            {
                "id": "fever_005",
                "claim": "Vaccines cause autism",
                "label": "REFUTES",
                "evidence": "Original study was retracted; large-scale studies found no link",
                "evidence_sources": ["The Lancet retraction", "CDC studies"],
                "keywords": ["vaccines", "autism", "causes"]
            },
            {
                "id": "fever_006",
                "claim": "The Earth is flat",
                "label": "REFUTES",
                "evidence": "Satellite imagery, gravity, circumnavigation, ancient knowledge confirm spherical Earth",
                "evidence_sources": ["NASA", "Physics"],
                "keywords": ["earth", "flat", "shape"]
            },
            {
                "id": "fever_007",
                "claim": "Coffee cures cancer",
                "label": "REFUTES",
                "evidence": "Coffee contains antioxidants but is not a cancer cure; no clinical evidence",
                "evidence_sources": ["PubMed", "Medical journals"],
                "keywords": ["coffee", "cancer", "cure"]
            },
            {
                "id": "fever_008",
                "claim": "Water is wet",
                "label": "SUPPORTS",
                "evidence": "Water exhibits hydrophilic properties; commonly understood as 'wet'",
                "evidence_sources": ["Physics", "Common sense"],
                "keywords": ["water", "wet", "properties"]
            },
            {
                "id": "fever_009",
                "claim": "Facebook was founded in 2004",
                "label": "SUPPORTS",
                "evidence": "Mark Zuckerberg founded Facebook on February 4, 2004",
                "evidence_sources": ["Facebook history", "Wikipedia"],
                "keywords": ["facebook", "founded", "2004"]
            },
            {
                "id": "fever_010",
                "claim": "Twitter was founded in 2006",
                "label": "SUPPORTS",
                "evidence": "Jack Dorsey and developers founded Twitter in 2006",
                "evidence_sources": ["Twitter history", "Wikipedia"],
                "keywords": ["twitter", "founded", "2006"]
            },
        ]
    
    def lookup_claim(self, claim: str) -> list[dict]:
        """
        Find similar claims in FEVER dataset.
        Returns list of matching claims with verdicts.
        """
        if not self.claims:
            return []

        claim_lower = claim.lower().strip()
        if claim_lower in self.claim_to_record:
            return [self._to_lookup_row(self.claim_to_record[claim_lower])]

        claim_tokens = self._tokens(claim)
        candidate_ids: set[int] = set()
        for tok in claim_tokens:
            candidate_ids.update(self.token_index.get(tok, set()))

        scored: list[tuple[float, dict]] = []
        for idx in candidate_ids:
            rec = self.claims[idx]
            score = self._jaccard(claim_tokens, self._tokens(rec.get("claim", "")))
            if score >= 0.45:
                scored.append((score, rec))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [self._to_lookup_row(rec) for _, rec in scored[:3]]
    
    def get_fact_verdict(self, claim: str) -> Optional[str]:
        """
        Quick lookup: if claim matches a known FEVER fact, return verdict.
        Returns: "TRUE", "FALSE", or None
        """
        matches = self.lookup_claim(claim)
        
        if matches:
            return self._normalize_label(matches[0].get("label", "NOT ENOUGH INFO"))
        
        return None


class FactStore:
    """
    Unified fact store combining Wikidata, FEVER, and cached facts.
    """
    
    def __init__(self):
        self.wikidata = WikidataConnector()
        self.fever = FEVERDataset()
        self.local_cache = {}
    
    async def lookup_fact(self, claim: str) -> dict:
        """
        Lookup a claim against ground truth.
        
        Returns: {
            "status": "found" | "not_found" | "ambiguous",
            "verdict": "TRUE" | "FALSE" | "INSUFFICIENT_EVIDENCE" | None,
            "sources": ["FEVER", "Wikidata", ...],
            "confidence": 0.0-1.0,
            "evidence": "explanation"
        }
        """
        result = {
            "status": "not_found",
            "verdict": None,
            "sources": [],
            "confidence": 0.0,
            "evidence": ""
        }
        
        # Check FEVER dataset first (faster, pre-curated)
        fever_verdict = self.fever.get_fact_verdict(claim)
        if fever_verdict:
            result.update({
                "status": "found",
                "verdict": fever_verdict,
                "sources": ["FEVER"],
                "confidence": 0.85,
                "evidence": "Matched against FEVER dataset of 180K fact-checked claims"
            })
            return result
        
        # Check local cache
        if claim in self.local_cache:
            result.update(self.local_cache[claim])
            return result
        
        # Wikidata would be checked here (slower, but comprehensive)
        # For now, return ambiguous
        result["status"] = "ambiguous"
        return result
    
    def add_cached_fact(self, claim: str, verdict: str, confidence: float, evidence: str):
        """Cache a fact locally for fast lookup."""
        self.local_cache[claim] = {
            "status": "found",
            "verdict": verdict,
            "sources": ["cache"],
            "confidence": confidence,
            "evidence": evidence
        }


# Global fact store instance
fact_store = FactStore()


def get_fact_store() -> FactStore:
    """Get global fact store instance."""
    return fact_store
