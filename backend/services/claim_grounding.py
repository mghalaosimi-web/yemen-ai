from __future__ import annotations
import re
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from backend.services.arabic_normalizer import ArabicNormalizer

@dataclass
class GroundedClaim:
    claim_text: str
    status: str  # 'supported', 'weakly_supported', 'unsupported', 'conflicted'
    confidence: float
    evidence_ids: List[str] = field(default_factory=list)
    source_type: str = "knowledge"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "claim_text": self.claim_text,
            "status": self.status,
            "confidence": round(self.confidence, 2),
            "evidence_ids": self.evidence_ids,
            "source_type": self.source_type
        }


class ClaimGroundingEngine:
    """Claim-Level Verification & Evidence Grounding Engine."""

    ABSTAIN_DOCUMENT_MSG = "لم أجد داخل المستند المرفوع دليلاً كافيًا للإجابة عن هذا السؤال، لذلك سألتزم بالمستند ولن أضيف معلومات من خارجه."

    def __init__(self):
        self.normalizer = ArabicNormalizer()

    def extract_claims(self, text: str) -> List[str]:
        raw_sentences = re.split(r'(?<=[.!؟?\n])\s+', text or '')
        claims = []
        for s in raw_sentences:
            s_clean = s.strip()
            if len(s_clean) >= 15:
                claims.append(s_clean)
        return claims or ([text.strip()] if text and len(text.strip()) >= 5 else [])

    def verify_and_ground(
        self,
        draft_answer: str,
        evidence_hits: List[Dict[str, Any]],
        is_document_active: bool = False,
        active_document_id: Optional[str] = None
    ) -> tuple[str, List[GroundedClaim], Dict[str, Any]]:
        
        # 1. Strict Document Mode Abstention Check
        if is_document_active:
            # Strict document mode must have an explicit scope identifier. Without it,
            # no evidence can be proven to belong to the selected document.
            if not active_document_id:
                return (
                    self.ABSTAIN_DOCUMENT_MSG,
                    [GroundedClaim(claim_text=self.ABSTAIN_DOCUMENT_MSG, status='unsupported', confidence=0.0)],
                    {'grounded_claims': 0, 'unsupported_claims': 1, 'abstained': True, 'reason': 'missing_active_document_id'}
                )
            # Filter hits that strictly belong to active document
            doc_hits = [
                h for h in evidence_hits
                if str(h.get('metadata', {}).get('document_id')) == str(active_document_id)
            ]
            if not doc_hits:
                return (
                    self.ABSTAIN_DOCUMENT_MSG,
                    [GroundedClaim(claim_text=self.ABSTAIN_DOCUMENT_MSG, status='unsupported', confidence=0.0)],
                    {'grounded_claims': 0, 'unsupported_claims': 1, 'abstained': True}
                )
            # Enforce document isolation for every subsequent scoring operation.
            # Merely checking that one matching chunk exists is not sufficient: hits
            # from other documents must never support claims in strict document mode.
            evidence_hits = doc_hits

        claims = self.extract_claims(draft_answer)
        grounded_claims: List[GroundedClaim] = []
        verified_sentences: List[str] = []

        all_evidence = []
        for h in evidence_hits:
            ev_text = h.get('text', '')
            norm = self.normalizer.normalize(ev_text)
            tokens = set(norm.search_tokens)
            bigrams = set(zip(norm.search_tokens, norm.search_tokens[1:])) if len(norm.search_tokens) > 1 else set()
            ev_id = str(h.get('id') or h.get('metadata', {}).get('evidence_id') or h.get('metadata', {}).get('knowledge_id') or 'doc_chunk')
            ev_src_type = str(h.get('metadata', {}).get('source_type') or h.get('metadata', {}).get('source') or 'knowledge')
            ev_nums = set(re.findall(r'\b\d+(?:\.\d+)?\b', ev_text))
            all_evidence.append((tokens, bigrams, ev_id, ev_src_type, ev_nums, ev_text))

        unsupported_count = 0
        conflicted_count = 0
        _NEG_WORDS = {'لا', 'ليس', 'ليست', 'لم', 'لن', 'غير', 'بدون', 'not', 'no', 'never', 'neither', 'none'}

        for claim in claims:
            c_norm = self.normalizer.normalize(claim)
            c_tokens = set(c_norm.search_tokens)
            if not c_tokens:
                verified_sentences.append(claim)
                grounded_claims.append(GroundedClaim(
                    claim_text=claim,
                    status='unsupported',
                    confidence=0.0,
                    evidence_ids=[],
                ))
                unsupported_count += 1
                continue

            c_bigrams = set(zip(c_norm.search_tokens, c_norm.search_tokens[1:])) if len(c_norm.search_tokens) > 1 else set()
            c_nums = set(re.findall(r'\b\d+(?:\.\d+)?\b', claim))
            c_neg = bool(c_tokens & _NEG_WORDS)

            scored: list[tuple[float, str, str, set[str], set[str]]] = []
            for ev_tokens, ev_bigrams, ev_id, ev_src_type, ev_nums, _ in all_evidence:
                tok_overlap = len(c_tokens & ev_tokens) / max(1, len(c_tokens))
                bi_overlap = (len(c_bigrams & ev_bigrams) / max(1, len(c_bigrams))) if c_bigrams else 0.0
                score = (0.75 * tok_overlap) + (0.25 * bi_overlap)
                if score > 0:
                    scored.append((score, ev_id, ev_src_type, ev_nums, ev_tokens))

            scored.sort(key=lambda x: x[0], reverse=True)
            max_overlap = scored[0][0] if scored else 0.0
            matched_evidence_ids = [item[1] for item in scored[:3] if item[0] >= 0.20]
            top_src_type = scored[0][2] if scored else 'knowledge'

            has_conflict = False
            if scored and max_overlap >= 0.25:
                top_nums = scored[0][3]
                top_tokens = scored[0][4]
                if c_nums and top_nums and not (c_nums & top_nums):
                    has_conflict = True
                elif c_neg != bool(top_tokens & _NEG_WORDS) and max_overlap >= 0.40:
                    has_conflict = True

            if has_conflict:
                status = 'conflicted'
                confidence = round(max_overlap * 0.5, 2)
                conflicted_count += 1
                if not is_document_active:
                    verified_sentences.append(claim)
            elif max_overlap >= 0.45:
                status = 'supported'
                confidence = min(0.98, max_overlap)
                verified_sentences.append(claim)
            elif max_overlap >= 0.20:
                status = 'weakly_supported'
                confidence = max_overlap
                verified_sentences.append(claim)
            else:
                status = 'unsupported'
                confidence = max_overlap
                unsupported_count += 1
                if is_document_active:
                    grounded_claims.append(GroundedClaim(
                        claim_text=claim,
                        status=status,
                        confidence=confidence,
                        evidence_ids=matched_evidence_ids,
                        source_type=top_src_type,
                    ))
                    continue
                verified_sentences.append(claim)

            grounded_claims.append(GroundedClaim(
                claim_text=claim,
                status=status,
                confidence=confidence,
                evidence_ids=matched_evidence_ids,
                source_type=top_src_type,
            ))

        final_answer = " ".join(verified_sentences).strip()
        abstained = bool(is_document_active and not final_answer)
        if abstained:
            final_answer = self.ABSTAIN_DOCUMENT_MSG
        elif not final_answer:
            final_answer = draft_answer

        stats = {
            'claim_count': len(claims),
            'grounded_claims': len([c for c in grounded_claims if c.status in {'supported', 'weakly_supported'}]),
            'unsupported_claims': unsupported_count,
            'conflicted_claims': conflicted_count,
            'abstained': abstained
        }

        return final_answer, grounded_claims, stats
