# Final submission checklist

This audit uses the checked-in [project specification](docs/USER_SPECIFICATION.txt), especially its documentation and final-deliverables sections, and the current requirement for local course delivery. No separate grading rubric was available in the repository.

| Required deliverable | Evidence and status |
| --- | --- |
| Unified source repository and clear navigation | One official repository, a [top-level README](README.md), a [documentation index](docs/README.md), and this checklist. The delivery changes are on [PR #4](https://github.com/boratonAJ/ActionLoop-AI-V2/pull/4). |
| Working full-stack application and local setup | [Native startup](README.md#run-locally), generated account instructions, and [local validation evidence](FINAL_SUBMISSION_REPORT.md). |
| Reproducible synthetic data | [Versioned source manifest](data/synthetic/manifest.json), [data dictionary and methods](docs/.legacy/DATA_DICTIONARY.md), [source contracts](docs/release-v2/SOURCE_CONTRACT.md), and [example imports](data/growth-examples/README.md). |
| Hierarchical dashboard and persistent assistant | [Demo case](docs/guides/WORKLOAD_CASE.md) shows quarter and scope, a typed question, clarification, evidence, and navigation to the matching view. Stale-response and keyboard-focus regressions are in [browser tests](scripts/browser_test.py). |
| Governed analytics, retrieval, and recommendations | [Architecture](docs/architecture/README.md), [API contract](docs/api/README.md), and [independent benchmark](scripts/evaluate_assistant.py) describe the supported workflow. |
| Human approval, tracking, and learning | The demo follows a draft through separate approval, task delivery, evaluation, and a disposition. [Evaluation and finance methods](docs/release-v2/EVALUATION_AND_FINANCE.md) set the interpretation limits. |
| Testing, security, and documented limits | [Testing commands](docs/TESTING_AND_VALIDATION.md), [risk and privacy boundaries](docs/RISKS_AND_LIMITATIONS.md), and the [submission report](FINAL_SUBMISSION_REPORT.md) distinguish observed checks from external gaps. |
| Deployment and configuration templates | [Optional Docker Compose and provider references](docs/deployment/README.md). Cloud workflows require manual dispatch. The course path is local. |
| Contribution evidence and presentation | The [contribution record](docs/CONTRIBUTIONS.md) links exact Git evidence. [Presentation](Presentation/) and historical workflow evidence remain tracked and are labelled as illustrations. |
| Hosted validation of the delivery commit | GitHub Actions requires restoration of repository-owner billing or spending authorization before hosted jobs can run. Local delivery evidence is available for team review. |

## Review and handoff

- [ ] Review [PR #4](https://github.com/boratonAJ/ActionLoop-AI-V2/pull/4) against the local evidence.
- [ ] Have the repository owner restore GitHub Actions access and rerun validation when available.
- [ ] Rotate or disable any potentially usable inherited demo credential before a public release.
- [ ] Record separate target acceptance if the team elects to deploy later.
