-- Single-query hybrid search: pgvector cosine + pg_trgm + RRF (FR-4.04, ADR-0010, ADR-0026).
-- Runs inside tenant_session(workspace_id) with FORCE ROW LEVEL SECURITY on knowledge_chunk.
WITH eligible_chunks AS (
    SELECT
        id,
        source_id,
        source_page_id,
        content,
        heading_path,
        embedding
    FROM knowledge_chunk
    WHERE workspace_id = CAST(:workspace_id AS uuid)
      AND review_status = 'approved'
      AND (
          CAST(:release_version AS integer) IS NULL
          OR (
              release_from IS NOT NULL
              AND release_from <= CAST(:release_version AS integer)
              AND (release_to IS NULL OR release_to > CAST(:release_version AS integer))
          )
      )
),
vector_ranked AS (
    SELECT
        id,
        ROW_NUMBER() OVER (
            ORDER BY embedding <=> CAST(:query_embedding AS vector), id
        ) AS vec_rank
    FROM eligible_chunks
    WHERE embedding IS NOT NULL
    ORDER BY embedding <=> CAST(:query_embedding AS vector), id
    LIMIT :candidate_limit
),
trgm_ranked AS (
    SELECT
        id,
        ROW_NUMBER() OVER (
            ORDER BY GREATEST(
                similarity(content, :query_text),
                word_similarity(:query_text, content)
            ) DESC,
            id
        ) AS trgm_rank
    FROM eligible_chunks
    WHERE content % :query_text
       OR word_similarity(:query_text, content) >= 0.2
    ORDER BY GREATEST(
        similarity(content, :query_text),
        word_similarity(:query_text, content)
    ) DESC,
    id
    LIMIT :candidate_limit
),
fused AS (
    SELECT
        COALESCE(v.id, t.id) AS id,
        v.vec_rank,
        t.trgm_rank,
        COALESCE(1.0 / (CAST(:rrf_k AS double precision) + v.vec_rank), 0.0)
          + COALESCE(1.0 / (CAST(:rrf_k AS double precision) + t.trgm_rank), 0.0)
          AS rrf_score
    FROM vector_ranked AS v
    FULL OUTER JOIN trgm_ranked AS t ON v.id = t.id
)
SELECT
    e.id,
    e.source_id,
    e.source_page_id,
    e.content,
    e.heading_path,
    f.vec_rank,
    f.trgm_rank,
    f.rrf_score
FROM fused AS f
JOIN eligible_chunks AS e ON e.id = f.id
ORDER BY f.rrf_score DESC, e.id
LIMIT :top_k
