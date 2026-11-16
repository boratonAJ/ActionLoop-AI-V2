FROM python:3.13-slim
ARG INSTALL_SEMANTIC=false
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
    OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
    TOKENIZERS_PARALLELISM=false
WORKDIR /app/services/api
COPY services/api/requirements*.txt ./

# Use the Docker builder's target architecture. Do NOT force linux/amd64 on ARM.
RUN python --version && python -m pip --version \
    && python -c "import platform; print('BUILD_ARCH=' + platform.machine())"

RUN python -m pip install --no-cache-dir --progress-bar off -r requirements.txt

# The application already loads SentenceTransformer(device='cpu').
# Select CPU torch deliberately, before sentence-transformers can pull CUDA.
# The CPU pin is also retained when resolving the full application requirements.
RUN set -eu; \
    case "$INSTALL_SEMANTIC" in \
        true) \
            python -m pip install --no-cache-dir --progress-bar off \
                --only-binary=:all: \
                --index-url https://download.pytorch.org/whl/cpu \
                -r requirements-torch-cpu.txt; \
            python -m pip install --no-cache-dir --progress-bar off \
                -r requirements.txt -r requirements-semantic.txt \
                -c requirements-torch-cpu.txt; \
            ;; \
        false) echo "Optional semantic dependencies are disabled for this build." ;; \
        *) echo "INSTALL_SEMANTIC must be true or false." >&2; exit 2 ;; \
    esac

# Keep this check strict. Never hide compatibility errors with '|| true'.
RUN python -m pip check
COPY services/api ./
COPY apps/web/dist /app/apps/web/dist
COPY data /app/data
COPY scripts /app/scripts

# Keep the runtime UID/GID compatible with existing appdata volumes and Compose.
# A numeric USER alone does not create an account for Python getpass/pwd lookups.
RUN groupadd --gid 1000 actionloop \
    && useradd --uid 1000 --gid 1000 --create-home --no-log-init \
        --home-dir /home/actionloop --shell /usr/sbin/nologin actionloop \
    && mkdir -p /app/.local /app/models \
        /home/actionloop/.cache/huggingface \
        /home/actionloop/.cache/torch \
        /home/actionloop/.cache/torchinductor \
    && chown -R 1000:1000 /app /home/actionloop

ENV HOME=/home/actionloop USER=actionloop LOGNAME=actionloop \
    XDG_CACHE_HOME=/home/actionloop/.cache \
    HF_HOME=/home/actionloop/.cache/huggingface \
    TORCH_HOME=/home/actionloop/.cache/torch \
    TORCHINDUCTOR_CACHE_DIR=/home/actionloop/.cache/torchinductor
USER 1000:1000

# Validate the identity and cache writes as the SAME UID used by API/workers.
# The original root-only build check missed an unnamed-runtime-user failure.
RUN python /app/scripts/check_container_identity.py

# Preserve strict CPU/import verification, now executed as the non-root user.
# No model download, database access, or external provider call is performed.
RUN if [ "$INSTALL_SEMANTIC" = "true" ]; then \
        python /app/scripts/check_compute_runtime.py --require-cpu \
            --expected-torch 2.10.0+cpu --check-semantic-import; \
    fi

EXPOSE 8000
# Preserve the existing explicit initialization service and proxy settings.
CMD ["sh","-c","exec python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips=\"${FORWARDED_ALLOW_IPS:-}\""]
