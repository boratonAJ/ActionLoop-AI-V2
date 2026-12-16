# Optional live model

Ask ActionLoop runs its analytical workflow locally. The backend interprets the question, resolves scope, asks for clarification, selects the registered analytical service, calculates official results, and applies privacy checks. Intervention approval stays in the existing human review workflow.

The optional provider arranges verified findings using a catalog of fact categories, opaque references, and approved phrasing. The backend validates the Responses API envelope, the structured answer, the returned references, and the framing. It resolves references to original facts only after validation, preserves the local evidence limits, and keeps the local analytical reference alongside the accepted result. Approved guidance and reviewed lessons remain in the workspace.

The provider request contains the analytical intent, fact categories, opaque aliases, and the allowed response schema. In live OpenAI mode the backend reads the key via `OPENAI_API_KEY` or the existing `OPENAI_API_KEY_FILE` secret mount setting and is used as an HTTPS authorization header. Responses use `store: false`. Use the provider’s policies when evaluating retention. [Responses API reference](https://developers.openai.com/api/reference/resources/responses/methods/create) · [Structured Outputs guide](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses)

A configured OpenAI mode requires explicit synthetic-egress consent for fictional workspaces. A real-data workspace requires its own current model-specific approval. Global and tenant budgets reserve capacity together before a request. The transport bounds request bytes, response bytes, output tokens, and network timeouts. The single configurable connection retry applies only while establishing the connection. Refusal, malformed output, HTTP errors, and response-read timeouts retain the original local answer with a safe diagnostic.

## Offline modes

- **Local analysis.** Start with `ENABLE_LIVE_AI=false` to run the full analytical workflow.
- **Offline preview.** In a local or test environment, use `ENABLE_LIVE_AI=true` and `AI_PROVIDER_MODE=mock`. For a fictional workspace, turn **Offline model preview** on and ask a question with calculated evidence. The UI labels the preview, and it consumes zero provider tokens and zero provider budget.

## Enable live mode from the VS Code terminal

### Classroom GW Azure OpenAI

In this WSL workspace, choose **Terminal → Run Task → Configure GW Azure OpenAI**. Enter your professor’s assigned resource name and deployment name. The resource is the portion before `.openai.azure.com`, such as `gw-sb-02`. The deployment must support Azure OpenAI Responses with Structured Outputs. Use the name from the course instructions. [Azure OpenAI Responses API](https://learn.microsoft.com/azure/cognitive-services/openai/quickstart)

The wizard uses `GW_AZURE_OPENAI_KEY` from your terminal environment first and reuses a saved key for the same resource. It prompts securely when the key is missing. Choose a daily request limit or accept one request per day for an initial test, then type `ENABLE` to save the server settings. Restart with **Terminal → Run Task → Restart ActionLoop AI**, then use the **Live AI** switch beneath the question box. Run the setup task again and choose to replace the saved key if it is revoked. If the key is exported in your environment, update that environment value first. ActionLoop uses local budgeting estimates. Azure controls the sandbox’s actual limits and charges.

The classroom integration uses the course’s assigned Azure resource and requires fictional workspaces. A hosted installation also requires synthetic data mode and explicit approval for external processing. A rejected or unavailable provider leaves the calculated answer available. The saved status shows the error category for the account that sent the question. [Hosted provider setup](HOSTED_PROTOTYPE.md#connect-an-optional-ai-provider)

### Direct OpenAI

1. Create a secret key for your OpenAI API project. Choose a Responses API model that supports Structured Outputs and check its standard input and output prices per million tokens. [API keys](https://platform.openai.com/api-keys) · [Model catalog](https://developers.openai.com/api/docs/models) · [Pricing](https://developers.openai.com/api/docs/pricing)
2. In VS Code, select **Terminal → New Terminal** in the WSL project window. Run this from the ActionLoop folder. The wizard prompts for the model, prices, and key. Paste the key at the hidden **Server-side OpenAI API key** prompt and type `ENABLE` when ready. The wizard saves the key as `OPENAI_API_KEY` in the project’s private `.env` file.

   ```bash
   .venv/bin/python scripts/configure_live.py --requests 1 --daily-usd 0.05
   ```

3. Stop the previous ActionLoop server with **Ctrl+C** in its terminal. Start the app using the saved configuration.

   ```bash
   .venv/bin/python scripts/run_local.py --skip-install --port 8080
   ```

4. Sign in to the fictional **Meridian Works** workspace. In **Ask ActionLoop**, turn **Live AI** on and send “What changed in engagement in 2026-Q3?” once. Look for **AI-assisted evidence presentation** above the accepted explanation. The request can incur an OpenAI API charge. [Open ActionLoop](http://localhost:8080/sign-in)

Once configured, use the **Live AI** switch beneath the question box. **Off** runs local analysis. **On** requests a model presentation for eligible questions. Your switch choice survives a refresh in the same signed-in browser tab. Signing out clears it. The key stays in the server configuration.

The startup command with `ENABLE_LIVE_AI=false` selects offline mode even if you saved a key. To return to offline mode in the saved settings, run `.venv/bin/python scripts/configure_live.py --disable` and restart the app.

## One controlled live test later in WSL

Run this deliberately after you choose to authorize a paid request. Use an API project with access to a Responses API model that supports Structured Outputs. Look up its current standard input and output prices per million tokens. [Model catalog](https://developers.openai.com/api/docs/models) · [API pricing](https://developers.openai.com/api/docs/pricing)

1. From the ActionLoop project directory, open an interactive WSL terminal. Run the following in one block. The prompts keep the key out of shell history and hide it while you type. This starts a separate local process on port 8186 and uses the existing native SQLite database.

   ```bash
   (
     set +x
     set -e
     read -rsp 'OpenAI API key (hidden): ' OPENAI_API_KEY
     printf '\n'
     read -rp 'Approved Structured Outputs model ID: ' OPENAI_MODEL
     read -rp 'USD per million input tokens: ' AI_INPUT_USD_PER_MILLION
     read -rp 'USD per million output tokens: ' AI_OUTPUT_USD_PER_MILLION
     export OPENAI_API_KEY OPENAI_MODEL AI_INPUT_USD_PER_MILLION AI_OUTPUT_USD_PER_MILLION
     export OPENAI_API_KEY_FILE= DATABASE_URL_FILE= REDIS_URL= REDIS_URL_FILE=
     export DATABASE_URL="sqlite:///$PWD/.local/actionloop.db"
     export ENVIRONMENT=local COOKIE_SECURE=false AI_PROVIDER_MODE=openai
     export ALLOWED_ORIGINS=http://localhost:8186,http://127.0.0.1:8186
     export ENABLE_LIVE_AI=true APPROVE_SYNTHETIC_EGRESS=true
     export AI_DAILY_REQUESTS=1 AI_DAILY_USD=0.05 AI_MAX_OUTPUT_TOKENS=1800
     export AI_TIMEOUT_SECONDS=30 AI_CONNECT_RETRIES=0
     .venv/bin/python scripts/check_live_configuration.py
     cd services/api
     exec ../../.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8186
   )
   ```

2. Open <http://localhost:8186/sign-in> in a private browser window. Sign in to the fictional **Meridian Works** workspace. In Ask ActionLoop, turn **Live AI** on and send **What changed in engagement in 2026-Q3?** once.
3. Check for **AI-assisted evidence presentation**, the local analytical reference, and the **View evidence** card. If the provider fails, use the local answer and the diagnostic category in the status panel. The one-request allowance retains the reservation for a failed attempt.
4. Stop the test server with **Ctrl+C** and close the private window. The test key lives in that server process’s environment.

The configuration script in step 1 checks settings locally. Mocked acceptance covers provider behavior and output validation. Service access, model compatibility for the selected project, and billing are verified during your controlled request.
