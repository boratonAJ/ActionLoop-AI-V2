#!/usr/bin/env python3
"""
Generate OCI-optimized docker-compose.yml with private registry references.
"""
import argparse
import sys
from pathlib import Path

def generate_oci_compose(registry, namespace, image_name, image_tag, output_path):
    """Generate OCI docker-compose configuration."""
    
    compose_content = f"""version: '3.8'

services:
  db:
    image: pgvector/pgvector:pg17
    environment:
      POSTGRES_DB: actionloop
      POSTGRES_USER: actionloop
      POSTGRES_PASSWORD: ${{POSTGRES_PASSWORD}}
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: [CMD-SHELL, 'pg_isready -U actionloop -d actionloop']
      interval: 5s
      timeout: 5s
      retries: 30
    restart: unless-stopped
    security_opt: [no-new-privileges:true]

  redis:
    image: redis:7.4-alpine
    environment:
      REDIS_PASSWORD: ${{REDIS_PASSWORD}}
    command: [sh, -c, 'exec redis-server --requirepass "$$${{REDIS_PASSWORD}}" --appendonly yes']
    volumes:
      - redisdata:/data
    healthcheck:
      test: [CMD-SHELL, 'REDISCLI_AUTH="${{REDIS_PASSWORD}}" redis-cli ping | grep PONG']
      interval: 5s
      timeout: 5s
      retries: 30
    restart: unless-stopped
    security_opt: [no-new-privileges:true]

  initialize:
    image: {registry}/{namespace}/{image_name}-api:{image_tag}
    user: '0:0'
    cap_add: [DAC_OVERRIDE]
    env_file:
      - ./.env.connectors
    environment:
      ENVIRONMENT: production
      DATA_MODE: synthetic
      ACTIONLOOP_DATA_DIR: /app/.local
      DATABASE_URL: postgresql+psycopg://actionloop:${{POSTGRES_PASSWORD}}@db:5432/actionloop
      POSTGRES_APP_PASSWORD: ${{POSTGRES_APP_PASSWORD}}
      REDIS_URL: redis://:${{REDIS_PASSWORD}}@redis:6379/0
      JWT_SECRET_KEY: ${{JWT_SECRET_KEY}}
      ALLOWED_ORIGINS: http://${{PUBLIC_IP}}:8080,http://${{APP_DOMAIN}}
      COOKIE_SECURE: 'true'
      SEED_SYNTHETIC: 'true'
    volumes:
      - appdata:/app/.local
      - ./models:/app/models:ro
    command: [sh, -c, 'python -m alembic upgrade head && python -m app.database_permissions && python -m app.bootstrap']
    depends_on:
      db: {{condition: service_healthy}}
      redis: {{condition: service_healthy}}
    restart: 'no'

  api:
    image: {registry}/{namespace}/{image_name}-api:{image_tag}
    user: '1000:1000'
    env_file:
      - ./.env.connectors
    environment:
      ENVIRONMENT: production
      DATA_MODE: synthetic
      ACTIONLOOP_DATA_DIR: /app/.local
      DATABASE_URL: postgresql+psycopg://actionloop_runtime:${{POSTGRES_APP_PASSWORD}}@db:5432/actionloop
      REDIS_URL: redis://:${{REDIS_PASSWORD}}@redis:6379/0
      JWT_SECRET_KEY: ${{JWT_SECRET_KEY}}
      ALLOWED_ORIGINS: http://${{PUBLIC_IP}}:8080,http://${{APP_DOMAIN}}
      COOKIE_SECURE: 'true'
      ENABLE_LIVE_AI: 'false'
      SOURCE_SIMULATOR_URL: http://source-simulator:8090
    volumes:
      - appdata:/app/.local
      - ./models:/app/models:ro
    ports:
      - '127.0.0.1:8000:8000'
    depends_on:
      initialize: {{condition: service_completed_successfully}}
    healthcheck:
      test: [CMD, python, -c, 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8000/api/health",timeout=4)']
      interval: 10s
      timeout: 5s
      retries: 30
      start_period: 30s
    restart: unless-stopped
    security_opt: [no-new-privileges:true]

  worker:
    image: {registry}/{namespace}/{image_name}-worker:{image_tag}
    user: '1000:1000'
    env_file:
      - ./.env.connectors
    environment:
      ENVIRONMENT: production
      DATA_MODE: synthetic
      ACTIONLOOP_DATA_DIR: /app/.local
      DATABASE_URL: postgresql+psycopg://actionloop_runtime:${{POSTGRES_APP_PASSWORD}}@db:5432/actionloop
      REDIS_URL: redis://:${{REDIS_PASSWORD}}@redis:6379/0
      JWT_SECRET_KEY: ${{JWT_SECRET_KEY}}
    volumes:
      - appdata:/app/.local
      - ./models:/app/models:ro
    command: [celery, -A, app.jobs:celery_app, worker, --loglevel=INFO, --concurrency=2]
    depends_on:
      api: {{condition: service_healthy}}
    healthcheck:
      test: [CMD-SHELL, 'celery -A app.jobs:celery_app inspect ping --timeout 5 | grep pong']
      interval: 30s
      timeout: 15s
      retries: 10
    restart: unless-stopped
    security_opt: [no-new-privileges:true]

  scheduler:
    image: {registry}/{namespace}/{image_name}-scheduler:{image_tag}
    user: '1000:1000'
    env_file:
      - ./.env.connectors
    environment:
      ENVIRONMENT: production
      DATA_MODE: synthetic
      ACTIONLOOP_DATA_DIR: /app/.local
      DATABASE_URL: postgresql+psycopg://actionloop_runtime:${{POSTGRES_APP_PASSWORD}}@db:5432/actionloop
      REDIS_URL: redis://:${{REDIS_PASSWORD}}@redis:6379/0
      JWT_SECRET_KEY: ${{JWT_SECRET_KEY}}
    volumes:
      - appdata:/app/.local
      - ./models:/app/models:ro
    command: [celery, -A, app.jobs:celery_app, beat, --loglevel=INFO, --schedule=/app/.local/celerybeat-schedule]
    depends_on:
      api: {{condition: service_healthy}}
    restart: unless-stopped
    security_opt: [no-new-privileges:true]

  source-simulator:
    image: {registry}/{namespace}/{image_name}-api:{image_tag}
    user: '1000:1000'
    environment:
      ENVIRONMENT: production
      DATA_MODE: synthetic
      ACTIONLOOP_DATA_DIR: /app/.local
    volumes:
      - appdata:/app/.local
      - ./models:/app/models:ro
    command: [python, /app/scripts/source_simulator.py, --host, 0.0.0.0]
    healthcheck:
      test: [CMD, python, -c, 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8090/health",timeout=3)']
      interval: 20s
      timeout: 5s
      retries: 10
    restart: unless-stopped
    security_opt: [no-new-privileges:true]

  web:
    image: {registry}/{namespace}/{image_name}-web:{image_tag}
    ports:
      - '80:8080'
      - '443:8443'
    depends_on:
      api: {{condition: service_healthy}}
    healthcheck:
      test: [CMD-SHELL, 'wget -q -O /dev/null http://127.0.0.1:8080/api/health']
      interval: 10s
      timeout: 5s
      retries: 30
    restart: unless-stopped
    security_opt: [no-new-privileges:true]

volumes:
  pgdata:
  redisdata:
  appdata:
"""
    
    output = Path(output_path)
    output.write_text(compose_content)
    print(f"✅ OCI docker-compose generated: {output_path}")

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Generate OCI docker-compose.yml')
    parser.add_argument('--registry', required=True, help='Docker registry URL')
    parser.add_argument('--namespace', required=True, help='Registry namespace')
    parser.add_argument('--image-name', required=True, help='Image name prefix')
    parser.add_argument('--image-tag', required=True, help='Image tag')
    parser.add_argument('--output', required=True, help='Output file path')
    
    args = parser.parse_args()
    
    try:
        generate_oci_compose(args.registry, args.namespace, args.image_name, args.image_tag, args.output)
    except Exception as e:
        print(f"❌ Error: {e}", file=sys.stderr)
        sys.exit(1)
