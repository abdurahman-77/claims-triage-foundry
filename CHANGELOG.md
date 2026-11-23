# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project adheres to
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-11-23

### Added
- Coordinator (gpt-4o) and three specialist agents (gpt-4o-mini) wired with `HandoffBuilder`
- Tools: `check_fraud_score`, `validate_estimate`, `verify_policy_coverage`
- Deterministic decision guardrails
- Cosmos DB claim store and workflow checkpoint storage
- Application Insights tracing via `azure-monitor-opentelemetry`
- FastAPI service, CLI, Dockerfile
- Bicep for Foundry, Cosmos DB, App Insights, ACR and Container Apps
- CI, docs, AGENTS.md / CLAUDE.md
