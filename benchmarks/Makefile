SHELL := /bin/bash

.DEFAULT_GOAL := help

# The benchmarks: a suite of cases (an evalset) run against agents, graded with the evals of the
# catalogue (contains, equals, llm-judge...). `make help` lists every target.
#
# The text normalization (batch) and live assistant (interactive) benchmarks are run on three axes:
#
#   make <batch|interactive>-<cloudagent|localagent|synthetic>-<cloudplane|localplane>
#
# - mode:   batch runs the fixed, versioned tasks; interactive evaluates live traffic over a window
# - agent:  cloudagent runs on a pool of Datalayer sandboxes (a launch the platform executes);
#           localagent runs on an agent-runtimes server on this machine;
#           synthetic runs no agent at all — deterministic results, to see the reports and the UI
# - plane:  cloudplane is the Datalayer services (the SDK defaults);
#           localplane is `plane local`, every service on localhost, the durable engine `none`
#
# The plane is chosen by construction. cloudplane targets unset every DATALAYER_*_URL so the
# SDK defaults apply; localplane targets pin LOCAL_PLANE_*_URL — names no cluster rc sets — so a
# shell with datalayerrc-prod1 sourced still sends them to the plane on this machine.

LOCAL_PLANE_IAM_URL ?= http://localhost:9700
LOCAL_PLANE_RUNTIMES_URL ?= http://localhost:9500
LOCAL_PLANE_AI_AGENTS_URL ?= http://localhost:4400
LOCAL_PLANE_UI_URL ?= http://localhost:3063
LOCAL_PLANE := env DATALAYER_UI_URL=$(LOCAL_PLANE_UI_URL) DATALAYER_CDN_URL=$(LOCAL_PLANE_UI_URL) DATALAYER_IAM_URL=$(LOCAL_PLANE_IAM_URL) DATALAYER_RUNTIMES_URL=$(LOCAL_PLANE_RUNTIMES_URL) DATALAYER_AI_AGENTS_URL=$(LOCAL_PLANE_AI_AGENTS_URL)
LOCAL_PLANE_FLAGS := --plane local --iam-url $(LOCAL_PLANE_IAM_URL) --runtimes-url $(LOCAL_PLANE_RUNTIMES_URL) --ai-agents-url $(LOCAL_PLANE_AI_AGENTS_URL) --ui-url $(LOCAL_PLANE_UI_URL)
CLOUD_PLANE := env -u DATALAYER_UI_URL -u DATALAYER_CDN_URL -u DATALAYER_IAM_URL -u DATALAYER_RUNTIMES_URL -u DATALAYER_AI_AGENTS_URL
CLOUD_PLANE_FLAGS := --plane cloud

# The local agent: an agent-runtimes server on this machine, started when none answers.
AGENT_RUNTIME_BASE_URL ?= http://localhost:8765
AGENT_RUNTIME_ID ?= default
LOCAL_AGENT_LOG_LEVEL ?= info
LOCAL_AGENT_FLAGS := --execution-target local --auto-start-local-agent-runtime --local-agent-log-level $(LOCAL_AGENT_LOG_LEVEL) --local-agent-base-url $(AGENT_RUNTIME_BASE_URL) --local-agent-id $(AGENT_RUNTIME_ID)
# The cloud agent: a launch the platform executes on a pool of sandboxes, capped in credits.
# CLOUD_CONCURRENCY is the pool per experiment. A local plane serves each service from one
# process over port-forwards and its IAM answers reservations one at a time, so a pool of
# four per experiment made the operator time out on IAM; one per experiment is what it
# keeps up with (LOCAL_PLANE_CONCURRENCY), the cloud takes the full pool.
CLOUD_CREDITS_LIMIT ?= 100
CLOUD_CONCURRENCY ?= 4
LOCAL_PLANE_CONCURRENCY ?= 1
CLOUD_AGENT_FLAGS := --execution-target cloud --cloud-credits-limit $(CLOUD_CREDITS_LIMIT) --local-agent-base-url $(AGENT_RUNTIME_BASE_URL) --local-agent-id $(AGENT_RUNTIME_ID)
CLOUD_AGENT_CLOUD_PLANE_FLAGS := $(CLOUD_AGENT_FLAGS) --cloud-concurrency $(CLOUD_CONCURRENCY)
CLOUD_AGENT_LOCAL_PLANE_FLAGS := $(CLOUD_AGENT_FLAGS) --cloud-concurrency $(LOCAL_PLANE_CONCURRENCY)

WATCH_TIMEOUT ?= 60
WATCH_INTERVAL ?= 2
WATCH_FLAGS := --timeout $(WATCH_TIMEOUT) --interval $(WATCH_INTERVAL)

SYNTHETIC ?= 0
SYNTHETIC_FLAG := $(if $(filter 1 true yes on,$(SYNTHETIC)),--synthetic,)
SYNTHETIC_AGENTSPEC_IDS ?= text-normalizer-demo,text-normalizer-no-codemode-demo
SYNTHETIC_AGENTSPEC_IDS_FLAG := $(if $(strip $(SYNTHETIC_AGENTSPEC_IDS)),--agentspec-ids $(SYNTHETIC_AGENTSPEC_IDS),)
BATCH_EVALSET_SPEC_FILE ?= text-normalization.evalset.json
INTERACTIVE_EVALSET_SPEC_FILE ?= live-assistant.evalset.json
BATCH_EVALSET_SPEC_FLAG := $(if $(strip $(BATCH_EVALSET_SPEC_FILE)),--evalset-spec-file $(BATCH_EVALSET_SPEC_FILE),)
INTERACTIVE_EVALSET_SPEC_FLAG := $(if $(strip $(INTERACTIVE_EVALSET_SPEC_FILE)),--evalset-spec-file $(INTERACTIVE_EVALSET_SPEC_FILE),)

# Optional agentspec selection: one id for a local agent, one or several for a cloud one.
# Multi-agent-spec defaults are handled by the scripts when none is provided.
# Examples:
#   make batch-cloudagent-cloudplane AGENTSPEC_ID=text-normalizer-demo
#   make batch-cloudagent-cloudplane AGENTSPEC_IDS="text-normalizer-demo,text-normalizer-no-codemode-demo"
AGENTSPEC_ID ?=
AGENTSPEC_IDS ?=
AGENTSPEC_ID_FLAG := $(if $(strip $(AGENTSPEC_ID)),--agentspec-id $(AGENTSPEC_ID),)
AGENTSPEC_IDS_FLAG := $(if $(strip $(AGENTSPEC_IDS)),--agentspec-ids $(AGENTSPEC_IDS),)
AGENTSPEC_FLAGS := $(AGENTSPEC_ID_FLAG) $(AGENTSPEC_IDS_FLAG)

BATCH := python batch_example.py --run-status completed $(WATCH_FLAGS) $(BATCH_EVALSET_SPEC_FLAG)
INTERACTIVE := python interactive_example.py --run-status running $(WATCH_FLAGS) $(INTERACTIVE_EVALSET_SPEC_FLAG)
INTERACTIVE_SYNTHETIC := python interactive_example.py --run-status completed $(WATCH_FLAGS) $(INTERACTIVE_EVALSET_SPEC_FLAG)

# Asks for the API key (hidden) and an optional billing entity, then runs `$(1)` with both.
define WITH_BILLING_ENTITY
	@default_api_key="$${DATALAYER_API_KEY:-}"; \
	if [[ -n "$$default_api_key" ]]; then \
		read -s -p "API key [hidden; press Enter to use DATALAYER_API_KEY]: " api_key; \
		echo; \
	else \
		read -s -p "API key: " api_key; \
		echo; \
	fi; \
	api_key="$${api_key:-$$default_api_key}"; \
	default_billing_entity_uid="$${DATALAYER_BILLING_ENTITY_UID:-}"; \
	read -e -i "$$default_billing_entity_uid" -p "Billing Entity uid (optional) [$$default_billing_entity_uid]: " billing_entity_uid; \
	billing_entity_uid="$${billing_entity_uid:-$$default_billing_entity_uid}"; \
	billing_flag=""; \
	if [[ -n "$$billing_entity_uid" ]]; then billing_flag="--billing-entity-uid $$billing_entity_uid"; fi; \
	if [[ -z "$$api_key" ]]; then echo "Missing API key. Set DATALAYER_API_KEY or enter one."; exit 1; fi; \
	$(1) --api-key "$$api_key" $$billing_flag
endef

.PHONY: help \
	batch-cloudagent-cloudplane batch-cloudagent-cloudplane-simple batch-cloudagent-cloudplane-billing-entity batch-cloudagent-localplane \
	batch-localagent-cloudplane batch-localagent-localplane batch-localagent-localplane-billing-entity \
	batch-synthetic-cloudplane batch-synthetic-localplane \
	interactive-cloudagent-cloudplane interactive-cloudagent-localplane \
	interactive-localagent-cloudplane interactive-localagent-localplane \
	interactive-synthetic-cloudplane interactive-synthetic-localplane

help: ## List the targets
	@grep -hE '^[a-z][a-zA-Z0-9_-]*:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "%-48s %s\n", $$1, $$2}'

# ---- batch, cloud agent --------------------------------------------------------------------

batch-cloudagent-cloudplane: ## Batch on a pool of Datalayer sandboxes, against the Datalayer services (SYNTHETIC=1 for synthetic results)
	@$(CLOUD_PLANE) $(BATCH) $(CLOUD_PLANE_FLAGS) $(CLOUD_AGENT_CLOUD_PLANE_FLAGS) $(AGENTSPEC_FLAGS) $(SYNTHETIC_FLAG)

batch-cloudagent-cloudplane-simple: ## The smallest cloud batch run: batch_simple.py, one agentspec, two launches, no reports
	@$(CLOUD_PLANE) python batch_simple.py

batch-cloudagent-cloudplane-billing-entity: ## Same as batch-cloudagent-cloudplane, asking for the API key and a billing entity
	$(call WITH_BILLING_ENTITY,$(CLOUD_PLANE) $(BATCH) $(CLOUD_PLANE_FLAGS) $(CLOUD_AGENT_CLOUD_PLANE_FLAGS) $(AGENTSPEC_FLAGS) $(SYNTHETIC_FLAG))

batch-cloudagent-localplane: ## Batch on a pool of sandboxes launched through `plane local` on this machine
	@$(LOCAL_PLANE) $(BATCH) $(LOCAL_PLANE_FLAGS) $(CLOUD_AGENT_LOCAL_PLANE_FLAGS) $(AGENTSPEC_FLAGS) $(SYNTHETIC_FLAG)

# ---- batch, local agent --------------------------------------------------------------------

batch-localagent-cloudplane: ## Batch on an agent-runtimes server on this machine, results written to the Datalayer services
	@$(CLOUD_PLANE) $(BATCH) $(CLOUD_PLANE_FLAGS) $(LOCAL_AGENT_FLAGS) $(AGENTSPEC_FLAGS) $(SYNTHETIC_FLAG)

batch-localagent-localplane: ## Batch on an agent-runtimes server on this machine, results written to `plane local`
	@$(LOCAL_PLANE) $(BATCH) $(LOCAL_PLANE_FLAGS) $(LOCAL_AGENT_FLAGS) $(AGENTSPEC_FLAGS) $(SYNTHETIC_FLAG)

batch-localagent-localplane-billing-entity: ## Same as batch-localagent-localplane, asking for the API key and a billing entity
	$(call WITH_BILLING_ENTITY,$(LOCAL_PLANE) $(BATCH) $(LOCAL_PLANE_FLAGS) $(LOCAL_AGENT_FLAGS) $(AGENTSPEC_FLAGS) $(SYNTHETIC_FLAG))

# ---- batch, synthetic (no agent) -----------------------------------------------------------

batch-synthetic-cloudplane: ## Batch with deterministic synthetic results and no agent, against the Datalayer services
	@$(CLOUD_PLANE) $(BATCH) $(CLOUD_PLANE_FLAGS) $(SYNTHETIC_AGENTSPEC_IDS_FLAG) --synthetic

batch-synthetic-localplane: ## Batch with deterministic synthetic results and no agent, against `plane local`
	@$(LOCAL_PLANE) $(BATCH) $(LOCAL_PLANE_FLAGS) $(SYNTHETIC_AGENTSPEC_IDS_FLAG) --synthetic

# ---- interactive, cloud agent --------------------------------------------------------------

interactive-cloudagent-cloudplane: ## Interactive on a pool of Datalayer sandboxes, against the Datalayer services (SYNTHETIC=1 for synthetic results)
	@$(CLOUD_PLANE) $(INTERACTIVE) $(CLOUD_PLANE_FLAGS) $(CLOUD_AGENT_CLOUD_PLANE_FLAGS) $(AGENTSPEC_FLAGS) $(SYNTHETIC_FLAG)

interactive-cloudagent-localplane: ## Interactive on a pool of sandboxes launched through `plane local` on this machine
	@$(LOCAL_PLANE) $(INTERACTIVE) $(LOCAL_PLANE_FLAGS) $(CLOUD_AGENT_LOCAL_PLANE_FLAGS) $(AGENTSPEC_FLAGS) $(SYNTHETIC_FLAG)

# ---- interactive, local agent --------------------------------------------------------------

interactive-localagent-cloudplane: ## Interactive on an agent-runtimes server on this machine, results written to the Datalayer services
	@$(CLOUD_PLANE) $(INTERACTIVE) $(CLOUD_PLANE_FLAGS) $(LOCAL_AGENT_FLAGS) $(AGENTSPEC_FLAGS) $(SYNTHETIC_FLAG)

interactive-localagent-localplane: ## Interactive on an agent-runtimes server on this machine, results written to `plane local`
	@$(LOCAL_PLANE) $(INTERACTIVE) $(LOCAL_PLANE_FLAGS) $(LOCAL_AGENT_FLAGS) $(AGENTSPEC_FLAGS) $(SYNTHETIC_FLAG)

# ---- interactive, synthetic (no agent) -----------------------------------------------------

interactive-synthetic-cloudplane: ## Interactive with deterministic synthetic results and no agent, against the Datalayer services
	@$(CLOUD_PLANE) $(INTERACTIVE_SYNTHETIC) $(CLOUD_PLANE_FLAGS) $(SYNTHETIC_AGENTSPEC_IDS_FLAG) --synthetic

interactive-synthetic-localplane: ## Interactive with deterministic synthetic results and no agent, against `plane local`
	@$(LOCAL_PLANE) $(INTERACTIVE_SYNTHETIC) $(LOCAL_PLANE_FLAGS) $(SYNTHETIC_AGENTSPEC_IDS_FLAG) --synthetic

# The Inspect AI compatibility fixture, on Inspect's own mock model: no provider, no key.
# This Inspect asks for any agent-client-protocol and does not import with 1.x.
.PHONY: inspect-local
inspect-local: ## Run the Inspect fixture on the pinned Inspect, with no platform at all
	cd inspect && uvx --from inspect-ai==0.3.286 --with 'agent-client-protocol<1' inspect eval tasks.py@arithmetic --log-format json

# ---- the evals of the catalogue, on this machine (no account, no service) ------------------

.PHONY: evals-ls evals-show evals-evaluate
EVAL_ID ?= contains
evals-ls: ## List the evals of the catalogue and which ones run (offline)
	@cd evals && python catalogue.py ls

evals-show: ## Show one eval of the catalogue: EVAL_ID=contains (offline)
	@cd evals && python catalogue.py show $(EVAL_ID)

evals-evaluate: ## Grade evals/outputs.json against evals/capitals.evalset.json on this machine (offline; one case fails on purpose)
	@cd evals && python catalogue.py evaluate

# ---- publish a benchmark, a package of its launches, and read its leaderboard ----------------
# Writes to your account: the benchmark turns public and a package is created. Nothing runs
# without BENCHMARK_ID and LAUNCH_IDS; DRY_RUN=1 says what it would do and calls nothing.

.PHONY: publish
BENCHMARK_ID ?=
LAUNCH_IDS ?=
PUBLISH_NOTE ?=
DRY_RUN ?= 0
publish: ## Publish BENCHMARK_ID, a package of LAUNCH_IDS ("<id> <id>"), list its packages, read its leaderboard
	@if [[ -z "$(BENCHMARK_ID)" || -z "$(LAUNCH_IDS)" ]]; then echo 'Name them: make publish BENCHMARK_ID=<id> LAUNCH_IDS="<launch-id> ..."'; exit 2; fi
	@python publish_example.py $(BENCHMARK_ID) $(foreach launch,$(LAUNCH_IDS),--launch $(launch)) $(if $(strip $(PUBLISH_NOTE)),--note "$(PUBLISH_NOTE)",) $(if $(filter 1 true yes on,$(DRY_RUN)),--dry-run,)

# ---- the shared accounting benchmark, played as a Stage ---------------------------------------
# The shared accounting benchmark: one agent, a pharmacy group's two companies, three people.
# cases and rehearse are offline: no account, no model, no credits. live plays every case at a
# deployment: it needs DATALAYER_STAGE_ADDRESS_SHARED_ACCOUNTING and each person's key.
SHARED_ACCOUNTING_VERDICT ?= shared-accounting-verdict.json
.PHONY: shared-accounting-cases shared-accounting-rehearse shared-accounting-live shared-accounting-report
shared-accounting-cases: ## List what the shared accounting benchmark checks (offline)
	@python shared_accounting.py cases

shared-accounting-rehearse: ## Play the cases that need no gateway, and report by person (offline)
	@python shared_accounting.py rehearse --output $(SHARED_ACCOUNTING_VERDICT)

shared-accounting-live: ## Play every case as a Stage on Datalayer: spends credits, posts invoices in the practice Odoo
	agent stages rehearse shared-accounting --cloud --json > $(SHARED_ACCOUNTING_VERDICT) || test -s $(SHARED_ACCOUNTING_VERDICT)
	@python shared_accounting.py report $(SHARED_ACCOUNTING_VERDICT)

shared-accounting-report: ## Read the last verdict, by person (offline)
	@python shared_accounting.py report $(SHARED_ACCOUNTING_VERDICT)
