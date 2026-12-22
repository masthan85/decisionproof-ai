# Architecture

```mermaid
flowchart LR
  subgraph Web[Next.js 15, TypeScript, Tailwind 4]
    UI[Decision Workspace and 12 screens]
  end
  subgraph API[FastAPI]
    Auth[Sign-in, roles, workspace scope]
    WF[Workflow and human gates]
    Audit[Hash-chained audit]
  end
  subgraph Engine[Deterministic engine]
    Read[Readers: PDF, XLSX, DOCX, CSV, text, OCR]
    Extract[Extraction]
    Gate[Provenance gate and instruction screen]
    Norm[Normalisation: term, currency, versions]
    Decide[Decision and thresholds]
    Challenge[Independent challenge]
    Clarify[Clarification planner]
  end
  DB[(SQLite or PostgreSQL)]
  Files[(Upload store, sealed with Tink AEAD)]
  OTel[OpenTelemetry spans]
  FAGI[Future AGI traceAI, when keys are set]
  LLM[Optional model: wording and a review that can only flag, ask or hold]
  UI -->|JSON over HTTPS| Auth --> WF
  WF --> Read --> Extract --> Gate --> Norm --> Decide --> Challenge --> Clarify
  WF --> Audit --> DB
  WF --> DB
  Read --> Files
  WF -.-> OTel --> DB
  OTel -.-> FAGI
  Clarify -.-> LLM
```

## Choices and reasons

- **Orchestration.** A plain Python workflow with explicit state in the database instead of LangGraph. Each step is a function with typed inputs and outputs; state is persisted as decision versions, approvals and clarification status; every human gate is a database record that later steps check. LangGraph would add checkpointing we already get from the database, plus a dependency, and the workflow has no loops that need a graph runtime.
- **No language model in the decision path.** Prices, arithmetic, thresholds and states are rules and Decimal maths. A model, if configured, rewords clarification questions; with DP_AGENT=1 it also reads passages with tools and may note a possible price, draft a question or hold a result for a person. It cannot change a figure or name a winner. An adapter for proposing extra cost lines exists in `llm.py` but is not wired into this build; any such line would still have to pass the provenance gate.
- **No vector store.** Supplier quotes are short and evidence must be exact text at an exact location; retrieval by similarity would add uncertainty without benefit. pgvector can be added for long contracts.
- **Docling.** Not used: PyMuPDF already gives line text with bounding boxes, which the evidence viewer needs, and it is a lighter dependency. Docling is a candidate for complex tables in real documents.
- **Synchronous analysis.** An analysis of the demo takes milliseconds. A job queue would be needed for long scanned documents.

## Request flow for a supplier reply

1. Supplier posts a reply; the API checks the clarification is addressed to them.
2. The reply is stored as a document version with the question's cost category as context.
3. The workflow re-reads every document, extracts and gates lines (reply lines outside the question are dropped and reported), normalises, decides and challenges.
4. If the snapshot changed, a new decision version is saved with a plain-English list of changes, and spans record the state change.
5. The buyer and approver see the new version; the approver must name it to award.
