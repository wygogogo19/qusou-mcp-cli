FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONPATH=/app

COPY pyproject.toml LICENSE README.md ./
COPY qusou_mcp_cli ./qusou_mcp_cli

ENTRYPOINT ["python3", "-m", "qusou_mcp_cli.mcp_stdio"]
