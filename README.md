# ActionLoop AI

ActionLoop AI helps organizations turn workforce engagement signals into decisions they can explain, approve, and evaluate. It brings surveys, feedback themes, operational outcomes, and intervention records into one workspace. The project includes a working local application and fictional data for trying the full workflow without a cloud account or paid model.

## Business overview

### The problem

Engagement reports can show which measures changed without explaining where to investigate, who should act, or how to assess an intervention. Decision-makers need evidence they can inspect, privacy controls that fit their role, independent review, and a record of what happened.

### Users and outcomes

- **Executives** compare authorized organizational units and departments.
- **Managers and analysts** inspect team-level evidence, ask follow-up questions, and draft interventions.
- **Approvers** independently review proposals and safeguards.
- **Administrators** manage access, data governance, and configuration.

The goal is to support accountable decisions, not to treat an association, modeled scenario, or simulated result as proof of real-world impact.

### Decision workflow

Observe trends → Diagnose concerns → Recommend an intervention → Approve independently → Record execution → Evaluate results → Review lessons

In the fictional demonstration, a user asks, **“Which team needs attention this quarter, and why?”** ActionLoop ranks eligible teams using factors such as deterioration, persistence, operational outcomes, dimension concerns, and response coverage. The user can inspect supporting evidence and create an editable proposal. An independently authorized approver reviews it; after approval, the owner records tasks and completion evidence. An analyst can then evaluate the outcome, document limitations, and submit a lesson for separate review.

### Business capabilities

| Area | Capabilities |
|---|---|
| Decision support | Executive, department, and team views; quarter and scope filters; engagement, attendance, productivity, coverage, and limitations |
| Analytics and feedback | Outcome distributions, correlations, lagged associations, fixed effects, and privacy-safe simulated feedback themes |
| Ask ActionLoop | Context-aware questions, clarification of ambiguous metrics or scope, evidence citations, and chart/filter updates |
| Intervention management | Evidence-linked proposals, safeguards, independent approvals, ownership, tasks, progress, completion evidence, and dispositions |
| Growth and development | Versioned instruments, dated waves, reviewed imports, source corrections, pilot protocols, and delivery/skill/application evidence |
| Impact and learning | Pre/post, difference-in-differences, matched comparison, interrupted-series calculations, ROI scenarios, and reviewed lessons |
| Dataset onboarding | CSV/XLSX upload, column mapping, validation, privacy-safe aggregates, independent review, and publication |
| Management reporting | Evidence snapshots, briefings, independent review, scheduled/event drafts, and durable email delivery |
| Governance and operations | Tenant/team permissions, authentication, audit trails, governed documents, scoped report artifacts, and backup/restore utilities |

### Data and limitations

Meridian Works and the other bundled organizations are fictional. The repeatable data and case results demonstrate the workflow; their associations, evaluations, and financial scenarios are not evidence of real organizational impact or savings. See [Risks and limitations](docs/RISKS_AND_LIMITATIONS.md) and the [data dictionary](docs/.legacy/DATA_DICTIONARY.md).

## Technical overview

### Architecture

The React and TypeScript web application communicates with a Python FastAPI backend. The backend enforces tenant and role scope, runs validated analytics, retrieves approved knowledge, and manages interventions and audit records.

Native mode serves the web application and API together with SQLite. The optional Docker Compose stack adds PostgreSQL with pgvector, Redis, Celery workers and scheduling, and a reverse proxy. Alembic manages database migrations. See [System architecture](docs/architecture/README.md).

### Assistant and AI behavior

The default assistant is a deterministic analytical orchestrator. Optional OpenAI integration explains authorized, already-calculated evidence through the governed AI path; it does not generate unrestricted SQL or execute actions. Reporting accountability questions use local calculations even when live explanation is selected. Default retrieval combines keyword and lexical hashed-vector rankings. Optional local semantic embeddings and the PostgreSQL vector path are described in the existing AI configuration.

### Security and access controls

Server-side controls restrict organization and team access, suppress small groups, and record sensitive workflow decisions. Authentication uses generated passwords stored as hashes, session rotation, and origin checks. Local analysis is available without model credentials. Optional live explanation uses server-side configuration and an approved data boundary. Human approval controls intervention activation and reviewed learning.

## Getting started

### Requirements

- Python 3.13
- A modern browser
- Node.js 22 only when rebuilding the web application

First setup downloads pinned Python dependencies. The repository includes the frontend assets needed for local launch.

### Run locally

From the repository root, run the native launcher. On Windows, use `py -3.13` in place of `python3.13`.

```bash
python3.13 scripts/run_local.py
```

Open [ActionLoop AI](http://localhost:8080/sign-in). The launcher creates an isolated Python environment, generates local credentials, applies the SQLite migrations, seeds the fictional workspace, and starts the application and source simulator. Stop it with **Ctrl+C**; restart with the same command to keep local records.

Choose **Analyst** or **Administrator** and use the matching installation-generated password in the private `credentials.local.txt` file. The sign-in screen also accepts the file through **Use a sign-in file** where available. To review an analyst's work as an approver, open **Approver** in a separate browser profile or private window. Keep the generated credentials file on the installation machine.

### Try the workflow

On **Dashboard**, select **2026-Q3** and reset the filters. Ask one of these questions through **Ask ActionLoop**:

- "Which team needs attention this quarter, and why?"
- "Do engagement and performance move together?" Choose attendance if asked to clarify the outcome.
- "Which team should we check on first?"
- "What could we try first?" Inspect the alternatives, guidance, and recommendation basis.
- "What changed in engagement this quarter?"

Continue with [the workload case](docs/guides/WORKLOAD_CASE.md) for independent approval, a fictional pilot, monitoring, evaluation, and a recorded disposition.

## Testing and deployment

### Testing

Follow [Testing and validation](docs/TESTING_AND_VALIDATION.md) for backend and script tests, TypeScript checks, the production frontend build, browser and deterministic API checks, and the assistant benchmark. The [final submission report](FINAL_SUBMISSION_REPORT.md) records local results, optional skips, hosted evidence, and the GitHub Actions account blocker.

### Deployment

The same source can run on a Docker-capable environment with Docker Compose. For a containerized loopback preview, install the core Python dependencies and run:

```bash
python scripts/deploy.py local
```

For a shared HTTPS service, use a suitable host, DNS, private configuration, access controls, and persistent storage. See [Platform-neutral deployment and optional provider references](docs/deployment/README.md). Provider-specific workflows are manual; the validation workflow keeps its automatic push and pull-request triggers.

## Project resources

| Location | Contents |
|---|---|
| [apps/web](apps/web/) | React and TypeScript workspace, browser assets, and build commands |
| [services/api](services/api/) | FastAPI, analytics, authorization, migrations, and backend tests |
| [data](data/) | Synthetic source data, manifests, and sample import files |
| [scripts](scripts/) | Native startup, Compose tooling, benchmark, acceptance, and recovery |
| [infrastructure](infrastructure/) | Container and edge configuration, plus optional hosting support |
| [docs](docs/README.md) | Demo, architecture, data, API, testing, and optional deployment documentation |
| [Presentation](Presentation/) and [artifacts](artifacts/) | Presentation and historical demonstration evidence |
| [Final checklist](FINAL_SUBMISSION_CHECKLIST.md) and [final report](FINAL_SUBMISSION_REPORT.md) | Requirements audit and evidence summary |

### Presentations and repository

- [Executive pitch presentation (PowerPoint)](Presentation/ActionLoop_AI_Executive_Pitch_Updated_V2.pptx)
- [48 × 36 poster (JPEG)](Presentation/ActionLoop_AI_Poster_48x36.jpg)
- [GitHub repository](https://github.com/boratonAJ/ActionLoop-AI-V2)
- [Repository QR code](docs/actionloop-github-qr.png) (opens `http://localhost:8080` only on the device running the app; it is not a public access link)

### Group 3 members

- [Olabode Ajayi](https://github.com/boratonAJ)
- [Mariam Zain](https://github.com/mzain22-bot)
- [Ria Mathur](https://github.com/RiaMathur25)
- [Franbon Ahmed Mohammed](https://github.com/FranbonAhmed)

Franbon Ahmed Mohammed and Ajayi Olabode contributed product, integration, verification, and documentation work. The [contribution record](docs/CONTRIBUTIONS.md) maps credited Git names and aliases to files, behavior, commits, and pull requests.

## License

This project is licensed under the [MIT License](LICENSE).
