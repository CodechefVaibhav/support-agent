"""Talk to the agent from the terminal, without the HTTP server.

    python -m app.cli "My order #4521 hasn't arrived and I think I was charged twice."
    LLM_PROVIDER=fake python -m app.cli "Where is order 4521?"
"""

import sys
import uuid

from app.config import get_settings
from app.main import build_agent
from app.telemetry import setup_tracing, shutdown_tracing


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        raise SystemExit(2)

    settings = get_settings()
    setup_tracing(settings)
    agent = build_agent(settings)
    try:
        result = agent.run(" ".join(sys.argv[1:]), session_id=str(uuid.uuid4()), user_id="cli")
    finally:
        shutdown_tracing()

    print(result.answer)
    print(
        f"\n[{result.iterations} iteration(s), tools: {', '.join(result.tools_used) or 'none'}, "
        f"tokens in/out: {result.usage.input_tokens}/{result.usage.output_tokens}, "
        f"cache read: {result.usage.cache_read_input_tokens}, trace: {result.trace_id}]"
    )


if __name__ == "__main__":
    main()
