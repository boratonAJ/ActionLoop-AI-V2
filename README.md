# ActionLoop AI

ActionLoop AI helps managers turn workforce engagement signals into decisions they can explain, approve, and evaluate. It brings surveys, feedback themes, operational outcomes, and intervention records into the same workspace. The course deliverable is the source repository and a working local application. The bundled fictional data let you exercise the entire workflow without a cloud account or a paid model.

## Business problem and users

Engagement reports often show which measures changed without explaining where to investigate, who should act, or how to tell whether an intervention helped. Executives compare authorized units and departments. Managers and analysts inspect team-level evidence, ask follow-up questions, and draft actions. Independent approvers review the decision and safeguards. Administrators manage data governance and configuration.

## What you can do

- Filter executive, department, and team views by reporting quarter and scope. Compare engagement, attendance, productivity, and other registered measures with coverage and limitations visible.
- Ask a question in your own words. Confirm ambiguous metrics or scope, open a matching chart, and inspect calculated evidence and approved guidance separately.
- Verify and save an insight, compare action alternatives, and submit a draft for independent approval. Track ownership, tasks, check-ins, and completion in the same intervention record.
- Evaluate a completed intervention against its planned baseline and comparison when coverage permits. Record a disposition, document uncertainty, and submit a lesson for review.
- Preview and validate synthetic source imports before publication. Use Growth for governed measurement, Reporting for management follow-up, and Impact & learning for trials, reviewed lessons, and finance scenarios.

**Decision workflow**

Question → authorized analysis → evidence and recommendation → human decision → execution and monitoring → evaluation → reviewed learning.

## Run locally

Use Python 3.13 and a modern browser. First setup downloads pinned Python dependencies. The repository includes the frontend assets needed for the local launch. Node.js 22 is used when rebuilding the web application.

From the repository root, run the native launcher. On Windows, use the Python launcher prefix `py -3.13` in place of `python3.13`.

```bash
python3.13 scripts/run_local.py
```

Open [ActionLoop AI](http://localhost:8080/sign-in). The launcher creates an isolated Python environment, generates local credentials, applies the SQLite migrations, seeds the fictional workspace, and starts the application and source simulator. Stop it with **Ctrl+C** in the terminal. Restart with the same command to keep the local records.

Choose **Analyst** or **Administrator** and use the matching installation-generated password in the private `credentials.local.txt` file. The sign-in screen also accepts the file through **Use a sign-in file** where available. Open **Approver** in a separate browser profile or private window to review an analyst’s work. Keep the generated file on the installation machine.

## Try a manager’s case

Start on **Dashboard** with **2026-Q3** and reset the filters. Ask one of these questions through **Ask ActionLoop**.

- "Which team needs attention this quarter, and Why?"
- “Do engagement and performance move together?” Choose attendance if asked to clarify the outcome.
- “Which team should we check on first?”
- “What could we try first?” Inspect the alternatives, guidance, and recommendation basis.
- “What changed in engagement this quarter?”

Use [the workload case](docs/guides/WORKLOAD_CASE.md) to continue through an independent approval, a fictional pilot, monitoring, evaluation, and a recorded disposition.

## Architecture

The React and TypeScript web application talks to a Python FastAPI backend. The backend enforces tenant and role scope, runs validated analytics, retrieves approved knowledge, and manages interventions and audit records. Native mode serves the web application and API together with SQLite. The optional Docker Compose stack adds PostgreSQL with pgvector, Redis, Celery workers and scheduling, and a reverse proxy. Alembic manages database migrations. [System architecture](docs/architecture/README.md)

## Data, security, and limitations

Meridian Works and the other bundled organizations are fictional. The repeatable dataset and case results illustrate the workflow. Their associations, evaluations, and financial scenarios provide no evidence of real organizational impact or savings. [Data dictionary](docs/.legacy/DATA_DICTIONARY.md) · [Risks and limitations](docs/RISKS_AND_LIMITATIONS.md)

Server-side controls restrict organization and team access, suppress small groups, and record sensitive workflow decisions. Authentication uses generated passwords stored as hashes, session rotation, and origin checks. Local analysis is available without model credentials. Optional live explanation uses server-side configuration and an approved data boundary. Human approval controls intervention activation and reviewed learning.

## Testing

Run the commands in [Testing and validation](docs/TESTING_AND_VALIDATION.md) for backend and script tests, TypeScript, the production frontend build, browser and deterministic API checks, and the assistant benchmark. The [final submission report](FINAL_SUBMISSION_REPORT.md) records local results, optional skips, hosted evidence, and the GitHub Actions account blocker.

## Optional deployment

Run the same source on any suitable Docker-capable environment with Docker Compose. For a containerized loopback preview, install the core Python dependencies and run `python scripts/deploy.py local`. For a shared HTTPS service, use a suitable host, DNS, private configuration, access controls, and persistent storage. [Platform-neutral deployment and optional provider references](docs/deployment/README.md)

The provider-specific workflows are manual. The validation workflow keeps its automatic push and pull-request triggers.

## Repository table of contents

| Location | Contents |
| --- | --- |
| [apps/web](apps/web/) | React and TypeScript workspace, browser assets and build commands |
| [services/api](services/api/) | FastAPI, analytics, authorization, migrations, and backend tests |
| [data](data/) | Synthetic source data, manifests, and sample import files |
| [scripts](scripts/) | Native startup, Compose tooling, benchmark, acceptance, and recovery |
| [infrastructure](infrastructure/) | Container and edge configuration, plus optional hosting support |
| [docs](docs/README.md) | Demo, architecture, data, API, testing, and optional deployment documentation |
| [Presentation](Presentation/) and [artifacts](artifacts/) | Presentation and historical demonstration evidence |
| [Final checklist](FINAL_SUBMISSION_CHECKLIST.md) and [final report](FINAL_SUBMISSION_REPORT.md) | Requirements audit and evidence summary |

## Team contributions

Franbon Ahmed Mohammed and Ajayi Olabode contributed product, integration, verification, and documentation work. The contribution record maps the credited Git names and aliases to files, behavior, commits, and pull requests. [Contributions](docs/CONTRIBUTIONS.md)
