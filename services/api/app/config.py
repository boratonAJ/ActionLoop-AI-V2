"""One configuration contract for native, container, staging and production."""
from __future__ import annotations
import os
from pathlib import Path
from urllib.parse import urlparse
from dotenv import load_dotenv
ROOT = Path(__file__).resolve().parents[3]
load_dotenv(ROOT / '.env', override=False)
def secret(name: str, default: str = '') -> str:
    path = os.getenv(name + '_FILE')
    if path:
        value = Path(path).read_text(encoding='utf-8').strip()
        if not value: raise RuntimeError(f'{name}_FILE is empty.')
        return value
    return os.getenv(name, default)
def boolean(name: str, default: str = 'false') -> bool:
    value=os.getenv(name,default).lower()
    if value not in ('true','false'): raise RuntimeError(f'{name} must be true or false.')
    return value=='true'
DATA = Path(os.getenv('ACTIONLOOP_DATA_DIR', str(ROOT / '.local')))
DATA.mkdir(parents=True, exist_ok=True)
DATABASE_URL = secret('DATABASE_URL', f'sqlite:///{DATA / "actionloop.db"}')
JWT_SECRET = secret('JWT_SECRET_KEY')
ENVIRONMENT = os.getenv('ENVIRONMENT', 'local')
DATA_MODE = os.getenv('DATA_MODE', 'synthetic')
ORIGINS = [x.strip().rstrip('/') for x in os.getenv('ALLOWED_ORIGINS', 'http://localhost:8080,http://127.0.0.1:8080').split(',') if x.strip()]
MIN_CELL = max(10, int(os.getenv('MIN_CELL_SIZE', '10')))
TOKEN_MINUTES = 15
SESSION_HOURS = 8
COOKIE_SECURE = boolean('COOKIE_SECURE')
REDIS_URL = secret('REDIS_URL')
LIVE_AI = boolean('ENABLE_LIVE_AI')
# Compatibility for v1: ENABLE_LIVE_AI is the operator's explicit opt-in.
AI_APPROVED = boolean('APPROVE_SYNTHETIC_EGRESS', 'true' if LIVE_AI else 'false')
OPENAI_KEY = secret('OPENAI_API_KEY')
OPENAI_MODEL = os.getenv('OPENAI_MODEL', '')
AI_DAILY_REQUESTS = max(0, int(os.getenv('AI_DAILY_REQUESTS', '1000')))
AI_DAILY_USD = max(0., float(os.getenv('AI_DAILY_USD', '25')))
INPUT_USD_PER_M = float(os.getenv('AI_INPUT_USD_PER_MILLION', '0'))
OUTPUT_USD_PER_M = float(os.getenv('AI_OUTPUT_USD_PER_MILLION', '0'))
AI_MAX_OUTPUT_TOKENS = max(512, min(12000, int(os.getenv('AI_MAX_OUTPUT_TOKENS','3000'))))
AI_TIMEOUT_SECONDS = max(10, min(180, int(os.getenv('AI_TIMEOUT_SECONDS','60'))))
AGENT_REQUESTS_PER_MINUTE = max(1, int(os.getenv('AGENT_REQUESTS_PER_MINUTE','60')))
# Credentials are resolved by name on the server, never accepted as client URLs.
CONNECTOR_ALLOWED_HOSTS = {x.strip().lower() for x in os.getenv('CONNECTOR_ALLOWED_HOSTS','').split(',') if x.strip()}

def validate() -> None:
    if len(JWT_SECRET) < 48:
        raise RuntimeError('JWT_SECRET_KEY must contain at least 48 characters. Run scripts/setup.py.')
    if ENVIRONMENT not in ('local','test','staging','production'):
        raise RuntimeError('Unknown ENVIRONMENT.')
    if DATA_MODE not in ('synthetic','real'):
        raise RuntimeError('DATA_MODE must be synthetic or real.')
    if not ORIGINS or any(x=='*' for x in ORIGINS):
        raise RuntimeError('Explicit application origins are required.')
    if ENVIRONMENT in ('staging','production'):
        if not COOKIE_SECURE: raise RuntimeError('Hosted environments require secure cookies and HTTPS.')
        if not DATABASE_URL.startswith('postgresql+psycopg://'):
            raise RuntimeError('Hosted environments require PostgreSQL with psycopg.')
        if not REDIS_URL: raise RuntimeError('Hosted environments require Redis and the worker stack.')
        for origin in ORIGINS:
            parsed=urlparse(origin)
            if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.query or parsed.path not in ('','/'):
                raise RuntimeError('Hosted application origins must be explicit HTTPS origins.')
    if LIVE_AI and not (OPENAI_KEY and OPENAI_MODEL and INPUT_USD_PER_M>0 and OUTPUT_USD_PER_M>0 and AI_DAILY_REQUESTS>0 and AI_DAILY_USD>0):
        raise RuntimeError('Live AI requires a server key, accessible model, positive rates and a configured spending allowance.')
