"""Vector Solution & Anti-Pattern Knowledge Base with pgvector HNSW + SQLite NumPy fallback."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import numpy as np
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ..models import AgentSolutionMemory
from .memory import LocalEmbeddingClient

logger = logging.getLogger("svr_platform.solution_memory")

REINFORCE_SIMILARITY_THRESHOLD = 0.86


@dataclass
class SolutionMemoryHit:
    id: str
    memory_type: str
    complaint_category: str
    source_ticket_id: str
    source_call_id: str
    linked_call_ids: list[str]
    problem_signature: str
    root_cause: str
    winning_intro: str
    diagnostic_questions: list[str]
    resolution_steps: list[str]
    verification_check: str
    failed_steps: list[str]
    failure_reason: str
    what_to_avoid: str
    recommended_next_step: str
    support_count: int
    success_count: int
    attempts_to_resolve_avg: float
    confidence_score: float
    similarity: float
    score: float

    def to_brief_dict(self) -> dict[str, Any]:
        base = {
            "memory_id": self.id,
            "memory_type": self.memory_type,
            "category": self.complaint_category,
            "similarity": round(self.similarity, 4),
            "support_count": self.support_count,
            "success_count": self.success_count,
            "source_ticket_id": self.source_ticket_id,
            "source_call_id": self.source_call_id,
            "problem_signature": self.problem_signature,
        }
        if self.memory_type == "solved_playbook":
            base.update(
                {
                    "root_cause": self.root_cause,
                    "winning_intro": self.winning_intro,
                    "diagnostic_questions": self.diagnostic_questions,
                    "resolution_steps": self.resolution_steps,
                    "verification_check": self.verification_check,
                    "attempts_to_resolve_avg": round(self.attempts_to_resolve_avg, 2),
                }
            )
        else:
            base.update(
                {
                    "failure_reason": self.failure_reason,
                    "failed_steps": self.failed_steps,
                    "what_to_avoid": self.what_to_avoid,
                    "recommended_next_step": self.recommended_next_step,
                }
            )
        return base


@dataclass
class SolutionSearchResult:
    playbooks: list[SolutionMemoryHit]
    antipatterns: list[SolutionMemoryHit]


def _merge_unique_strings(existing: list[str] | None, incoming: list[str] | None, limit: int = 8) -> list[str]:
    merged: list[str] = []
    seen: set[str] = set()
    for item in [*(existing or []), *(incoming or [])]:
        cleaned = str(item or "").strip()
        key = cleaned.lower()
        if cleaned and key not in seen:
            seen.add(key)
            merged.append(cleaned)
        if len(merged) >= limit:
            break
    return merged


def _format_pgvector_literal(vec: list[float]) -> str:
    return "[" + ",".join(f"{float(v):.6f}" for v in vec) + "]"


def _row_to_hit(row: AgentSolutionMemory, similarity: float, score: float) -> SolutionMemoryHit:
    return SolutionMemoryHit(
        id=row.id,
        memory_type=row.memory_type,
        complaint_category=row.complaint_category,
        source_ticket_id=row.source_ticket_id,
        source_call_id=row.source_call_id,
        linked_call_ids=list(row.linked_call_ids_json or [row.source_call_id]),
        problem_signature=row.problem_signature,
        root_cause=row.root_cause,
        winning_intro=row.winning_intro,
        diagnostic_questions=list(row.diagnostic_questions_json or []),
        resolution_steps=list(row.resolution_steps_json or []),
        verification_check=row.verification_check,
        failed_steps=list(row.failed_steps_json or []),
        failure_reason=row.failure_reason,
        what_to_avoid=row.what_to_avoid,
        recommended_next_step=row.recommended_next_step,
        support_count=int(row.support_count or 1),
        success_count=int(row.success_count or 0),
        attempts_to_resolve_avg=float(row.attempts_to_resolve_avg or 1.0),
        confidence_score=float(row.confidence_score or 0.8),
        similarity=round(float(similarity), 4),
        score=round(float(score), 4),
    )


class SolutionMemoryService:
    """Stores, reinforces, and searches post-call solved playbooks and failure anti-patterns."""

    def __init__(self, embed_client: LocalEmbeddingClient) -> None:
        self.embed_client = embed_client

    @staticmethod
    def _is_postgres(db: Session) -> bool:
        bind = db.get_bind()
        return bind is not None and bind.dialect.name == "postgresql"

    def _sync_pgvector_column(self, db: Session, row_id: str, embedding: list[float]) -> None:
        if not self._is_postgres(db) or len(embedding) != 1024:
            return
        try:
            db.execute(
                text("UPDATE agent_solution_memory SET embedding_vec = CAST(:vec AS vector) WHERE id = :id"),
                {"vec": _format_pgvector_literal(embedding), "id": row_id},
            )
        except Exception as exc:
            logger.debug("Skipped pgvector embedding_vec sync for %s: %s", row_id, exc)

    def upsert_learned_memory(
        self,
        db: Session,
        *,
        organization_id: str,
        memory_type: str,
        complaint_category: str,
        source_ticket_id: str,
        source_call_id: str,
        attempt_number: int = 1,
        problem_signature: str = "",
        root_cause: str = "",
        winning_intro: str = "",
        diagnostic_questions: list[str] | None = None,
        resolution_steps: list[str] | None = None,
        verification_check: str = "",
        failed_steps: list[str] | None = None,
        failure_reason: str = "",
        what_to_avoid: str = "",
        recommended_next_step: str = "",
        confidence_score: float = 0.82,
    ) -> AgentSolutionMemory:
        """Embed a learned playbook or failure lesson; reinforce if similar entry exists (>= 0.86)."""
        embed_parts = [
            problem_signature,
            root_cause,
            failure_reason,
            *(resolution_steps or []),
            *(failed_steps or []),
            what_to_avoid,
        ]
        embed_input = " | ".join(p.strip() for p in embed_parts if p and p.strip())[:1200]
        if not embed_input:
            embed_input = f"{complaint_category} {memory_type}".strip()
        q_vec = self.embed_client.embed_query(embed_input)
        q_arr = np.asarray(q_vec, dtype=np.float32)
        q_norm = float(np.linalg.norm(q_arr))
        q_unit = q_arr / q_norm if q_norm > 1e-8 else q_arr

        # Prevent duplicate insert when reprocessing the same call
        existing_for_call = db.scalar(
            select(AgentSolutionMemory).where(
                AgentSolutionMemory.organization_id == organization_id,
                AgentSolutionMemory.source_call_id == source_call_id,
                AgentSolutionMemory.memory_type == memory_type,
            )
        )
        if existing_for_call is not None:
            existing_for_call.problem_signature = problem_signature or existing_for_call.problem_signature
            existing_for_call.root_cause = root_cause or existing_for_call.root_cause
            existing_for_call.winning_intro = winning_intro or existing_for_call.winning_intro
            existing_for_call.diagnostic_questions_json = _merge_unique_strings(
                existing_for_call.diagnostic_questions_json, diagnostic_questions
            )
            existing_for_call.resolution_steps_json = _merge_unique_strings(
                existing_for_call.resolution_steps_json, resolution_steps
            )
            existing_for_call.verification_check = verification_check or existing_for_call.verification_check
            existing_for_call.failed_steps_json = _merge_unique_strings(
                existing_for_call.failed_steps_json, failed_steps
            )
            existing_for_call.failure_reason = failure_reason or existing_for_call.failure_reason
            existing_for_call.what_to_avoid = what_to_avoid or existing_for_call.what_to_avoid
            existing_for_call.recommended_next_step = (
                recommended_next_step or existing_for_call.recommended_next_step
            )
            existing_for_call.embedding_json = q_vec
            db.flush()
            self._sync_pgvector_column(db, existing_for_call.id, q_vec)
            return existing_for_call

        # Search candidates in same org/type/category for vector reinforcement
        candidates = db.scalars(
            select(AgentSolutionMemory).where(
                AgentSolutionMemory.organization_id == organization_id,
                AgentSolutionMemory.memory_type == memory_type,
                AgentSolutionMemory.complaint_category == complaint_category,
                AgentSolutionMemory.active.is_(True),
            )
        ).all()

        best_row: AgentSolutionMemory | None = None
        best_sim = -1.0
        for row in candidates:
            emb = row.embedding_json
            if isinstance(emb, list) and len(emb) == len(q_vec):
                c_arr = np.asarray(emb, dtype=np.float32)
                c_norm = float(np.linalg.norm(c_arr))
                if c_norm > 1e-8:
                    sim = float(np.dot(q_unit, c_arr / c_norm))
                    if sim > best_sim:
                        best_sim = sim
                        best_row = row

        if best_row is not None and best_sim >= REINFORCE_SIMILARITY_THRESHOLD:
            linked = list(best_row.linked_call_ids_json or [best_row.source_call_id])
            if source_call_id not in linked:
                linked.append(source_call_id)
            prev_support = int(best_row.support_count or 1)
            new_support = prev_support + 1
            best_row.linked_call_ids_json = linked
            best_row.support_count = new_support
            if memory_type == "solved_playbook":
                best_row.success_count = int(best_row.success_count or 0) + 1
                prev_avg = float(best_row.attempts_to_resolve_avg or 1.0)
                best_row.attempts_to_resolve_avg = round(
                    ((prev_avg * prev_support) + float(max(1, attempt_number))) / float(new_support),
                    2,
                )
            best_row.diagnostic_questions_json = _merge_unique_strings(
                best_row.diagnostic_questions_json, diagnostic_questions
            )
            best_row.resolution_steps_json = _merge_unique_strings(
                best_row.resolution_steps_json, resolution_steps
            )
            best_row.failed_steps_json = _merge_unique_strings(
                best_row.failed_steps_json, failed_steps
            )
            if winning_intro and not best_row.winning_intro:
                best_row.winning_intro = winning_intro
            if root_cause and not best_row.root_cause:
                best_row.root_cause = root_cause
            if what_to_avoid and not best_row.what_to_avoid:
                best_row.what_to_avoid = what_to_avoid
            if recommended_next_step and not best_row.recommended_next_step:
                best_row.recommended_next_step = recommended_next_step
            best_row.confidence_score = round(min(0.98, max(best_row.confidence_score, confidence_score) + 0.03), 3)
            db.flush()
            return best_row

        row = AgentSolutionMemory(
            organization_id=organization_id,
            source_ticket_id=source_ticket_id,
            source_call_id=source_call_id,
            memory_type=memory_type,
            complaint_category=complaint_category,
            linked_call_ids_json=[source_call_id],
            problem_signature=problem_signature,
            root_cause=root_cause,
            winning_intro=winning_intro,
            diagnostic_questions_json=list(diagnostic_questions or [])[:8],
            resolution_steps_json=list(resolution_steps or [])[:8],
            verification_check=verification_check,
            failed_steps_json=list(failed_steps or [])[:8],
            failure_reason=failure_reason,
            what_to_avoid=what_to_avoid,
            recommended_next_step=recommended_next_step,
            embedding_json=q_vec,
            support_count=1,
            success_count=1 if memory_type == "solved_playbook" else 0,
            attempts_to_resolve_avg=float(max(1, attempt_number)),
            confidence_score=float(confidence_score),
            active=True,
        )
        db.add(row)
        db.flush()
        self._sync_pgvector_column(db, row.id, q_vec)
        return row

    def search(
        self,
        db: Session,
        organization_id: str,
        query_text: str,
        *,
        category: str | None = None,
        top_playbooks: int = 3,
        top_antipatterns: int = 2,
    ) -> SolutionSearchResult:
        """Retrieve top matching solved playbooks and failure anti-patterns for a ticket/query."""
        clean_query = (query_text or "").strip() or (category or "telecom support")
        q_vec = self.embed_client.embed_query(clean_query)
        q_arr = np.asarray(q_vec, dtype=np.float32)
        q_norm = float(np.linalg.norm(q_arr))
        q_unit = q_arr / q_norm if q_norm > 1e-8 else q_arr

        # Fast pgvector path when on PostgreSQL with 1024-d query vector
        pg_sims: dict[str, float] = {}
        if self._is_postgres(db) and len(q_vec) == 1024:
            try:
                rows_pg = db.execute(
                    text(
                        "SELECT id, 1.0 - (embedding_vec <=> CAST(:q AS vector)) AS sim "
                        "FROM agent_solution_memory "
                        "WHERE organization_id = :org AND active = true AND embedding_vec IS NOT NULL "
                        "ORDER BY embedding_vec <=> CAST(:q AS vector) ASC LIMIT 40"
                    ),
                    {"q": _format_pgvector_literal(q_vec), "org": organization_id},
                ).all()
                pg_sims = {str(r[0]): float(r[1]) for r in rows_pg if r[1] is not None}
            except Exception as exc:
                logger.debug("pgvector query fallback to JSON/NumPy: %s", exc)

        rows = db.scalars(
            select(AgentSolutionMemory).where(
                AgentSolutionMemory.organization_id == organization_id,
                AgentSolutionMemory.active.is_(True),
            )
        ).all()

        playbooks: list[SolutionMemoryHit] = []
        antipatterns: list[SolutionMemoryHit] = []

        for row in rows:
            if row.id in pg_sims:
                sim = pg_sims[row.id]
            else:
                emb = row.embedding_json
                if isinstance(emb, list) and len(emb) == len(q_vec):
                    c_arr = np.asarray(emb, dtype=np.float32)
                    c_norm = float(np.linalg.norm(c_arr))
                    sim = float(np.dot(q_unit, c_arr / c_norm)) if c_norm > 1e-8 else 0.0
                else:
                    sim = 0.0

            cat_bonus = 0.06 if (category and row.complaint_category == category) else 0.0
            support_bonus = min(0.05, 0.01 * max(0, int(row.support_count or 1) - 1))
            score = sim + cat_bonus + support_bonus
            hit = _row_to_hit(row, sim, score)
            if row.memory_type == "solved_playbook":
                playbooks.append(hit)
            else:
                antipatterns.append(hit)

        playbooks.sort(key=lambda h: h.score, reverse=True)
        antipatterns.sort(key=lambda h: h.score, reverse=True)
        return SolutionSearchResult(
            playbooks=playbooks[: max(0, top_playbooks)],
            antipatterns=antipatterns[: max(0, top_antipatterns)],
        )
