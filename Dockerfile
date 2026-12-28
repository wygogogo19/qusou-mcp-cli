FROM python:3.12-slim

LABEL org.opencontainers.image.title="qusou-mcp" \
      org.opencontainers.image.description="Zero-dependency local stdio MCP server for QuSou public Telegram search, OSINT & scam check (20 tools)" \
      org.opencontainers.image.url="https://qusou.app/developers" \
      org.opencontainers.image.documentation="https://qusou.app/developers" \
      org.opencontainers.image.source="https://github.com/wygogogo19/qusou-mcp-cli" \
      org.opencontainers.image.licenses="MIT"

WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONPATH=/app

COPY pyproject.toml LICENSE README.md ./
COPY qusou_mcp_cli ./qusou_mcp_cli

ENTRYPOINT ["python3", "-m", "qusou_mcp_cli.mcp_stdio"]
