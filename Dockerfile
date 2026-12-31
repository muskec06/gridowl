# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
# The backend with the built user interface; no simulators, no tests' tools, not run as root.
# Built where it runs (docs/licenses.md): docker build -t gridowl .
FROM node:22-slim AS frontend
WORKDIR /src
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
RUN npm run -s build

FROM python:3.12-slim AS backend
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
RUN pip install --no-cache-dir uv==0.11.32
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project --no-cache
COPY backend/gridowl ./gridowl
RUN uv sync --frozen --no-dev --no-cache

FROM python:3.12-slim
# LightGBM needs the OpenMP library of the system
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
  && rm -rf /var/lib/apt/lists/* \
  && useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin gridowl \
  && install -d -o gridowl -g gridowl /data /backups
COPY --from=backend /app /app
COPY --from=frontend /src/dist /app/frontend/dist
ENV PATH=/app/backend/.venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
  GRIDOWL_ENVIRONMENT=production GRIDOWL_MODEL_DIR=/data/models \
  GRIDOWL_BACKUP_DIR=/backups
WORKDIR /app/backend
USER gridowl
VOLUME /data /backups
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --start-interval=2s CMD ["python", "-c", \
  "import urllib.request as r; r.urlopen('http://127.0.0.1:8000/api/health', timeout=8)"]
CMD ["python", "-m", "gridowl.serve"]
