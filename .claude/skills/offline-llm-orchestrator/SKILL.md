---
name: offline-llm-orchestrator
description: Use when integrating a local LLM, chatbot, RAG search or AI agent into an application running offline, air-gapped or on a private network. Covers Ollama and OpenAI-compatible connectors (vLLM, llama.cpp, LocalAI), model discovery and integrity, streaming, internal root CA, proxy and encrypted secrets, per-user session and RAG isolation, prompt-injection and exfiltration defenses, editable system prompts with reset, opt-in agent mode and exposing the service as an MCP server.
---
# Offline LLM Orchestrator

Scaffolds privacy-first chatbots, RAG and AI agents running entirely on local or private inference servers.

Combine with `secure-app-scaffolder` (auth, authorization, logging, SSRF, uploads, MCP endpoints) and `project-blueprint` (structure, UI). Security rules take precedence.

Sources: ANSSI RAG guide (ANSSI-PA-119, cited `RAG Rn`) and ANSSI essentials on agentic AI. See [anssi-baseline.md](../secure-app-scaffolder/reference/anssi-baseline.md). Every LLM, RAG or agent feature adds a section to `docs/security/threat-model.md`: mission, information perimeter, components and trust boundaries (RAG R1, R4, R10).

## When to Use
- Adding a chatbot, assistant, summarizer, document Q&A (RAG) or agent backed by a local model.
- Building an Ollama or OpenAI-compatible client for a private network.
- Configuring TLS with an internal PKI, proxies, model parameters, system prompts or MCP.

## 1. Connectors
- **One interface, two drivers:** `LLMProvider` (`list_models`, `chat`, `chat_stream`, `embed`, `health`):
  - **Ollama:** `/api/tags`, `/api/chat`, `/api/show`, `/api/embed`.
  - **OpenAI-compatible:** `/v1/models`, `/v1/chat/completions`, `/v1/embeddings` (vLLM, llama.cpp server, LocalAI, TGI).
- **Model discovery:** on connection and on demand; never a single hardcoded model.
- **Parameters (per endpoint, overridable per conversation):** temperature, top_p, max tokens, context window, frequency/presence penalty, stop sequences. Ranges validated server-side; max tokens capped by an admin limit.
- **Streaming:** SSE to the browser; `proxy_buffering off;` behind Nginx; cancellation closes the upstream request.
- **Resilience:** connect/read timeouts, retries only before the first token, clear "server unavailable" state in the UI.
- **Context management:** count tokens before sending; truncate or summarize oldest messages instead of failing.

## 2. Inference Server Exposure
- Ollama and most local servers have **no authentication**: never publish their port. They live on an internal network reachable only by the backend; the browser never calls them directly.
- If the server is remote, put it behind a reverse proxy with TLS and a bearer token or mTLS.
- **Isolation (RAG R13, R14, R15):** inference server, vector database and ingestion worker each run in their own hardened container (`secure-app-scaffolder` §1) on separate internal networks; the ingestion worker that parses untrusted documents never shares a network with the generator's tools.
- **Component links (RAG R20, R21-):** every component-to-component connection is authenticated and encrypted where it leaves a single host; each component has its own secret from the secrets provider, never a shared one.
- **Egress denied by default (RAG R35):** the generator and its runtime have no outbound route (internal network, cloud metadata, Internet); needed destinations go through an explicit allowlist at network level, and fetching external resources (images, pages) goes through a backend proxy that checks the destination.
- **Limits (RAG R18):** rate limits, quotas and timeouts on generator, retriever, reranker, ingestion and vector search, per user and per service; CPU, memory and GPU limits per container. They also slow corpus extraction through long query series.

## 3. Models
- Only `safetensors` or `GGUF` formats; never pickle-based files (`.bin`, `.pt`, `.pkl`) or `trust_remote_code=True`.
- Models are imported from an internal repository with a SHA-256 checksum verified before loading; the list of approved models and checksums is kept in `deploy/models.lock` (or equivalent).
- **AI-BOM (RAG R16, R17):** `deploy/models.lock` also lists the embedding and reranker models, their source and licence, and the default prompt versions; it is part of the release SBOM and reviewed when a model or library is updated.

## 4. Network, PKI & Secrets
- **Internal Root CA:** admins upload a `.pem`/`.crt` bundle; the HTTP client uses it via an explicit `SSLContext`/`verify=<bundle_path>`. Disabling verification is forbidden.
- **Proxy & headers:** optional HTTP(S) proxy, `NO_PROXY` list, custom headers per endpoint.
- **SSRF:** endpoint URLs are admin-only settings validated as in `secure-app-scaffolder` (private ranges allowed only through an explicit admin allowlist).
- **Outbound credentials:** encrypted at rest (AES-256-GCM), never returned to the browser (`••••last4`).
- **No secrets in prompts:** system prompts and tool descriptions never contain credentials, internal URLs or data the user is not allowed to see; assume the model can be made to reveal them.
- **Truly offline:** no telemetry or hub calls (`HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `OLLAMA_NOHISTORY=1`). Tokenizers and embedding models loaded from local paths.

## 5. Sessions, RAG & Data Isolation
- **Ownership:** each conversation belongs to one user; `user_id` filtered in the repository layer; cross-user access returns `404`.
- **Shared workspaces:** only when the user explicitly creates or joins one; access checked against membership.
- **RAG authorization (RAG R8, R30):** document chunks carry owner/workspace/ACL and sensitivity metadata copied from the source system, whose access rights are never bypassed; retrieval filters on the requesting user's (or calling service's) permissions **before** similarity search results reach the prompt, on every request. One collection (or mandatory filter) per tenant.
- **Retrieval limits (RAG R29):** maximum chunk count and size per answer and a relevance threshold; below it, the answer says nothing relevant was found.
- **Sources (RAG R6, R7, R22):** indexed sources and connectors come from an admin-managed allowlist; no automatic indexing of unvetted locations; ingest only what the mission needs.
- **Ingestion filtering (RAG R25, R25+):** ingested documents are scanned for hidden instructions (invisible text, prompt-like content, metadata payloads) before indexing; documents of untrusted provenance go to quarantine until approved and are never mixed with sensitive collections.
- **Personal data (RAG R23, R24):** pseudonymize or remove personal data not needed for the mission before indexing; retention follows the source document.
- **Uploads for RAG** follow the upload rules of `secure-app-scaffolder` (size, type, parsing in a sandboxed worker with limits on pages and extracted text).
- **Retention and deletion (RAG R26):** configurable retention and purge job; deleting a conversation or document also deletes its embeddings and chunks. A test proves a deleted document is no longer retrievable.
- **Embeddings (RAG R31, R33):** vectors get the same protection as their source documents (they leak content): not returned by APIs by default, excluded from logs, readable only with a distinct permission; vector database storage encrypted at rest.
- **Index maintenance (RAG R32):** a rebuild runs on a new index and switches over when complete, so the service stays available.
- **Logging:** prompts/completions not logged by default; when enabled, PII masking applies.

## 6. Prompt Injection & Output Safety
- Model output, including RAG answers, is untrusted (RAG R2): Markdown rendered through a sanitizer, no raw HTML, no auto-loaded remote images (blocks data exfiltration via image URLs), links shown with their real target and `rel="noopener noreferrer"`.
- Retrieved documents, tool results and web content are passed as delimited data, never merged into system instructions; they cannot change tools or permissions.
- Model-generated code, SQL or shell is never executed automatically.
- Tool calls proposed by the model are validated against a schema and the **user's** RBAC (the model never has more rights than the user), with size limits on tool outputs.
- Rate limits and per-user token quotas on generation endpoints.
- **Query handling (RAG R27, R28):** user queries are length-limited and filtered before retrieval; query rewriting and context assembly are deterministic code, logged, and cannot widen the user's document scope.
- **Evaluation (RAG R5, R5+):** a versioned test set of injection, exfiltration and cross-user retrieval attempts runs in CI and after every model, prompt or index change; a regression fails the build.
- **Observability (RAG R19):** each request is traced end to end (user, query ID, retrieved chunk IDs, model, tool calls, result size), without prompt content unless logging is enabled (§5).

## 7. UI: Chat, Configuration & Agent Mode
- **Default:** plain chat in the `project-blueprint` shell: conversation list left, messages center, input bottom. Stop, regenerate, copy, Markdown/code rendering, sources shown for RAG answers.
- **Configuration hidden by default:** model and parameter settings in a collapsible panel or the admin area.
- **No unsolicited agent mode:** no autonomous loops, multi-step tool calls or background jobs unless explicitly requested. When requested: explicit toggle, visible step trace, max steps and timeout, human confirmation before any destructive or external action, and the rules of §7.1.

### 7.1 Agent Mode Controls (ANSSI agentic AI essentials, RAG R3, R3+)
- **Mission and inventory:** the agent's mission, tools, data and accounts are documented in the threat model; rollout is progressive (read-only first).
- **Action classes:** every tool is declared `autonomous`, `approval` or `forbidden` in code. `approval` covers sensitive or irreversible actions, actions affecting third parties, access to sensitive data, rights changes and production deployments. Unknown tools are `forbidden`.
- **Approval outside the agent:** the approval is a UI step the model cannot trigger or answer; it shows the exact action, parameters, target resources and expected effect, and binds to that exact payload (a changed payload needs a new approval).
- **Deterministic authorization:** a policy check in backend code, independent of the model, runs on every tool call with the user's rights (default deny); it also blocks sequences of allowed calls that produce a forbidden effect (e.g. read sensitive data then send it out).
- **Secrets and tokens:** no secret in the model context; tools receive short-lived, scoped tokens injected by the backend.
- **Separation:** identities, secrets, connectors and agent memory are separate per environment and per tenant; execution of agent-produced artifacts happens in an isolated sandbox, if ever enabled.
- **Limit impact:** maximum chained calls per request and per period, an emergency stop in the admin UI that halts running agents and revokes their tokens, a degraded mode without agent features, and restores that never replay already-executed actions.
- **Agent logs:** tamper-evident audit entries (`secure-app-scaffolder` §7) reconstructing request → authorization decision → action → result for every step.

## 8. System Prompts
- Every system prompt is visible and editable in a settings section, versioned (who/when).
- **Reset to default** restores the factory prompt without deleting conversations.
- Default prompts live in `backend/app/llm/prompts/*.md`, not inline in code.

## 9. MCP
- **Server side:** implement the User and Admin MCP endpoints exactly as defined in `secure-app-scaffolder` §9. The toggle lives in the LLM configuration menu.
- **Client side (agent mode only):** external MCP servers from an admin-managed allowlist, per-tool enable/disable, tool descriptions pinned (a server changing its tool definitions requires admin re-approval), user confirmation for write actions.

## Implementation Checklist
- [ ] Inference server port not published; backend is the only client.
- [ ] Models in safetensors/GGUF with verified checksums.
- [ ] TLS uses the internal CA bundle; no verification bypass.
- [ ] SSE streaming works through the proxy and supports cancel.
- [ ] Outbound credentials encrypted and never sent to the browser.
- [ ] `user_id`/ACL enforced in conversation queries and RAG retrieval.
- [ ] Model output sanitized; no remote images.
- [ ] Agent mode and MCP off by default; every MCP call audited.
- [ ] Generator has no outbound route except the allowlist.
- [ ] Deleted documents are no longer retrievable (test).
- [ ] Vectors not exposed by APIs or logs; vector storage encrypted.
- [ ] Injection and cross-user retrieval test set passes in CI.
- [ ] Agent tools classified; approvals happen outside the model; emergency stop tested.

## Gotchas
- Nginx buffering silently breaks streaming: the answer arrives all at once.
- Ollama and OpenAI-compatible servers return different error shapes; normalize them in the provider.
- Some servers ignore unsupported parameters silently; show effective parameters in the UI.
- Filtering RAG results after the top-k search leaks nothing but returns empty answers; filter inside the vector query.
- Retrying a streamed request duplicates output; retry only before the first token.
- Data sent to a hosted model is readable by its provider. A remote endpoint outside the user's control is a data flow to record in the threat model, not a configuration detail.
- Embeddings are not hashes: storing only vectors still leaks the documents.
