# Security Policy

## Reporting a vulnerability

Please **do not** open a public issue. Report vulnerabilities privately through
[GitHub Security Advisories](https://github.com/abdurahman-77/claims-triage-foundry/security/advisories/new).
We aim to acknowledge reports within 3 working days.

## Data handling

Claims can contain personal data. This project:

- does not record prompt or completion content in telemetry (`enable_sensitive_data=False`)
- uses Entra ID and managed identity only. Foundry and Cosmos have local key auth disabled.
- deploys to `uksouth` by default to keep data in the UK

If you deploy this, you are responsible for DPIA, retention policy and access control on the
Cosmos `claims` container and the Application Insights workspace.

## Prompt injection

Claim `description` is untrusted user input that goes to an LLM. Mitigations:

- Specialists have one narrowly scoped, read-only tool each
- Final decisions pass through deterministic guardrails in `decision.py`, and the LLM cannot
  override them
- High-value claims are always referred to a human
