# Use an official Python runtime
FROM python:3.12-slim-bookworm

# Install uv binary
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

# Set work directory
WORKDIR /app

# Enable bytecode compilation (makes startup faster)
ENV UV_COMPILE_BYTECODE=1

# Copy dependency files
COPY pyproject.toml uv.lock* ./

# Install dependencies
# --frozen: ensures we use the exact versions in uv.lock
# --no-install-project: installs dependencies only, not the app (we copy code later)
RUN uv sync --frozen --no-install-project

# Add the created virtual environment to the PATH
# This means 'python' and 'uvicorn' will automatically point to the venv versions
ENV PATH="/app/.venv/bin:$PATH"

# Copy the rest of the application code
COPY . .

# Expose port 8000
EXPOSE 8000

# Run the application
# We can run 'uvicorn' directly now because it is in the PATH
CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]