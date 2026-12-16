# Risks, assumptions, and limitations

| Area | Boundary |
| --- | --- |
| Organizational impact | All bundled data and outcomes are synthetic. Apparent improvements and illustrative finance figures require independent validation on an approved real dataset before use in organizational decisions. |
| Causality and coverage | Observational associations can suggest inquiry. Coverage, missingness, privacy suppression, concurrent changes, and comparison design determine which estimates are released and how they may be interpreted. |
| Human decision-making | An approved intervention still requires an accountable owner, follow-up, and review. People with appropriate authority make decisions. The application uses aggregate analytics and disallows individual employee risk scoring. |
| Identity and data access | The demo uses generated accounts and application-level role and tenant controls. A real deployment requires a reviewed identity, access, retention, and incident-response plan. |
| Model and retrieval | Deterministic and mock modes support the course demonstration. Optional provider access, production data egress, and semantic retrieval need separate evaluation and approval. |
| Hosting and operations | The native demo and the supplied single-host container topology need target-specific acceptance before a shared launch. Backup, restore, monitoring, DNS, access, and recovery belong to that operating environment. |
| CI availability | GitHub recorded an owner-side Actions payment or spending-limit restriction before running the affected jobs. Local and historical hosted results are listed by commit in the [submission report](../FINAL_SUBMISSION_REPORT.md). |
| Public release | Older Git history may contain inherited demonstration credentials. Rotate or disable any potentially usable inherited credential before public release and evaluate history remediation with repository owners. Restrict generated local credentials, backups, and runtime configuration to their intended installation. |

[Security and privacy controls](.legacy/SECURITY.md) · [Local and optional container operating instructions](deployment/README.md)
