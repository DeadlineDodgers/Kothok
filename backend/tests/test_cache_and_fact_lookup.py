"""Unit tests for parallel answer cache and fact lookup (F4-5, FR-4.02, FR-4.03, FR-4.11)."""

import asyncio
import uuid
from collections.abc import Sequence

from app.core.db import uuid7
from app.core.tracing import InMemoryTraceSink
from app.modules.answer_engine.cache import (
    CachedAnswer,
    InMemoryAnswerCache,
    build_exact_cache_key,
    cosine_similarity,
    normalize_question,
    question_hash,
)
from app.modules.answer_engine.engine import GroundedAnswerEngine
from app.modules.answer_engine.facts_lookup import (
    ApprovedFact,
    InMemoryFactLookup,
    detect_fact_intent,
    extract_price_range,
)
from app.modules.answer_engine.interface import AnswerRequest
from app.modules.answer_engine.retrieval import RetrievedChunk
from app.providers.base import ChatMessage
from app.providers.fakes import FakeEmbedder, FakeLLM


class _RecordingRetriever:
    def __init__(self, chunks: list[RetrievedChunk], *, delay: float = 0.0) -> None:
        self._chunks = chunks
        self._delay = delay
        self.called = False

    async def retrieve(
        self,
        workspace_id: uuid.UUID,
        query_text: str,
        query_embedding: Sequence[float],
        release_version: int,
    ) -> list[RetrievedChunk]:
        _ = (workspace_id, query_text, query_embedding, release_version)
        self.called = True
        if self._delay > 0:
            await asyncio.sleep(self._delay)
        return list(self._chunks)


class _CountingEmbedder(FakeEmbedder):
    def __init__(self, *, delay: float = 0.0) -> None:
        super().__init__(dimensions=8)
        self._delay = delay
        self.cancelled = False

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if self._delay > 0:
            try:
                await asyncio.sleep(self._delay)
            except asyncio.CancelledError:
                self.cancelled = True
                raise
        return await super().embed(texts)


def test_cache_key_normalization_and_cosine() -> None:
    assert normalize_question("  Delivery   CHARGE? ") == "delivery charge?"
    ws_id = uuid7()
    q_hash = question_hash("Delivery charge?")
    assert build_exact_cache_key(ws_id, 2, q_hash) == f"kothok:ans:{ws_id}:2:{q_hash}"
    assert cosine_similarity([1.0, 0.0], [1.0, 0.0]) == 1.0
    assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == 0.0
    assert cosine_similarity([], []) == 0.0


async def test_exact_cache_hit_skips_llm_and_cancels_slow_embed() -> None:
    ws_id = uuid7()
    src_id = str(uuid7())
    cache = InMemoryAnswerCache()
    cache.put(
        ws_id,
        "Dhaka delivery charge?",
        CachedAnswer(
            answer_text="Dhaka delivery costs 60 BDT.",
            sources=(src_id,),
            linked_fact_ids=("fact-delivery",),
            release_from=1,
            release_to=None,
        ),
    )
    sink = InMemoryTraceSink()
    embedder = _CountingEmbedder(delay=0.5)
    retriever = _RecordingRetriever([])
    engine = GroundedAnswerEngine(
        embedder=embedder,
        llm=FakeLLM(response_text="should not run"),
        retriever=retriever,
        cache=cache,
        trace_sink=sink,
    )

    chunks = [
        c
        async for c in engine.stream_answer(
            AnswerRequest(
                workspace_id=ws_id,
                question="  dhaka   delivery charge? ",
                release_version=1,
                rules=("Answer only from verified context.",),
            )
        )
    ]

    assert "".join(c.text for c in chunks) == "Dhaka delivery costs 60 BDT."
    assert chunks[-1].is_final is True
    assert chunks[-1].sources == (src_id,)
    assert embedder.cancelled is True
    assert retriever.called is False
    assert sink.traces[0].metadata["outcome"] == "cache_exact_hit"
    assert sink.traces[0].span_ms("cache") is not None


async def test_cache_isolation_and_fact_invalidation() -> None:
    ws_a = uuid7()
    ws_b = uuid7()
    cache = InMemoryAnswerCache()
    emb = (0.8, 0.6, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    cache.put(
        ws_a,
        "Delivery charge?",
        CachedAnswer(
            answer_text="60 BDT",
            sources=("src-a",),
            linked_fact_ids=("fact-1",),
            release_from=1,
            release_to=2,
            question_embedding=emb,
        ),
    )

    # Workspace isolation
    assert await cache.get_exact(ws_b, 1, "Delivery charge?") is None
    assert await cache.get_semantic(ws_b, 1, emb, threshold=0.9) is None

    # Release window isolation (release_to=2 excludes release_version=2)
    assert await cache.get_exact(ws_a, 1, "Delivery charge?") is not None
    assert await cache.get_exact(ws_a, 2, "Delivery charge?") is None
    assert await cache.get_semantic(ws_a, 2, emb, threshold=0.9) is None

    # Fact invalidation (FR-4.11)
    removed = await cache.invalidate_for_fact(ws_a, "fact-1")
    assert removed == 2
    assert await cache.get_exact(ws_a, 1, "Delivery charge?") is None
    assert await cache.get_semantic(ws_a, 1, emb, threshold=0.9) is None


async def test_semantic_cache_hit_and_miss_threshold() -> None:
    ws_id = uuid7()
    embedder = FakeEmbedder(dimensions=8)
    [q_vec] = await embedder.embed(["ঢাকা ডেলিভারি চার্জ কত?"])
    cache = InMemoryAnswerCache()
    cache.put(
        ws_id,
        "ঢাকা ডেলিভারি চার্জ কত?",
        CachedAnswer(
            answer_text="ঢাকায় ৬০ টাকা।",
            sources=("src-1",),
            release_from=1,
            question_embedding=tuple(q_vec),
        ),
    )

    assert await cache.get_semantic(ws_id, 1, q_vec, threshold=0.92) is not None
    orthogonal = (-1.0, 1.0, -1.0, 1.0, -1.0, 1.0, -1.0, 1.0)
    assert await cache.get_semantic(ws_id, 1, orthogonal, threshold=0.92) is None

    sink = InMemoryTraceSink()
    engine = GroundedAnswerEngine(
        embedder=embedder,
        llm=FakeLLM(response_text="unused"),
        retriever=_RecordingRetriever([], delay=0.2),
        cache=cache,
        trace_sink=sink,
    )
    chunks = [
        c
        async for c in engine.stream_answer(
            AnswerRequest(
                workspace_id=ws_id,
                question="ঢাকা ডেলিভারি চার্জ কত? ",
                release_version=1,
                rules=("Answer only from verified context.",),
            )
        )
    ]
    assert "".join(c.text for c in chunks) == "ঢাকায় ৬০ টাকা।"
    assert sink.traces[0].metadata["outcome"] == "cache_exact_hit"

    # Paraphrased question that misses exact hash but matches the same embedding hits semantic cache
    sem_cache = InMemoryAnswerCache()
    sem_cache.put(
        ws_id,
        "different exact text",
        CachedAnswer(
            answer_text="ঢাকায় ৬০ টাকা।",
            sources=("src-1",),
            release_from=1,
            question_embedding=tuple(q_vec),
        ),
    )
    sem_sink = InMemoryTraceSink()
    sem_engine = GroundedAnswerEngine(
        embedder=embedder,
        llm=FakeLLM(response_text="unused"),
        retriever=_RecordingRetriever([], delay=0.2),
        cache=sem_cache,
        trace_sink=sem_sink,
    )
    sem_chunks = [
        c
        async for c in sem_engine.stream_answer(
            AnswerRequest(
                workspace_id=ws_id,
                question="ঢাকা ডেলিভারি চার্জ কত?",
                release_version=1,
                rules=("Answer only from verified context.",),
            )
        )
    ]
    assert "".join(c.text for c in sem_chunks) == "ঢাকায় ৬০ টাকা।"
    assert sem_sink.traces[0].metadata["outcome"] == "cache_semantic_hit"
    assert sem_sink.traces[0].span_ms("cache_semantic") is not None


async def test_fact_lookup_answers_structured_questions_and_skips_unapproved() -> None:
    ws_a = uuid7()
    ws_b = uuid7()
    lookup = InMemoryFactLookup(
        [
            ApprovedFact(
                id="f-charge",
                workspace_id=ws_a,
                kind="charge",
                name="Dhaka delivery",
                value="60 BDT",
                source_id="src-ship",
                keywords=("ঢাকা", "dhaka"),
                review_status="approved",
                release_from=1,
            ),
            ApprovedFact(
                id="f-pending",
                workspace_id=ws_a,
                kind="hours",
                name="Shop hours",
                value="10 AM - 8 PM",
                source_id="src-hours",
                review_status="pending",
                release_from=1,
            ),
            ApprovedFact(
                id="f-other-ws",
                workspace_id=ws_b,
                kind="hours",
                name="Other shop hours",
                value="9 AM - 5 PM",
                source_id="src-b",
                review_status="approved",
                release_from=1,
            ),
        ]
    )

    assert detect_fact_intent("ঢাকা ডেলিভারি চার্জ কত?") == "charge"
    assert detect_fact_intent("কখন খোলা থাকে?") == "hours"

    sink = InMemoryTraceSink()
    engine = GroundedAnswerEngine(
        embedder=FakeEmbedder(),
        llm=FakeLLM(response_text="should not run"),
        retriever=_RecordingRetriever([]),
        fact_lookup=lookup,
        trace_sink=sink,
    )
    chunks = [
        c
        async for c in engine.stream_answer(
            AnswerRequest(
                workspace_id=ws_a,
                question="Dhaka delivery charge?",
                release_version=1,
                rules=("Answer only from verified context.",),
            )
        )
    ]
    assert "".join(c.text for c in chunks) == "Dhaka delivery: 60 BDT"
    assert chunks[-1].sources == ("src-ship",)
    assert sink.traces[0].metadata["outcome"] == "fact_hit"
    assert sink.traces[0].span_ms("fact_lookup") is not None

    # Pending and other-workspace facts are never returned
    assert await lookup.lookup(ws_a, "Shop hours?", release_version=1) is None


async def test_ecommerce_product_lookup_by_category_and_price_range() -> None:
    ws_id = uuid7()
    lookup = InMemoryFactLookup(
        [
            ApprovedFact(
                id="p-1",
                workspace_id=ws_id,
                kind="product",
                name="Cotton Kurti",
                value="950 BDT",
                category="kurti",
                price_bdt=950,
                keywords=("কুর্তি", "kurti"),
                source_id="src-cat",
            ),
            ApprovedFact(
                id="p-2",
                workspace_id=ws_id,
                kind="product",
                name="Silk Sharee",
                value="3200 BDT",
                category="sharee",
                price_bdt=3200,
                keywords=("শাড়ি", "sharee"),
                source_id="src-cat",
            ),
        ]
    )

    assert extract_price_range("১০০০ টাকার নিচে কুর্তি") == (None, 1000)
    assert extract_price_range("under 1,000") == (None, 1000)
    assert extract_price_range("products 500 to 1200") == (500, 1200)

    match = await lookup.lookup(ws_id, "Show product under 1000", release_version=1)
    assert match is not None
    assert "Cotton Kurti: 950 BDT" in match.answer_text
    assert "Silk Sharee" not in match.answer_text

    # Naming a category whose only item is over budget must NOT return other products
    assert await lookup.lookup(ws_id, "sharee under 1000", release_version=1) is None
    # Unknown product/plural with price range must NOT list unrelated products
    assert await lookup.lookup(ws_id, "shoes under 1000", release_version=1) is None
    assert await lookup.lookup(ws_id, "sharees under 1000", release_version=1) is None
    # Precomposed U+09DC (ড়) vs decomposed U+09A1+U+09BC must match identically via NFC
    sharee_precomposed = "\u09b6\u09be\u09dc\u09bf ১০০০ টাকার নিচে"
    assert await lookup.lookup(ws_id, sharee_precomposed, release_version=1) is None
    # Range without "under" still matches named product, and exclusion words bail out safely
    kurti_range = await lookup.lookup(ws_id, "kurti 500 to 1200", release_version=1)
    assert kurti_range is not None
    assert "Cotton Kurti: 950 BDT" in kurti_range.answer_text
    assert await lookup.lookup(ws_id, "products under 1000 except kurti", release_version=1) is None
    # Non-price units (weeks/days/size) must NOT be treated as price ranges (#74)
    assert (
        await lookup.lookup(ws_id, "My kurti order is over 2 weeks late", release_version=1) is None
    )
    assert await lookup.lookup(ws_id, "kurti size over 40?", release_version=1) is None
    assert await lookup.lookup(ws_id, "kurti delivery over 3 days?", release_version=1) is None
    # Explicit currency words still work even alongside size
    price_hit = await lookup.lookup(ws_id, "kurti over 400 tk", release_version=1)
    assert price_hit is not None
    assert "Cotton Kurti: 950 BDT" in price_hit.answer_text
    size_and_price = await lookup.lookup(ws_id, "kurti size 40 under 1000 tk", release_version=1)
    assert size_and_price is not None
    assert "Cotton Kurti: 950 BDT" in size_and_price.answer_text


async def test_fact_lookup_rejects_false_positives_and_respects_bangla() -> None:
    ws_id = uuid7()
    lookup = InMemoryFactLookup(
        [
            ApprovedFact(
                id="f-dhaka",
                workspace_id=ws_id,
                kind="charge",
                name="Dhaka delivery",
                value="60 BDT",
                name_bn="ঢাকা ডেলিভারি",
                value_bn="৬০ টাকা",
                source_id="src-ship",
                keywords=("ঢাকা", "dhaka"),
            ),
            ApprovedFact(
                id="f-gift",
                workspace_id=ws_id,
                kind="price",
                name="Gift wrap",
                value="50 BDT",
                source_id="src-gift",
                keywords=("gift wrap",),
            ),
            ApprovedFact(
                id="f-hours",
                workspace_id=ws_id,
                kind="hours",
                name="Shop hours",
                value="10 AM - 8 PM",
                source_id="src-hours",
                keywords=("shop hours", "hours"),
            ),
        ]
    )

    # Single-fact fallback removed: Chittagong must not match Dhaka
    assert await lookup.lookup(ws_id, "Chittagong delivery charge?", release_version=1) is None
    # Exclusion words (English, Bangla, and Banglish) must NOT match the inside-Dhaka fact
    assert await lookup.lookup(ws_id, "Delivery charge outside Dhaka?", release_version=1) is None
    assert await lookup.lookup(ws_id, "ঢাকার বাইরে ডেলিভারি চার্জ কত?", release_version=1) is None
    assert (
        await lookup.lookup(ws_id, "Dhaka baire delivery charge koto?", release_version=1) is None
    )
    assert await lookup.lookup(ws_id, "Dhaka bairer delivery charge?", release_version=1) is None
    assert await lookup.lookup(ws_id, "dhaka chara delivery charge?", release_version=1) is None
    # Whole-word & dispute guards: "damaged" must not match "dam"; "open" alone != hours
    assert (
        await lookup.lookup(ws_id, "I received a damaged shirt, I want a refund", release_version=1)
        is None
    )
    assert (
        await lookup.lookup(ws_id, "Can I open the box before paying?", release_version=1) is None
    )
    # Bangla question gets Bangla text when available, else None (never raw English)
    bn_hit = await lookup.lookup(ws_id, "ঢাকা ডেলিভারি চার্জ কত?", release_version=1)
    assert bn_hit is not None
    assert bn_hit.answer_text == "ঢাকা ডেলিভারি: ৬০ টাকা"
    assert await lookup.lookup(ws_id, "গিফট র‍্যাপ দাম কত?", release_version=1) is None


async def test_cache_and_fact_errors_fall_through_to_search() -> None:
    class _BrokenCache:
        async def get_exact(self, *_args: object) -> None:
            raise ConnectionError("redis down")

        async def get_semantic(self, *_args: object, **_kwargs: object) -> None:
            raise ConnectionError("redis down")

        async def invalidate_for_fact(self, *_args: object) -> int:
            return 0

        async def invalidate_for_source(self, *_args: object) -> int:
            return 0

    class _BrokenFacts:
        async def lookup(self, *_args: object) -> None:
            raise ConnectionError("facts db down")

    ws_id = uuid7()
    src_id = uuid7()
    chunk = RetrievedChunk(
        id=uuid7(),
        source_id=src_id,
        source_page_id=None,
        content="Dhaka delivery costs 60 BDT.",
        heading_path="Delivery",
        vec_rank=1,
        trgm_rank=1,
        rrf_score=0.032,
    )
    engine = GroundedAnswerEngine(
        embedder=FakeEmbedder(),
        llm=FakeLLM(response_text="60 BDT."),
        retriever=_RecordingRetriever([chunk]),
        cache=_BrokenCache(),
        fact_lookup=_BrokenFacts(),
    )

    chunks = [
        c
        async for c in engine.stream_answer(
            AnswerRequest(
                workspace_id=ws_id,
                question="Dhaka delivery?",
                release_version=1,
                rules=("Answer only from verified context.",),
            )
        )
    ]
    assert "".join(c.text for c in chunks) == "60 BDT."
    assert chunks[-1].sources == (str(src_id),)


async def test_invalidate_for_source_and_skip_shortcuts_with_history() -> None:
    ws_id = uuid7()
    cache = InMemoryAnswerCache()
    emb = (1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    cache.put(
        ws_id,
        "How much is it?",
        CachedAnswer(
            answer_text="Stale answer",
            sources=("src-del",),
            release_from=1,
            question_embedding=emb,
        ),
    )

    # With conversation history, cache and fact lookup are skipped so context is respected
    sink = InMemoryTraceSink()
    engine = GroundedAnswerEngine(
        embedder=FakeEmbedder(),
        llm=FakeLLM(response_text="From history"),
        retriever=_RecordingRetriever(
            [
                RetrievedChunk(
                    id=uuid7(),
                    source_id=uuid7(),
                    source_page_id=None,
                    content="Cotton Kurti is 950 BDT.",
                    heading_path="Catalog",
                    vec_rank=1,
                    trgm_rank=1,
                    rrf_score=0.03,
                )
            ]
        ),
        cache=cache,
        trace_sink=sink,
    )
    chunks = [
        c
        async for c in engine.stream_answer(
            AnswerRequest(
                workspace_id=ws_id,
                question="How much is it?",
                release_version=1,
                history=(ChatMessage(role="user", content="Tell me about Cotton Kurti"),),
                rules=("Answer only from verified context.",),
            )
        )
    ]
    assert "".join(c.text for c in chunks) == "From history"
    assert sink.traces[0].metadata["outcome"] == "grounded"

    # Source deletion invalidates both exact and semantic entries citing that source
    removed = await cache.invalidate_for_source(ws_id, "src-del")
    assert removed == 2
    assert await cache.get_exact(ws_id, 1, "How much is it?") is None
    assert await cache.get_semantic(ws_id, 1, emb, threshold=0.9) is None
