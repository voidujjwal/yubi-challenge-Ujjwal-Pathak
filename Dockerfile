# Pinned by digest: the same bytes on every build (multi-arch index: amd64 and arm64).
FROM ghcr.io/astral-sh/uv:0.12.22@sha256:f513a91fc62fe7c17567eee97230dd198e43edb8a9fbecca843714a4358fe1bc AS uv
FROM python:3.12.15-slim@sha256:a0f57064cbdcd6285fa45f51237ab0b35ea8ebaed06a1f5973e89e19dfb86704

COPY --from=uv /uv /usr/local/bin/uv
ENV UV_PYTHON_DOWNLOADS=never \
    UV_PYTHON=/usr/local/bin/python3.12 \
    UV_LINK_MODE=copy \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH=/app/.venv/bin:$PATH

WORKDIR /app

# Dependencies first (cached layer): exact versions and hashes from uv.lock.
# The runtime is stdlib-only; the dev group (pytest, hypothesis, QuantLib) is installed so
# the test suite and its QuantLib cross-check can run inside the image.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-install-project

COPY src ./src
COPY tests ./tests
COPY data ./data
RUN uv sync --frozen

# The venv is on PATH, so containers run exactly what was installed above (no uv at run time).
# docker run <image>                                -> end-to-end demo (what `make run` does)
# docker run <image> pytest                         -> test suite
# docker run <image> python -m bondengine bench     -> benchmark
CMD ["python", "-m", "bondengine", "demo"]
