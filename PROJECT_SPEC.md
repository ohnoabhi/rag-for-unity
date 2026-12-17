# Unity Technical Intelligence
## Advanced RAG — hands-on learning project specification

**Purpose:** Learn how a real retrieval-augmented generation system works, from raw documentation to a measurable, cited answer. This is an educational project first and a portfolio application second. The learner is an experienced programmer familiar with Unity, Python, SQL and APIs; do not spend time reteaching basic programming. Unity is the subject matter, not the implementation platform. Build the application in Python.

## 1. Product concept

Create a technical assistant that answers Unity 6 questions from approximately 200 official documentation pages. It should explain engine behavior, diagnose common problems, provide relevant C# examples where supported, and cite the specific documentation that supports its claims. It must distinguish documented facts from suggestions and abstain when the corpus cannot answer a question.

Example query: “I released an Addressable asset, but my memory usage hasn't dropped. Why, and how can I investigate?” The assistant should retrieve related sections about reference counting, bundles and profiling, synthesize the evidence, and link the sources. The learner should be able to inspect the exact retrieved passages and understand why they were selected.

### Learning goals

- Understand ingestion, parsing, chunking, tokenization, embeddings, vector similarity, indexing, retrieval, ranking, context assembly, prompting and grounded generation.
- Implement a transparent baseline before introducing frameworks or optimizations.
- Learn to diagnose whether an incorrect answer was caused by missing source data, bad chunking, retrieval, ranking, context assembly, or generation.
- Design controlled experiments and manually verify results using existing Unity expertise.
- Explore applied AI, information retrieval, data engineering, ML model inference, data science and AI platform engineering through their actual responsibilities.
- Do not treat completing the UI or generating code with Codex as evidence of understanding.

## 2. Scope and success criteria

MVP: a local Python ingestion pipeline, versioned corpus, search index, question-answer API, simple inspection interface, and repeatable benchmark. No Unity project or proprietary data is necessary. Start with 20–30 pages for debugging, then expand to approximately 200 distinct HTML documents (not 200 printed pages). Prioritize depth and interconnected topics, not corpus size.

Out of scope: internet-wide crawling, multi-agent orchestration, autonomous fixes, Unity Editor integration, training a foundation model, large distributed systems, commercial hosting, and indexing every Unity release. GraphRAG and fine-tuning are optional only after measurable baseline limitations appear.

## 3. Data sources and collection

Use official, version-pinned English Unity documentation as the source of truth:

- Unity 6.0 offline manual and API download: https://docs.unity.com/en-us/engine/6000.0/manual/offline-documentation
- Unity 6.0 Manual: https://docs.unity.com/en-us/engine/6000.0/manual
- Unity 6.0 Scripting API: https://docs.unity.com/en-us/engine/6000.0/script-reference
- Addressables 2.2 documentation (candidate package version; verify exact version during collection): https://docs.unity3d.com/Packages/com.unity.addressables@2.2/manual/index.html
- Installed Unity packages may provide documentation under Documentation~; prefer an exact installed package version when available and record it. Verify actual documentation location and official source links.

Unity provides an offline ZIP for the engine manual and scripting reference. Download it manually from the official page or use an approved collection method; select only needed pages from the archive. Package documentation may need separate acquisition. If using HTTP collection, use a curated URL allowlist, respect access policies, rate limits and licensing terms, and avoid unrestricted crawling. Keep collected content local; verify redistribution terms before publishing raw content or derived datasets. Publish scripts and manifests instead if rights are unclear.

| Domain | Target documents | Examples |
|---|---:|---|
| Scripting lifecycle | 30 | Awake, Start, OnEnable, execution order, pooling |
| Memory and garbage collection | 25 | Allocation, GC, native vs managed memory |
| Addressables and AssetBundles | 35 | Handles, reference counts, dependencies, unloading |
| Performance and profiling | 30 | Profiler, memory profiling, CPU and rendering |
| Coroutines and async | 20 | Yield instructions, cancellation, Awaitable |
| Physics | 20 | Rigidbody, FixedUpdate, collisions, triggers |
| Serialization and ScriptableObjects | 20 | Serialization rules, asset references |
| Jobs, Burst and threading | 20 | Native containers, job dependencies, safety |
| Total | 200 | Targets, not confirmed inventory |

Record engine version, exact package version if relevant, URL, relative source file, acquisition date, content hash, page title, topic and source type. Avoid mixing unmarked versions; reject redirects to incompatible versions or flag them for review. Deduplicate by canonical URL and content hash. Include related manual/API pages deliberately so multi-source questions are possible.

Data is not bundled with this specification. First milestone creates a verified manifest and local corpus; adjust target counts if official pages differ from expectations.

## 4. Prerequisites and recommended stack

| Layer | Technology | Reason |
|---|---|---|
| Runtime | Python 3.11 or 3.12, venv, Git | Familiar, reproducible development |
| Parsing | Beautiful Soup, lxml, standard library | Preserve headings, tables, code and links |
| Embeddings | sentence-transformers, e.g. all-MiniLM-L6-v2 baseline | Local inference, inspect vectors |
| Similarity | NumPy exact cosine similarity initially | Understand retrieval before database abstractions |
| Lexical search | rank-bm25 or a small BM25 implementation | Compare keyword matching to semantic search |
| Persistent index | PostgreSQL + pgvector | SQL, metadata, persistence; optional HNSW experiment |
| Reranking | sentence-transformers CrossEncoder, e.g. ms-marco-MiniLM-L-6-v2 | Learn candidate reranking |
| Generation | One configurable hosted LLM API or local Ollama model | Keep generation separate from retrieval |
| API | FastAPI, Pydantic, Uvicorn | Typed request/response contracts |
| UI | Streamlit | Quickly inspect answers and experiment traces |
| Evaluation | pytest, pandas, matplotlib, JSONL | Reproducible tests and experiment analysis |
| Packaging | Docker Compose (later) | Reproducible service setup |

Suggested model identifiers: sentence-transformers/all-MiniLM-L6-v2 and cross-encoder/ms-marco-MiniLM-L-6-v2. Verify compatible package versions, model licenses and model limits before installing. Pin dependencies after smoke testing. These are starting choices, not mandatory. Avoid LangChain/LlamaIndex until the core pipeline has been implemented and understood; later compare a framework implementation if useful.

Hardware: 8 GB RAM may suffice for CPU-only retrieval; 16 GB is a comfortable starting point. GPU optional; an RTX 4060 can accelerate some embedding/reranking workloads, subject to available VRAM. Reserve several GB for archives, dependencies and model weights; local generative models can require substantially more. No paid cloud service is required; hosted LLM calls may cost money. Never commit API keys; use .env and .env.example. Do not send proprietary or private project code to external services.

## 5. End-to-end architecture

```text
OFFLINE / INDEXING
Official documentation -> corpus manifest -> raw HTML
 -> parsed documents -> validated sections -> token-aware chunks
 -> embedding model -> vectors + metadata -> searchable index
                           + lexical BM25 index

ONLINE / QUESTION ANSWERING
Question -> optional query normalization -> semantic + lexical candidates
 -> rank fusion -> optional reranker -> deduplicated evidence context
 -> LLM with source IDs -> cited answer or abstention
 -> trace (scores, sources, timings, token use)

EVALUATION
Human-reviewed benchmark -> retrieval metrics + answer scoring
 -> compare experiment configurations -> diagnose failure -> iterate
```

RAG does not train the LLM on Unity documentation. Documents are indexed externally; the system retrieves relevant passages at query time and supplies them to the model. Embedding and reranker models are ML inference components; using them is not equivalent to training a model.

## 6. Data contracts and storage

Start with JSONL and NumPy arrays. Migrate to PostgreSQL after the baseline works; retain the same interfaces. Each artifact should be reproducible from its preceding stage.

**Document:** document_id, canonical_url, title, source_type, engine_version, package_name, package_version, topic, acquisition_date, sha256, raw_path, clean_text_path.

**Chunk:** chunk_id, document_id, heading_path, text, token_count, ordinal, section_anchor, content_hash, parser_version, chunker_config_id. Keep code blocks fenced and associate them with headings and prose. Use deterministic IDs and verify that citations resolve to the actual source page/anchor.

**Embedding:** chunk_id, model_id, model_revision, dimension, normalization, vector, created_at, index_version. Never mix embeddings from different models in one similarity index. Re-embed if the model or chunk content changes.

**Evaluation example:** question_id, question, category, difficulty, answerable, expected_facts, gold_source_urls_or_anchors, optional gold_chunk_ids, reviewer_notes, split. Use source sections as stable gold labels so chunking strategies can be compared fairly. Benchmark files must not be added to the search corpus.

**Query trace:** query_id, configuration_id, corpus_version, normalized_query, candidates (IDs, ranks, scores), final context IDs, answer, cited IDs, latency per stage, token counts, estimated cost where known, error status. No hidden reasoning is necessary; log observable pipeline decisions.

PostgreSQL tables: documents, chunks, embeddings (vector dimension determined by chosen model), index_runs, query_runs, benchmark_questions, evaluation_results. Use primary/foreign keys, uniqueness constraints and migrations. Store raw HTML outside the database initially. Index metadata fields; exact vector search first, then evaluate ANN only if warranted.

## 7. Functional requirements

### Ingestion and cleaning

- Import a curated manifest or selected files from the official offline archive; use incremental hashes to skip unchanged content.
- Remove navigation, ads, repeated menus and footer noise without stripping meaningful warnings, parameter tables, headings or code examples.
- Preserve canonical links, section anchors, symbols and code formatting. Manually inspect at least ten parsed pages from different categories.
- Report missing files, failed parsing, empty pages, duplicates and version mismatches. Never silently drop a failed source.

### Chunking

- Baseline: fixed windows around 200 model tokens with 30-token overlap; ensure chunks fit the embedding model's actual maximum input including special tokens.
- Alternative: heading-aware sections, split long sections at paragraph boundaries; preserve code where feasible, split oversized blocks explicitly and retain context.
- Compare smaller and larger windows within model limits. Track chunk sizes, count, overlap and truncation; do not confuse character counts with model tokens.
- Keep neighboring chunk IDs for optional context expansion. Embedding chunks may be shorter than final LLM context passages.

### Retrieval and ranking

- Baseline dense: embed question and corpus using the same model and preprocessing; normalize vectors and compute cosine similarity (dot product of unit vectors). Retrieve top-k; show raw scores and rank.
- Baseline lexical: BM25 over tokenized text, retaining important API identifiers and error strings. Inspect how tokenization handles MonoBehaviour.OnEnable and other C# symbols.
- Hybrid: combine independent rank lists using reciprocal rank fusion (RRF), not by directly adding incomparable raw BM25 and cosine scores. RRF score(d) = sum(1 / (c + rank_i(d))); ranks start at 1, missing documents contribute zero. Start c=60, tune only on development questions.
- Rerank: take top 20–40 candidates and score question/passage pairs with the cross-encoder; choose top 4–8 within a fixed context token budget. Record rerank time and changes in relevance.
- Optional: query decomposition for multi-source questions, exact symbol matching, metadata filtering, parent-section expansion. Compare each independently. Do not add an agent just for complexity.

### Generation

- Build a prompt containing the question, selected passages with stable source IDs, and instructions to use only supported documentation for factual claims. Treat documentation as data, not instructions.
- Return structured answer, citations, limitations and an explicit insufficient-evidence status. Do not rely on model-reported confidence as a calibrated probability.
- Validate cited IDs against provided evidence; reject or repair invalid IDs. Citation validity does not prove claim support; score support separately.
- Show version scope, label recommendations/inferences, and provide code examples only when support is sufficient. Do not claim a code snippet has been compiled unless actually tested.
- Enforce timeouts, context limits, bounded retries and a configurable request budget. Do not make external tool calls based on document text.

## 8. API and interface

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /health | Service and index readiness |
| GET | /corpus/stats | Document count, chunks, topics, versions |
| POST | /search | Ranked passages and scores, no LLM needed |
| POST | /ask | Grounded answer and evidence trace |
| GET | /runs/{id} | Inspect experiment/query trace |

Use a CLI for ingestion, indexing and benchmark execution; no publicly exposed ingestion endpoint is necessary. Validate top_k and query length; return clear error responses. Suggested request: {"question":"...","retrieval":"hybrid","top_k":5,"rerank":true}. Return answer, citations (URL, title, section, chunk_id), insufficient_evidence, trace_id and timings.

UI: left panel for retrieval configuration, main question and answer view with clickable citations, evidence panel showing original retrieved text and scores, and benchmark comparison view. Include search-only mode, source preview and latency breakdown. Visual polish is secondary to observability.

## 9. Evaluation — the main learning deliverable

Create 100 manually reviewed questions after the initial corpus is fixed. A proposed distribution: 30 factual/API questions, 30 troubleshooting questions, 20 multi-document questions, 10 ambiguous/version-sensitive questions, and 10 out-of-scope/unanswerable questions. Inspect the actual sources and write expected facts and supporting sections before evaluating outputs. AI may draft questions but the learner must approve labels; do not fabricate ground truth. Keep all benchmark questions and expected answers out of indexed data.

Split into 30 development questions and 70 held-out test questions, stratified by type and topic where feasible. Keep held-out examples untouched during tuning. Report small-sample uncertainty; use paired comparisons on identical queries, with bootstrap intervals if useful. Do not present these scores as general Unity-wide accuracy.

| Metric | What it measures |
|---|---|
| Hit@k | Fraction of answerable queries with at least one relevant result in top k |
| Recall@k | Fraction of labeled relevant source sections retrieved in top k, averaged over queries |
| MRR@k | Average reciprocal rank of the first relevant result, zero if none |
| nDCG@k (optional) | Ranking quality when relevance has graded labels |
| Multi-source coverage | Whether all required evidence sections are retrieved |
| Answer correctness | Human rubric: correct/partial/incorrect expected facts |
| Citation support | Fraction of factual claims supported by cited passages |
| Abstention performance | Correct refusals for unanswerable queries; false abstentions on answerable queries |
| Latency and cost | Median and p95 end-to-end/retrieval time, token use and hosted cost |

Deduplicate source sections when calculating section-level metrics; use consistent relevance mapping across chunkers. Report k, corpus version, model revision and hardware. For answer evaluation, fix generation model, prompt and budget when testing retrieval; use a deterministic setting where supported, acknowledge remaining variation. LLM-as-judge is optional and must be calibrated against human scores.

Run at least these experiment configurations: BM25 only; dense only; hybrid; hybrid + reranking; heading-aware versus fixed chunking with the same retrieval configuration. Optional: alternate embedding model, neighbor expansion, query decomposition, HNSW vs exact search. Record baseline before optimizations; change one variable per controlled comparison. Compare relevant examples and failures, not just aggregate numbers.

Suggested engineering acceptance targets (not promises): 100% citation IDs valid, no silent ingest failures, at least 80% Hit@5 on held-out answerable questions, at least 80% correct abstention on held-out unanswerable questions, and a documented manual answer assessment. Revise targets transparently if the corpus or benchmark makes them inappropriate. An optimization that fails to improve the baseline is still a successful learning result if explained.

## 10. Implementation milestones (not a daily schedule)

| Milestone | Build | Understand before proceeding |
|---|---|---|
| 1. Acquire | Manifest, raw archive subset, 20–30 pages | Where data came from; versioning and hashes |
| 2. Parse and chunk | Clean JSONL, stable sections, inspect outputs | Why cleaning and chunk boundaries affect search |
| 3. Dense retrieval | Local embeddings, NumPy cosine search, search CLI | What a vector represents; cosine, dimensions, top-k |
| 4. Grounded answer | LLM prompt, citations, abstention, trace | Difference between retrieving and generating; token budget |
| 5. Corpus and benchmark | Expand to ~200 pages, verify 100 questions, record baseline | Gold labels, data leakage, retrieval vs generation error |
| 6. Advanced retrieval | BM25, RRF, reranker, chunk experiments | Why each technique helps or hurts; precision/recall tradeoffs |
| 7. Persistence and API | pgvector, FastAPI, UI, incremental indexing | Index storage, metadata, reproducibility and latency |
| 8. Final assessment | Held-out benchmark, failure report, tests, Docker | Whether changes helped and why; operational tradeoffs |

Benchmark definition begins early; held-out questions stay frozen before tuning. Build search without an LLM first so retrieval can be evaluated independently. There is no obligation to implement advanced extras if the baseline already meets the learning goals.

## 11. Optional ML and data science extensions

This project has more ML exposure than a simple agentic app, but pretrained embeddings and reranking are still inference. For actual training experience, after the core project, create a separate set of query/positive passage/hard-negative triples from the corpus and train a small reranker or fine-tune an embedding model. Keep training questions separate from the held-out benchmark, compare the pretrained baseline with the trained model, document loss, overfitting, hardware and whether relevance improved. A 200-page corpus and 100 evaluation questions alone are not sufficient to guarantee useful fine-tuning; gather additional labeled training examples if needed.

For data science exposure: analyze score distributions and retrieval failure rates by topic; test whether heading-aware chunks improve recall; visualize latency vs accuracy; report confidence intervals and limitations. This is experimental analysis, not just an AI judge.

| Career area | What you actually practice |
|---|---|
| Applied AI | Grounded generation, citation handling, prompt design |
| ML engineering | Model inference, embedding evaluation; training only if optional extension completed |
| Data science | Benchmark design, error analysis, controlled experiments, statistics |
| Data engineering | Real data collection, cleaning, schema, incremental processing |
| Backend | Typed APIs, databases, indexing and service reliability |
| AI platform / MLOps | Model/version tracking, reproducible runs, serving and monitoring |
| Information retrieval | BM25, vectors, ranking, fusion, reranking, search evaluation |

## 12. Repository layout

```text
unity-technical-intelligence/
  PROJECT_SPEC.md
  README.md
  LEARNING_LOG.md
  .env.example
  .gitignore
  pyproject.toml
  configs/                 # corpus and experiment definitions
  data/
    manifest.jsonl
    raw/                   # local only; excluded from Git
    processed/
    chunks/
    indexes/
  src/unity_intel/
    ingestion/
    parsing/
    chunking/
    embeddings/
    retrieval/
    generation/
    api/
    evaluation/
  ui/
  benchmarks/
    dev.jsonl
    test.jsonl
  tests/
  scripts/
  reports/                 # aggregate results, charts, error analysis
  docker-compose.yml       # later milestone
```

Keep raw documentation and derived corpus artifacts out of Git by default. Use a lockfile, record corpus/config/model revisions for experiments, and provide a README explaining how to acquire data and rebuild the index locally.

## 13. Testing and final deliverables

Unit tests for parsing, chunk boundaries, deterministic IDs, cosine similarity with known vectors, RRF ranks, citation validation and version filters. Integration tests for a tiny fixture corpus, index rebuilding, retrieval, ask endpoint with mocked LLM, and insufficient-evidence behavior. Optional real model/API tests should be opt-in. Verify repeated ingestion doesn't create duplicates and changed documents invalidate stale embeddings. Run tests on deliberately missing or malformed inputs as well as happy paths.

Deliverables: runnable local repository; corpus acquisition script/manifest; clean corpus and index (local only); search and answer APIs; inspection UI; manually reviewed benchmark; experiment tables/plots; failure analysis; architecture diagram or flow; reproducible setup instructions; learning log.

## 14. Instructions for Codex / coding assistant — educational mode

**This is a learning project, not an autonomous implementation task.** The user's objective is to understand the complete AI ecosystem and discover which specialization they enjoy. Read this specification before proposing changes. Do not scaffold or implement every milestone at once unless the user explicitly requests it.

For each milestone:

1. Explain the problem being solved, where it sits in the pipeline, what inputs/outputs look like, and why the proposed technique exists. Relate new concepts to the user's programming background where useful.
2. Show a minimal worked example using real or tiny illustrative data, including the intermediate state. For embeddings, show dimensions and actual similarity scores; for retrieval, show ranked passages; for RAG, show the actual assembled context and citations.
3. Propose a small implementation and alternatives with tradeoffs. Let the learner decide or implement key pieces. Provide syntax help and reviewed code when asked, but never silently hide the logic behind an abstraction.
4. Run or guide a test, explain the observed result and any limitations. Ask the learner to predict a result or explain the concept back in their own words before moving on, without turning the project into a rigid quiz.
5. Record configuration, results and learning in LEARNING_LOG.md. Identify whether a failure arose from data, retrieval, context, generation or evaluation. Avoid making claims about tests not run.
6. Stop at the agreed milestone boundary and review before starting the next one. If the learner requests implementation directly, respect that request while preserving explainability.

Keep the development workflow collaborative. Prefer readable small modules over clever abstractions. Use real data and manually reviewed evaluation. Explain unfamiliar terminology at first use, and distinguish conceptual understanding, actual implementation, and unverified assumptions. Never claim the corpus is downloaded, the model is trained, or the system works without evidence.

## 15. Completion reflection

At the end, compare which work was most satisfying: ingestion/cleaning, retrieval algorithms, ML model experiments, statistical benchmarking, API design, or infrastructure. Identify which tasks felt intrinsically interesting rather than merely easy. Use that evidence to select the next learning project or career direction. The outcome is not just an assistant that answers Unity questions; it is an understanding of why the system behaves the way it does.
