# Reference environment for the viewer snapshots. Use it with `just snapshots`.
#
# Mesa's llvmpipe renders OpenGL on the CPU. Its version is the one from the Debian release, which
# only gets bug fixes.
FROM ghcr.io/astral-sh/uv:python3.14-trixie-slim

# g++ is needed because moderngl has no wheel for Linux on arm64
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        g++ libdbus-1-3 libegl-mesa0 libegl1 libfontconfig1 libgl1 libgl1-mesa-dri libglib2.0-0 \
        libgssapi-krb5-2 libxkbcommon0 \
    && rm -rf /var/lib/apt/lists/*

ENV UV_PROJECT_ENVIRONMENT=/venv \
    PATH=/venv/bin:$PATH \
    HOME=/tmp \
    PYTHONDONTWRITEBYTECODE=1 \
    MPLBACKEND=Agg \
    QT_QPA_PLATFORM=offscreen

# Only the dependencies are part of the image. The project is installed as editable from /src,
# where the working tree gets mounted.
WORKDIR /src
COPY pyproject.toml uv.lock README.md LICENSE ./
RUN mkdir vpype vpype_cli vpype_viewer \
    && touch vpype/__init__.py vpype_cli/__init__.py vpype_viewer/__init__.py \
    && uv sync --locked --all-extras --no-cache

ENTRYPOINT ["python", "-m", "pytest", "-p", "no:cacheprovider", "-p", "no:syrupy"]
