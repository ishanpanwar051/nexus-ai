# Nexus AI — Multi-Agent LangGraph Workflow

## 1. Workflow Execution Graph

```mermaid
flowchart TD
    Entry(["Customer Query"]) --> InputSec["input_security_node (Prompt Injection & PII Scrub)"]
    InputSec -->|Unsafe| OutputSec["output_security_node (Final PII Redact)"]
    InputSec -->|Safe| Sup["supervisor_node (SupervisorDecision Pydantic)"]

    Sup -->|Single Intent| SeqAgents["Specialized Nodes (order / product / shipping / return / general / retrieval)"]
    Sup -->|HUMAN_ESCALATION| Esc["escalation_node"]
    Sup -->|Multi-Intent Independent| ParallelFan["parallel_branch_node (LangGraph Send)"]

    ParallelFan --> Synth["synthesize_parallel_node (Merge Citations, Responses, Confidence)"]
    SeqAgents --> Eval["evaluation_node (Confidence & Grounding Gate)"]
    Synth --> Eval

    Eval -->|Loop >= 4 or Confidence < 0.40| Esc
    Eval -->|Grounded| OutputSec
    Esc --> OutputSec
    OutputSec --> Done(["Persisted Message + AgentExecutionTrace + Checkpoint"])
```

## 2. Key Architectural Patterns

### Structured Supervisor (`supervisor.py`, `state.py`)
`SupervisorAgent.classify_decision()` and `aclassify_decision()` output a structured `SupervisorDecision`:
- `primary_intent`, `secondary_intents`
- `is_multi_intent`, `requires_parallel`
- `target_agents`, `confidence`, `routing_reason`

### Parallel Fan-Out / Fan-In (`workflow.py`)
When a customer asks two independent questions (e.g., *"Is my order #1001 shipped, and tell me about the Strada bike price?"*), `route_from_supervisor` dispatches multiple `Send("parallel_branch_node", ...)` tasks concurrently. Branch results append safely using `_turn_scoped_list_reducer` (which resets on `input_security_node` entry per turn so shared `thread_id` checkpoints never bleed previous turns' branch arrays).

### Durable Persistence (`checkpointer.py`, `models/checkpoint.py`)
`DatabaseCheckpointSaver` implements LangGraph's async `BaseCheckpointSaver` contract (`aget_tuple`, `alist`, `aput`, `aput_writes`, `adelete_thread`, `cleanup_old_checkpoints`), scoping every row strictly by `tenant_id` and synchronizing loop-local locks via `WeakKeyDictionary`.

### Failure Recovery (`recovery.py`)
Domain nodes execute inside `failure_recovery.execute(...)` with bounded `RetryPolicy` (`max_retries=2`, exponential backoff, `asyncio.wait_for` timeout, and graceful escalation fallback without exposing stack traces).
