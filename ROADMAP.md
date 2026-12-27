# Task-based roadmap

This roadmap and [task manifest](docs/tasks/tasks.json) describe the initial development plan and dependency snapshot. The issue tracker was retired at submission. See [project status](docs/PROJECT_STATUS.md) for observed implementation and validation evidence.

## Phase 0

| ID | Task | Status | Dependencies |
|---|---|---|---|
| RES-001 | Audit existing feasibility evidence | ready | none |
| VAL-PHASE-00 | Independently validate phase 00 | blocked | RES-001 |

## Phase 1

| ID | Task | Status | Dependencies |
|---|---|---|---|
| INFRA-001 | Establish private GitHub collaboration | ready | none |
| INFRA-002 | Make a clean cross-platform installation reproducible | ready | none |
| VAL-PHASE-01 | Independently validate phase 01 | blocked | INFRA-001, INFRA-002 |

## Phase 2

| ID | Task | Status | Dependencies |
|---|---|---|---|
| DATA-001 | Verify tender document and lot mappings | ready | none |
| DATA-002 | Review source-backed requirement annotations | blocked | DATA-001 |
| DATA-003 | Prevent leakage in dataset splits | blocked | DATA-002 |
| DATA-004 | Import and reconcile live TED data safely | ready | none |
| DATA-005 | Verify document ingestion and metadata | blocked | DATA-001 |
| VAL-PHASE-02 | Independently validate phase 02 | blocked | DATA-001, DATA-002, DATA-003, DATA-004, DATA-005 |

## Phase 3

| ID | Task | Status | Dependencies |
|---|---|---|---|
| CORE-001 | Complete safe evidence and scope evaluation | blocked | DATA-002 |
| CORE-002 | Implement unique TenderGrowth comparisons | blocked | CORE-001 |
| CORE-003 | Complete structured database workflows | ready | none |
| VAL-PHASE-03 | Independently validate phase 03 | blocked | CORE-001, CORE-002, CORE-003 |

## Phase 4

| ID | Task | Status | Dependencies |
|---|---|---|---|
| RAG-001 | Evaluate and repair both chunking strategies | blocked | DATA-005 |
| RAG-002 | Validate vector embeddings and indexing | blocked | DATA-005 |
| RAG-003 | Validate hybrid and parent retrieval | blocked | RAG-002 |
| RAG-004 | Prevent cross-tender retrieval leakage | blocked | DATA-001, RAG-002 |
| RAG-005 | Validate cross-encoder reranking | blocked | RAG-002 |
| RAG-006 | Ground answers and validate citations | blocked | RAG-004 |
| RAG-007 | Compare two prompt configurations | blocked | RAG-006 |
| VAL-PHASE-04 | Independently validate phase 04 | blocked | RAG-001, RAG-002, RAG-003, RAG-004, RAG-005, RAG-006, RAG-007 |

## Phase 5

| ID | Task | Status | Dependencies |
|---|---|---|---|
| FT-001 | Validate Windows QLoRA environment and script | ready | none |
| FT-002 | Train and retain a generative adapter | blocked | DATA-003, FT-001 |
| FT-003 | Evaluate and integrate trained adapter | blocked | FT-002 |
| VAL-PHASE-05 | Independently validate phase 05 | blocked | FT-001, FT-002, FT-003 |

## Phase 6

| ID | Task | Status | Dependencies |
|---|---|---|---|
| UI-001 | Complete company and tender workflows | blocked | CORE-003, DATA-004 |
| UI-002 | Integrate scenario and grounded assistant workflow | blocked | CORE-002, RAG-006, UI-001 |
| VAL-PHASE-06 | Independently validate phase 06 | blocked | UI-001, UI-002 |

## Phase 7

| ID | Task | Status | Dependencies |
|---|---|---|---|
| EVAL-001 | Create independent evaluation ground truth | blocked | DATA-002 |
| EVAL-002 | Run retrieval and chunking ablations | blocked | EVAL-001, RAG-001, RAG-003, RAG-005 |
| EVAL-003 | Run prompt and model comparisons | blocked | EVAL-001, RAG-007, FT-003 |
| EVAL-004 | Evaluate end-to-end application | blocked | EVAL-001, UI-002 |
| VAL-PHASE-07 | Independently validate phase 07 | blocked | EVAL-001, EVAL-002, EVAL-003, EVAL-004 |

## Phase 8

| ID | Task | Status | Dependencies |
|---|---|---|---|
| DOC-001 | Prepare reproducible final deliverables | blocked | EVAL-002, EVAL-003, EVAL-004 |
| VAL-PHASE-08 | Independently validate phase 08 | blocked | DOC-001 |
| VAL-FINAL | Final assignment compliance and submission readiness | blocked | VAL-PHASE-00, VAL-PHASE-01, VAL-PHASE-02, VAL-PHASE-03, VAL-PHASE-04, VAL-PHASE-05, VAL-PHASE-06, VAL-PHASE-07, VAL-PHASE-08 |
