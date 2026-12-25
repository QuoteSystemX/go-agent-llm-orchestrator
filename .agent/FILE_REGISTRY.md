# File Registry

> Files that have no better home in the docs, one row per file. `doc_healer.py` adds the rows,
> `drift_detector.py` counts a file listed here as documented. No agent needs this file at session start:
> never `@`-include it from `CLAUDE.md`.

| File | Description |
| --- | --- |
| `.agent/scripts/autopilot/autopilot.py` | Arbor Squad Daily Autopilot — main orchestrator for the OBSERVE→IDEATE→SELECT→DISPATCH→DECIDE cycle. |
| `.agent/scripts/autopilot/observation.py` | Autopilot Phase 1 (OBSERVE) — collects health, telemetry, guardrail, and drift metrics into `.agent/autopilot/observation.json`. |
| `.agent/scripts/autopilot/ideate.py` | Autopilot Phase 2 (IDEATE) — generates candidate actions (regression/drift/stalled/optimization/noop) from observation data. |
| `.agent/scripts/autopilot/select_candidates.py` | Autopilot Phase 3 (SELECT) — scores and ranks candidates by impact/urgency/effort/confidence. |
| `.agent/scripts/autopilot/dispatch.py` | Autopilot Phase 4 (DISPATCH) — creates a `tasks/` card for the selected candidate and optionally notifies Slack. |
| `.agent/scripts/autopilot/decide.py` | Autopilot Phase 5 (DECIDE) — records cycle outcome to `.agent/autopilot/cycle-log.jsonl` and feeds back into future SELECT scoring. |
| `.agent/scripts/health/grafana_manager.py` | Grafana dashboard CRUD — create/update panels, datasources, alerts via REST API. |
| `.agent/scripts/health/incident_watcher.py` | Incident Watcher — monitors process exit codes and pushes failures to Context Bus. |
| `.agent/scripts/orchestration/war_room_manager.py` | War Room Manager — orchestrates Debugger + Test-Engineer + Orchestrator triad for autonomous incident resolution. |
| `.agent/scripts/orchestration/blameless_retro.py` | Blameless Post-Mortem — looks backward across `.agent/logs/incidents.jsonl` for root causes War Room resolved individually but recurred 2+ times in the trailing period; spawns a debugger+sre-engineer retro and writes a redacted ADR to `wiki/decisions/`. Idempotent per exact incident-ID set (`.agent/logs/retro_state.json`). |
| `.agent/mcp-llm-broker/router.go` | Routing decision engine for the mcp-llm-broker — provider/model selection based on task complexity and routing rules. |
| `.agent/mcp-llm-broker/llamacpp_provisioner.go` | llama-server provisioning for the mcp-llm-broker — builds (if needed) and launches a standalone llama-server instance from Jan-downloaded GGUF models, self-writes the resolved URL into router_rules.json. |
| `.agent/scripts/orchestration/dag_runner.py` | DAG runner for the orchestrator — parses dependency graphs and executes tasks in topological order. |
| `.agent/scripts/delivery/mcp_config_setup.py` | Idempotent provisioner for root MCP configuration files and the mcp-llm-broker binary. |
| `.agent/datasets/arbor-router-training/predict_v2.py` | v2 router-training predictor — phrase-first routing with expanded vocabulary (L4 → L1). |
| `.agent/datasets/arbor-router-training/predict_baseline.py` | Baseline predictor for the router-training dataset — rule-based routing via `.agent/config/router_rules.json`. |
| `.agent/skills/vulnerability-scanner/scripts/entropy_scanner.py` | Shannon Entropy Secrets Scanner — detects high-entropy secrets (API keys, tokens) in files. |
| `.agent/scripts/orchestration/arbitrator.py` | Council of Sages judge — produces a `verdict` on architectural decisions from multi-agent debate. |
| `.agent/scripts/dev/skill_factory.py` | Generates SKILL.md scaffolding for new skills with correct frontmatter and structure. |
| `.agent/scripts/dev/skill_files_lint.py` | Frontmatter `files:` drift check — every skill may declare sibling files it ships with (the sole mechanism deciding what an MCP skill import carries); catches both a listed-but-missing file and a present-but-unlisted one. |
| `.agent/scripts/dev/skill_files_retrofit.py` | One-time seeder for `skill_files_lint.py`'s baseline — writes each skill's current sibling files into a new `files:` frontmatter line, skipping any skill that already has one (never overwrites a hand-curated list). |
| `.agent/scripts/delivery/codebase_memory_setup.py` | Codebase memory service provisioning and workspace database configuration. |
| `.agent/scripts/delivery/task_miner.py` | Mines `wiki/ROADMAP.md` for untracked backlog items and converts them to `tasks/` cards. |
| `.agent/scripts/dev/pr_audit.py` | Deep PR audit — runs security, drift, conflict, and quality checks on staged changes. |
| `.agent/mcp-llm-broker/mcda.go` | Multi-Candidate Decision Algorithm (MCDA) for broker routing decisions. |
| `.agent/scripts/chaos/chaos_monkey.py` | Deliberate fault injection for resilience testing (run on throwaway branches only). |
| `.agent/scripts/knowledge/semantic_brain_engine.py` | TF-IDF semantic search engine over LESSONS_LEARNED and global knowledge base. |
| `.agent/scripts/orchestration/agent_skill_auditor.py` | Ensures every agent has mandatory skills (clean-code) and valid SKILL.md metadata. |
| `.agent/scripts/dev/ci_auto_fixer.py` | Auto-healing: detects failing CI jobs and proposes targeted fix commits. |
| `.agent/scripts/context/context_autofill.py` | Autonomous context investigator — pulls ADRs, lessons, and bus state before an agent starts. |
| `.agent/scripts/analysis/intent_validator.py` | Phase 18 gate — detects architectural conflicts before implementation begins. |
| `.agent/scripts/analysis/ambiguity_detector.py` | Socratic gate — identifies vague or ambiguous requirements before coding. |
| `.agent/scripts/analysis/impact_analyzer.py` | Estimates blast radius of a change across the codebase before execution. |
| `.agent/scripts/dev/code_polisher.py` | Applies senior-level polish: removes dead code, enforces naming conventions, simplifies logic. |
| `.agent/scripts/misc/failure_correlator.py` | Cross-references recent failures with LESSONS_LEARNED to detect repeated mistakes. |
| `.agent/scripts/health/threat_modeler.py` | LLM-powered STRIDE threat modeler — parses staged git diffs, validates threat dicts (threat_type/stride_category/severity/component/description/mitigation), saves structured report to `.agent/foresight/threat_model.json`, prints audit warning for unmitigated High-severity threats. |
| `.agent/scripts/health/tests/test_threat_modeler.py` | 20 unit tests for threat_modeler.py covering diff parsing, schema validation, LLM fallback, save/load, and audit warning logic. |
| `.agent/scripts/analysis/resource_optimizer.py` | Economic audit — identifies high-token operations and suggests cheaper alternatives. |
| `.agent/scripts/analysis/ghost_prototyper.py` | Creates throwaway proof-of-concept branches to validate architectural hypotheses. |
| `.agent/scripts/chaos/autonomous_fuzzer.py` | Generates randomized edge-case inputs to stress-test functions and APIs. |
| `.agent/scripts/analysis/resource_forecaster.py` | Predicts token and wall-clock budget for a task before execution (Phase 23 gate). |
| `.agent/scripts/orchestration/hidden_war_room.py` | 4-participant strategic debate: Optimist, Skeptic, Advocate, Arbitrator — for major decisions. |
| `.agent/scripts/analysis/truth_validator.py` | Cross-references Local Brain, global knowledge, and external sources for contradictions. |
| `.agent/scripts/orchestration/personality_adapter.py` | Detects user stylistic DNA (Minimalism/Pragmatism) and adapts agent response style. |
| `.agent/scripts/analysis/requirement_expander.py` | Cascading knowledge retrieval — expands terse requirements into detailed specs with feedback loop. |
| `.agent/scripts/knowledge/auto_adr_drafter.py` | Autonomous ADR drafting triggered by Phase 22/23 architectural decision gates. |
| `bin/browser-bridge`    | Browser connectivity manager for WSL/macOS — CDP, DNS gateway, headless fallback. |
| `.agent/scripts/dev/output_bridge.py` | Optional Agent Output Gateway — validates 5-section report structure and syncs to bus. |
| `.agent/scripts/delivery/walkthrough_assembler.py` | Assembles session walkthrough log from bus events into wiki/archive. |
| `.agent/scripts/delivery/task_sync.py` | Ticks `- [ ]` items in the session checklist (`task_output_gateway.md`) whose keywords match the latest Context Bus goal. Does not touch `tasks/*.md` cards. |
| `.agent/scripts/knowledge/obsidian_validator.py` | Validates Obsidian-format wiki links and frontmatter before distribution to target repos. |
| `.agent/scripts/dev/autonomous_reviewer_cron.py` | Daily codebase audit — drift, infra gaps, roadmap items → auto-creates task cards. |
| `.agent/scripts/health/security_scan.py` | OWASP static scanner — detects hardcoded secrets, dangerous patterns (eval, shell=True, weak hashes). |
| `.agent/scripts/orchestration/session_manager.py` | Session Manager - Antigravity Kit |
| `.agent/mcp-server-agent-kit/indexer.go` | System module for indexer.go. |
| `.agent/mcp-server-agent-kit/helpers.go` | System module for helpers.go. |
| `.agent/mcp-server-agent-kit/workers.go` | System module for workers.go. |
| `.agent/mcp-server-agent-kit/db_observability.go` | System module for db_observability.go. |
| `.agent/mcp-server-agent-kit/db_hooks.go` | System module for db_hooks.go. |
| `.agent/mcp-server-agent-kit/handlers_hooks.go` | System module for handlers_hooks.go. |
| `.agent/mcp-server-agent-kit/handlers_bmad.go` | System module for handlers_bmad.go. |
| `.agent/scripts/delivery/stale_branches.py` | Deletes old branches whose pull request is closed; reads dates by `git fetch`, about one API request per run. |
| `.agent/scripts/delivery/auto_preview.py` | Auto Preview - Antigravity Kit |
| `.agent/mcp-server-agent-kit/handlers_jobs.go` | System module for handlers_jobs.go. |
| `.agent/mcp-server-agent-kit/handlers_gov.go` | System module for handlers_gov.go. |
| `.agent/mcp-server-agent-kit/db_ops.go` | System module for db_ops.go. |
| `.agent/mcp-server-agent-kit/db_governance.go` | System module for db_governance.go. |
| `.agent/mcp-server-agent-kit/handlers_knowledge.go` | System module for handlers_knowledge.go. |
| `.agent/mcp-server-agent-kit/knowledge_search.go` | Embedded Go port of `semantic_brain_engine.py`'s `search_lessons`/`calculate_similarity`/`preprocess` — weighted Jaccard-like token-overlap scoring over the global cross-project `lessons_learned.md` file. Replaces a `python3` subprocess call that could never work in the distroless `mcp-server-agent-kit` runtime image (no shell/python3). |
| `.agent/mcp-server-agent-kit/handlers_discovery.go` | System module for handlers_discovery.go. |
| `.agent/mcp-server-agent-kit/maintenance.go` | System module for maintenance.go. |
| `.agent/mcp-server-agent-kit/db.go` | System module for db.go. |
| `.agent/mcp-server-agent-kit/types.go` | System module for types.go. |
| `.agent/mcp-server-agent-kit/handlers_infra.go` | System module for handlers_infra.go. |
| `.agent/mcp-server-agent-kit/db_security.go` | System module for db_security.go. |
| `.agent/scripts/orchestration/dead_ends.py` | Dead-Ends Registry — keeps session-level registry of failed patches and normalizes them for fuzzy comparison to prevent loops. |
| `.agent/scripts/health/bus_sse_server.py` | Lightweight SSE HTTP server for live dashboard updates — serves `dashboard.html`, streams bus file changes via SSE (`/api/stream/bus`), exposes health API (`/api/health`), and provides Cockpit Exec endpoint (`POST /api/exec`) for running allowed maintenance scripts. Port 3201. |
| `.agent/scripts/orchestration/tough_auditor.py` | Adversarial LLM-powered Git Diff Auditor — evaluates staged/unstaged changes with extreme criticism via local Ollama, assigns quality scores (1.0–5.0), logs to `agent_scorer.py`, and warns/blocks if quality is suboptimal. Selects the best available Ollama model automatically. |
| `.agent/scripts/orchestration/agent_scorer.py` | Log a quality score for an agent's work. |
| `.agent/skills/nextflow-development/scripts/utils/ncbi_utils.py` | NCBI Utilities for GEO/SRA Data Access |
| `.agent/skills/skill-creator/scripts/improve_description.py` | Improve a skill description based on eval results. |
| `.agent/skills/skill-creator/scripts/quick_validate.py` | Quick validation script for skills - minimal version |
| `.agent/skills/nextflow-development/scripts/utils/sample_inference.py` | Sample name and metadata inference from filenames. |
| `.agent/skills/skill-creator/scripts/aggregate_benchmark.py` | Aggregate individual run results into benchmark summary statistics. |
| `.agent/skills/skill-creator/scripts/generate_report.py` | Generate an HTML report from run_loop.py output. |
| `.agent/skills/nextflow-development/scripts/utils/validators.py` | Samplesheet validation utilities. |
| `.agent/skills/nextflow-development/scripts/utils/file_discovery.py` | File discovery utilities for FASTQ, BAM, and CRAM files. |
| `.agent/local-skill-server/lsp.go` | System module for lsp.go. |
| `.agent/scripts/analysis/impact_to_roles.py` | System module for impact_to_roles.py. |
| `.agent/scripts/orchestration/orchestration_session.py` | System module for orchestration_session.py. |
| `.agent/scripts/models/profile_routing.py` | Profiling script for L1 and L2 routing performance. |
| `.agent/scripts/orchestration/wave_dispatcher.py` | Simplified Mermaid DAG parser for extracting nodes and dependencies. |
| `.agent/scripts/orchestration/agent_auctioneer.py` | Dynamically builds agent matrix by scanning the .agent/agents/ folder |
| `.agent/scripts/orchestration/agent_arena.py` | Generates 'Duel Scenario' for LLMs.  |
| `.agent/scripts/health/dependency_analyzer.py` | Dependency Analyzer — Checks for outdated or insecure dependencies. |
| `.agent/scripts/analysis/dead_code_detector.py` | Dead Code Detector — Finds unreferenced scripts in the workspace. |
| `.agent/scripts/health/alignment_oracle.py` | Alignment Oracle — Predicts long-term impact of decisions on project health. |
| `.agent/scripts/dev/linguistic_guardian.py` | Search for Cyrillic characters in critical directories. |
| `.agent/scripts/knowledge/wiki_search.py` | Wiki Semantic Search — CLI for querying the vector index. |
| `.agent/scripts/orchestration/dna_utils.py` | DNA Utils — User Profile Loader & Veto Engine for Council of Sages. |
| `.agent/scripts/orchestration/sages_schemas.py` | Configuration for Advocate veto behavior. |
| `.agent/scripts/knowledge/adr_observer.py` | ADR Observer - Reactive Wiki Auto-Publisher for Council of Sages. |
| `.agent/scripts/lib/data_sources.py` | Shared data access helpers for .agent/scripts/. |
| `.agent/scripts/lib/suppress.py` | Centralized exception suppression with structured logging. |
| `.agent/mcp-llm-broker/executor.go` | System module for executor.go. |
| `.agent/scripts/orchestration/squad_schemas.py` | Pydantic schemas for the squad orchestration system: `AgentNode`, `HierarchyGraph` (with DFS cycle detection), `TaskState` with atomic save/load to `.agent/bus/task_state.json`. |
| `.agent/scripts/orchestration/squad_orchestrator.py` | Dynamic squad orchestrator — scans agent metadata, builds a validated dependency graph, routes tasks CTO→lead→specialist+QA in parallel, verifies with `go test -race`, self-heals up to 3 times, exports structured trace JSON. |
| `.agent/scripts/tests/test_squad_orchestrator.py` | 20 unit tests covering AgentScanner, GraphBuilder (cycle detection), ToolSandbox enforcement, Output Guardrails, dynamic routing, self-heal retry success/exhausted, and TaskState persistence. |
| `.agent/mcp-llm-broker/constants.go` | Core constants including local LLM provider names, default URLs, pricing rates, latency balancing weights, and circuit breaker configuration parameters. |
| `.agent/mcp-llm-broker/http_server.go` | OpenAI-compatible HTTP and JSON-RPC API server implementing chat completion endpoints, streaming parser, and request delegation handler. |
| `.agent/mcp-llm-broker/tools_readonly.go` | Sandboxed read-only tool set (`read_file`, `grep`) given to `call_agent`-dispatched sub-agent personas so they can check a claim about the codebase before making it, instead of confabulating a path or symbol. Enforces `workspaceRoot` containment and refuses common secret-bearing filenames (`.env`, `*.pem`, `id_rsa*`, etc.) by base filename, case-insensitive. |
| `.agent/scripts/orchestration/daemon/db.py` | SQLite database layer for the agent orchestrator daemon handling WAL-mode persistence of tasks, agent nodes cache, workspace locks, and execution traces. |
| `.agent/scripts/orchestration/daemon/server.py` | IPC server daemon for the agent squad orchestrator, listening on Unix Domain Socket, executing tasks, and persisting states. |
| `.agent/scripts/orchestration/daemon/client.py` | CLI client for the agent squad orchestrator daemon, connecting via UDS to manage task status and trigger execution. |
| `.agent/skills/arbor-agent-tools/scripts/local_role_adapter.py` | Routes the Arbor executor/judge roles through a local LLM (auto-selected by tier from the target agent's own `model: L1`-`L4` frontmatter, via `router_rules.json`) using `mcp-llm-broker`'s `execute_prompt`, instead of a Claude subagent. Judge scoring is NOT reliable locally (tested 2026-08-13) - keep judge on Claude. |
| `.agent/skills/arbor-agent-tools/scripts/run_local_cycle.py` | Mechanized driver for a local-executor Arbor cycle (init/dispatch/record/finish) - wraps the repetitive `arbor_state.py` + `local_role_adapter.py` invocations from one cycle into a few CLI calls. Candidates (what to try) and scores (Claude judge output) are supplied as input; IDEATE and JUDGE are intentionally not automated. |
| `.agent/scripts/health/catalog_size_check.py` | Fails when .agent/ARCHITECTURE.md outgrows its size limit. |
| `.agent/scripts/dev/validate_task.py` | validate_task.py — checks task cards against .agent/wiki-templates/TASK_CARD.md. |
| `.agent/scripts/context/debate_events.py` | Debate Events — writes the live progress of multi-agent debates to `.agent/bus/debates/`, one append-only JSONL file per run. |
| `.claude/skills/debate-pane/hooks/register.tsx` | Debate pane, a Claude Code mod distributed from `prompt-library` (change it only there): `/debates` and the pane that opens when a debate starts. |
| `.claude/skills/debate-pane/hooks/debates.ts` | Debate pane: reads the events of one debate and tells real answers of models from stubs. |
| `.claude/skills/debate-pane/hooks/readable.ts` | Debate pane: turns the JSON answers of the roles into headings and lists. |
| `.claude/skills/debate-pane/types/index.d.ts` | Debate pane: types of its state. |
