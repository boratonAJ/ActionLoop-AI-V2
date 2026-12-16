"""Isolated fictional test database. Never operates on an installation's data."""
import json, os, secrets, tempfile
from pathlib import Path
import pytest

TEST_DIR=Path(tempfile.mkdtemp(prefix='actionloop-tests-'))
os.environ.update(ACTIONLOOP_DATA_DIR=str(TEST_DIR),DATABASE_URL=f'sqlite:///{TEST_DIR / "test.db"}',
    DATABASE_URL_FILE='',ENVIRONMENT='test',DATA_MODE='synthetic',JWT_SECRET_KEY=secrets.token_urlsafe(64),
    JWT_SECRET_KEY_FILE='',ALLOWED_ORIGINS='http://testserver',ENABLE_LIVE_AI='false',APPROVE_SYNTHETIC_EGRESS='false',
    # Shared fictional accounts exercise many requests in fast CI runs.
    # Rate-limit tests set their own threshold and assert the 429 response.
    AGENT_REQUESTS_PER_MINUTE='10000',AI_PROVIDER_MODE='openai',OPENAI_API_KEY='',OPENAI_API_KEY_FILE='',REDIS_URL='',REDIS_URL_FILE='',
    SEED_CREDENTIALS_JSON='',SEED_CREDENTIALS_FILE=str(TEST_DIR/'credentials.json'))
from app.db import Base,engine,SessionLocal
from app.models import *
from app.seed import seed,ACCOUNTS
from app.main import app
from fastapi.testclient import TestClient

PASSWORD=secrets.token_urlsafe(22)
(TEST_DIR/'credentials.json').write_text(json.dumps({a[0]:PASSWORD for a in ACCOUNTS}))

@pytest.fixture(scope='session',autouse=True)
def database():
    Base.metadata.create_all(engine);seed(export=False)
    yield
    engine.dispose()

@pytest.fixture(scope='session')
def actors(database):
    clients={}
    for name in ['admin','executive','manager','analyst','approver','reviewer1','reviewer2','auditor','care','factory']:
        c=TestClient(app,headers={'X-Requested-With':'ActionLoop','Origin':'http://testserver'})
        response=c.post('/api/v1/auth/login',json={'email':name+'@actionloop.local','password':PASSWORD})
        assert response.status_code==200,response.text
        c.headers['Authorization']='Bearer '+response.json()['access_token'];clients[name]=c
    yield clients
    for c in clients.values():c.close()

@pytest.fixture
def admin(actors):return actors['admin']
@pytest.fixture
def db(database):
    with SessionLocal() as s:yield s


@pytest.fixture(autouse=True)
def block_external_model_transport(monkeypatch):
    from app import provider

    def offline_only():
        raise AssertionError('Tests must install a mock transport for the external model.')

    monkeypatch.setattr(provider, '_transport', offline_only)


def mock_openai(monkeypatch, responder):
    import httpx
    from app import provider

    def send(request):
        assert request.url == httpx.URL(provider.ENDPOINT)
        assert request.method == 'POST'
        return responder(str(request.url), request.headers, json.loads(request.content))

    monkeypatch.setattr(provider, '_transport', lambda: httpx.MockTransport(send))
