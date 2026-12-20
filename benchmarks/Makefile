SHELL := /bin/bash

.DEFAULT_GOAL := help

.PHONY: help
help: ## List the targets
	@grep -hE '^[a-z][a-zA-Z0-9_-]*:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "%-28s %s\n", $$1, $$2}'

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
	agent-runtimes stages rehearse shared-accounting --cloud --json > $(SHARED_ACCOUNTING_VERDICT) || test -s $(SHARED_ACCOUNTING_VERDICT)
	@python shared_accounting.py report $(SHARED_ACCOUNTING_VERDICT)

shared-accounting-report: ## Read the last verdict, by person (offline)
	@python shared_accounting.py report $(SHARED_ACCOUNTING_VERDICT)
