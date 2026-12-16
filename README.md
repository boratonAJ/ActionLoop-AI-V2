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

At a high level, ActionLoop separates the user interface, authorized analysis, optional model explanation, and human decisions:

```mermaid
flowchart LR
    U[Users] --> W[React web workspace]
    W <--> A[FastAPI: access controls and workflows]
    A <--> D[(Data and approved knowledge)]
    A --> C[Deterministic analytics]
    C --> V[Evidence and response validation]
    C -. Optional explanation .-> L[OpenAI or GW Azure OpenAI]
    L -. Model response .-> V
    V --> A
    A --> H[Human approval and action]
```

![ActionLoop AI architecture: analytical routing, evidence, optional LLM explanations, and human approval](Presentation/ActionLoopAiArchitecture.png)

The backend enforces tenant and role scope, retrieves approved knowledge, and records interventions and audit events. Native mode serves the React/TypeScript application and FastAPI backend with SQLite and a synthetic source simulator. The optional Docker Compose stack adds PostgreSQL with pgvector, Redis, Celery workers and scheduling, and a reverse proxy; the production overlay adds an HTTPS edge. Alembic manages database migrations. See [System architecture](docs/architecture/README.md).

#### Local deployment options

| | Native local | Docker Compose local |
|---|---|---|
| Application | FastAPI serves the web application; a local process runs the source simulator | Separate web, API, simulator, worker, and scheduler containers |
| Storage and jobs | SQLite and local jobs | PostgreSQL with pgvector, Redis, and Celery |
| Prerequisites | Python 3.13; no Docker required | Python 3.13, Docker Engine or Desktop, and Compose 2.30+ |

The two modes use separate data stores; starting one does not migrate or synchronize the other's records.

**Docker Compose topology**

```mermaid
flowchart LR
    subgraph stack[Docker Compose]
        Web[Web and reverse proxy] --> API[FastAPI]
        API --> DB[(PostgreSQL and pgvector)]
        API --> Redis[(Redis)]
        API --> Source[Synthetic source simulator]
        Redis <--> Jobs[Celery worker and scheduler]
        Jobs --> DB
        Init[Initializer and migrations] --> DB
    end
    Browser[Browser] --> Web
```

Compose uses named volumes for PostgreSQL, Redis, and application data. The local web and API ports bind to loopback; the optional production overlay adds a Caddy HTTPS edge. Model providers remain optional external services, not local LLM containers.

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

From the repository root, run the native launcher:

```bash
python3.13 scripts/run_local.py
```

On Windows, use `py -3.13 scripts/run_local.py`. Platform-specific shortcuts are grouped in [scripts/startup](scripts/startup/):

| Platform | Startup shortcut |
|---|---|
| Windows | Double-click [Start-ActionLoop.cmd](scripts/startup/Start-ActionLoop.cmd), or run [Start-ActionLoop.ps1](scripts/startup/Start-ActionLoop.ps1) in PowerShell |
| macOS / Linux | Run [start-actionloop.sh](scripts/startup/start-actionloop.sh) with `sh scripts/startup/start-actionloop.sh` |
| Azure for Students | Use [deploy-azure-student.sh](scripts/startup/deploy-azure-student.sh) or [deploy-azure-student.cmd](scripts/startup/deploy-azure-student.cmd); see the [Azure guide](docs/deployment/AZURE.md) |

Open [ActionLoop AI](http://localhost:8080/sign-in). The launcher creates an isolated Python environment, generates local credentials, applies the SQLite migrations, seeds the fictional workspace, and starts the application and source simulator. Stop it with **Ctrl+C**; restart with the same command to keep local records.

Choose **Analyst** or **Administrator** and use the matching installation-generated password in the private `credentials.local.txt` file. The sign-in screen also accepts the file through **Use a sign-in file** where available. To review an analyst's work as an approver, open **Approver** in a separate browser profile or private window. Keep the generated credentials file on the installation machine.

### Run locally with Docker Compose

Install Docker Engine or Desktop with Compose 2.30+ and start Docker. From the repository root, create a Python 3.13 virtual environment if you do not already have `.venv`, then install the deployment dependencies and start the stack:

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r services/api/requirements-core.txt
.venv/bin/python scripts/deploy.py local
```

On Windows, use `py -3.13 -m venv .venv` and replace `.venv/bin/python` with `.\.venv\Scripts\python.exe` in PowerShell. The first build needs access to dependency and image registries. The launcher creates private configuration and credentials, builds the images, starts PostgreSQL and Redis, and runs migrations and initialization before starting the application.

Stop the native app first: both options use port 8080 by default. Open [the local sign-in page](http://localhost:8080/sign-in) and use the generated `credentials.local.txt` file. To inspect or stop the stack:

```bash
.venv/bin/python scripts/deploy.py local --action status
.venv/bin/python scripts/deploy.py local --action down
```

Stopping the stack this way preserves its named volumes and data. For details, overlays, and recovery, see [Docker and hosting setup](docs/deployment/README.md).

### Configure local AI and connectors

**No API key is needed for local analysis.** The default assistant uses deterministic analytics and local retrieval, not a local LLM. OpenAI and GWU's classroom Azure OpenAI are optional external providers; select one at a time. Review your provider's data policy and costs before enabling external requests. The classroom Azure integration is restricted to fictional workspaces.

The first local launch creates private `.env` and `.env.connectors` files. Keep them and `credentials.local.txt` private; never commit them or enter keys in the browser. The tracked [.env.example](.env.example) and [.env.connectors.example](.env.connectors.example) are templates, not files for real credentials. Do not replace generated database or authentication secrets with template placeholders.

#### Enable an external model

1. Start the application once as described above, then stop it. In a terminal at the repository root, run **one** of the following interactive wizards. In Windows PowerShell, replace `.venv/bin/python` with `.\.venv\Scripts\python.exe`.

   ```bash
   # Direct OpenAI
   .venv/bin/python scripts/configure_live.py --provider openai --requests 1 --daily-usd 0.50

   # GWU classroom Azure OpenAI
   .venv/bin/python scripts/configure_live.py --provider azure --requests 1 --daily-usd 0.50
   ```

2. Provide the OpenAI model and key, or the assigned classroom resource, deployment, and key, when prompted. The key prompt is hidden. For direct OpenAI, provide current input and output prices per million tokens; for Azure, the wizard uses local estimates unless `--input-rate` and `--output-rate` are supplied. Choose accurate rates and limits for your account: local budgets are estimates, not provider billing caps. Type `ENABLE` only after approving synthetic-data egress.
3. Restart the local application, sign in to a fictional workspace, and turn on **Live AI** in **Ask ActionLoop**. Ask an eligible question such as “What changed in engagement in 2026-Q3?” A provider request can incur charges; an unavailable or rejected explanation leaves the local analysis available.

The wizard writes these server-side settings to `.env`. If editing manually, update existing entries rather than adding duplicates, replace placeholders with your own values, and use positive, current rates:

| Setting | Purpose |
|---|---|
| `ENABLE_LIVE_AI=true` | Enable the optional model path |
| `AI_PROVIDER_MODE=openai` or `AI_PROVIDER_MODE=azure` | Select direct OpenAI or GWU classroom Azure |
| `APPROVE_SYNTHETIC_EGRESS=true` | Explicitly permit the governed external request for fictional data |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | Direct OpenAI key and Responses API model ID |
| `GW_AZURE_OPENAI_RESOURCE`, `GW_AZURE_OPENAI_DEPLOYMENT`, `GW_AZURE_OPENAI_KEY` | Assigned resource name such as `gw-sb-02`, deployment name, and classroom key; use the resource name, not a URL |
| `AI_INPUT_USD_PER_MILLION`, `AI_OUTPUT_USD_PER_MILLION` | Positive input and output price estimates |
| `AI_DAILY_REQUESTS`, `AI_DAILY_USD` | Positive request and spending allowances |

Use a model or deployment that supports the Responses API and Structured Outputs. Exported environment variables override `.env`; update or unset conflicting values before restarting. To check configuration without a network request, run `.venv/bin/python scripts/check_live_configuration.py` (use the Windows interpreter path above on Windows). This does not verify the key, model access, or billing. To disable external AI, run `.venv/bin/python scripts/configure_live.py --disable` and restart. See [Optional live model](docs/.legacy/PHASE_7_LIVE_MODEL.md) for provider details and data boundaries.

#### Configure source connectors

`.env.connectors` holds optional **source-system** credentials for Docker Compose; it is not the model configuration file. Leave it empty for the bundled synthetic demonstration. For an approved external source, follow the [source-system contract](docs/release-v2/SOURCE_CONTRACT.md): an administrator registers the HTTPS endpoint and token variable name in `.local/source-systems.json`, then puts that token variable in private `.env.connectors` and recreates the Compose services.

For example, if the registry's `token_env` is `CONTACT_CENTER_SOURCE_TOKEN`, add this line to the private `.env.connectors` file, replacing the placeholder with the actual source token:

```dotenv
CONTACT_CENTER_SOURCE_TOKEN=<your-source-token>
```

Native mode does **not** automatically load `.env.connectors`: set the registered token variable in the server environment or private `.env` instead, and set `SOURCE_SYSTEMS_JSON_FILE` as described in the contract. Do not put keys in the source registry or browser.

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

For a [local Docker preview](#run-locally-with-docker-compose), follow the setup above. For a shared HTTPS service, use a suitable host, DNS, private configuration, access controls, and persistent storage. See [Platform-neutral deployment and optional provider references](docs/deployment/README.md). Provider-specific workflows are manual; the validation workflow keeps its automatic push and pull-request triggers.

Compose configuration is grouped in [deployment/compose](deployment/compose/). When invoking Compose directly from the repository root, preserve the project directory so existing volumes, configuration, and relative paths are used:

```bash
docker compose --project-directory . -f deployment/compose/docker-compose.yml config --quiet
```

Run `python scripts/setup.py` first to create the private configuration required by Compose. Add the relevant overlay with another `-f` option; see the [deployment guide](docs/deployment/README.md).

## Project resources

| Location | Contents |
|---|---|
| [apps/web](apps/web/) | React and TypeScript workspace, browser assets, and build commands |
| [services/api](services/api/) | FastAPI, analytics, authorization, migrations, and backend tests |
| [data](data/) | Synthetic source data, manifests, and sample import files |
| [scripts/startup](scripts/startup/) | Windows, macOS/Linux, and Azure startup shortcuts |
| [scripts](scripts/) | Native launcher, Compose tooling, benchmark, acceptance, and recovery |
| [deployment/compose](deployment/compose/) | Base Docker Compose configuration and deployment overlays |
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
