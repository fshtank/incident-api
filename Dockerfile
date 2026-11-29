FROM python:3.11-slim

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Set working directory
WORKDIR /app

# Copy dependency files
COPY pyproject.toml uv.lock README.md ./

# Install dependencies
RUN uv sync --frozen

# Copy source code
COPY src ./src

# Set environment variables
ENV PYTHONPATH=/app/src
ENV PORT=9080

# Expose port
EXPOSE 9080

# Run the application
CMD ["uv", "run", "incident-api", "serve", "--host", "0.0.0.0", "--port", "9080"]
