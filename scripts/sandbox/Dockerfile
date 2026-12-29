# Helm source-root sandbox image.
# Base = the m28-1 image (Python 3.11 + node + git baked in), refreshed to
# track requirements*.txt so CI-parity holds inside the sandbox: the 2026-10-30
# base predates pyyaml (G6 model chip) and pytest-asyncio (SSE tests), which
# made 5 tests fail for every runtime run and its review gate.
#
# Build (from repo root):
#   docker build -f scripts/sandbox/Dockerfile -t helmdev-source-sandbox:m28-1 .
# Rebuilding the SAME tag is safe: the old image stays as the build base and
# the readiness gate only checks tag presence.
FROM helmdev-source-sandbox:m28-1

COPY requirements.txt requirements-dev.txt /tmp/helm-requirements/
RUN python3 -m pip install --no-cache-dir \
      -r /tmp/helm-requirements/requirements.txt \
      -r /tmp/helm-requirements/requirements-dev.txt \
    && rm -rf /tmp/helm-requirements