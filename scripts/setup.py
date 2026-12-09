"""Generate local-only secrets once. Never resets an existing password or dataset."""
from pathlib import Path
import json, os, secrets
ROOT=Path(__file__).resolve().parents[1]
LOCAL=ROOT/'.local';LOCAL.mkdir(exist_ok=True)
EMAILS=['admin','executive','manager','analyst','approver','hr','reviewer1','reviewer2','auditor','care','factory']
creds=LOCAL/'credentials.json'
if not creds.exists():
    creds.write_text(json.dumps({f'{x}@actionloop.local':secrets.token_urlsafe(18) for x in EMAILS},indent=2))
    try:creds.chmod(0o600)
    except OSError:pass
passwords=json.loads(creds.read_text())
readable=ROOT/'credentials.local.txt'
readable.write_text('ACTIONLOOP AI — LOCAL FICTIONAL DEMO ACCOUNTS\nKeep this file private. Each account has a different generated password.\n\n'+'\n'.join(f'{email:32s} {password}' for email,password in passwords.items())+'\n\nUse analyst to propose, approver to approve, and admin to administer.\nReviewer 1 and Reviewer 2 must be operated by different real reviewers for genuine independent labeling.\n')
try:readable.chmod(0o600)
except OSError:pass
env=ROOT/'.env'
if not env.exists():
    env.write_text('\n'.join([
      'ENVIRONMENT=local','DATA_MODE=synthetic','SEED_SYNTHETIC=true',f'JWT_SECRET_KEY={secrets.token_urlsafe(64)}',f'POSTGRES_PASSWORD={secrets.token_urlsafe(32)}',f'REDIS_PASSWORD={secrets.token_urlsafe(32)}',
      f'LOCAL_UID={getattr(os,"getuid",lambda:1000)()}',f'LOCAL_GID={getattr(os,"getgid",lambda:1000)()}',
      'ALLOWED_ORIGINS=http://localhost:8080,http://127.0.0.1:8080','COOKIE_SECURE=false','MIN_CELL_SIZE=10',
      'ENABLE_LIVE_AI=false','APPROVE_SYNTHETIC_EGRESS=false','OPENAI_API_KEY=','OPENAI_MODEL=',
      'AI_DAILY_REQUESTS=1000','AI_DAILY_USD=25.00','AI_INPUT_USD_PER_MILLION=0','AI_OUTPUT_USD_PER_MILLION=0','']) )
    try:env.chmod(0o600)
    except OSError:pass
# Add new optional settings without overwriting existing values or secrets.
lines=env.read_text().splitlines();keys={line.split('=',1)[0] for line in lines if '=' in line}
additions={'POSTGRES_APP_PASSWORD':secrets.token_urlsafe(32),'SOURCE_SIMULATOR_TOKEN':secrets.token_urlsafe(32),'DATA_MODE':'synthetic','SEED_SYNTHETIC':'true'}
for key,value in additions.items():
    if key not in keys:lines.append(key+'='+value)
env.write_text('\n'.join(lines)+'\n')
(ROOT/'models').mkdir(exist_ok=True)
registry=LOCAL/'source-systems.json'
if not registry.exists():registry.write_text('{}\n')
# Registry contains URLs and secret variable names only, never secret values.
try:registry.chmod(0o644)
except OSError:pass
connector_env=ROOT/'.env.connectors'
if not connector_env.exists():connector_env.write_text('# Server-side connector credentials only. Never commit this file.\n')
try:connector_env.chmod(0o600)
except OSError:pass
mail_config=ROOT/'config'/'email.env'
mail_template=ROOT/'config'/'email.env.example'
if not mail_config.exists() and mail_template.exists():
    mail_config.parent.mkdir(parents=True,exist_ok=True)
    mail_config.write_text(mail_template.read_text(encoding='utf-8'),encoding='utf-8')
if mail_config.exists():
    try:mail_config.chmod(0o600)
    except OSError:pass
print('Configuration retained or created. Open credentials.local.txt for your local account passwords.')
print('Existing provider settings were retained; new installations default to local mode. No source data were replaced.')
