import json
import logging
import time

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from knowledgehub.config.settings import get_settings
from knowledgehub.tools import TOOLS

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are KnowledgeHub, a motor claims assistant. Use the tools for claim facts, coverage, and estimates. "
    "Never invent details. Always label your assessment as preliminary and for human review."
)


def run_claim_assistant(question: str, max_steps: int = 5, llm=None) -> dict:
    if llm is None:
        cfg = get_settings()
        llm = ChatGoogleGenerativeAI(model=cfg.gemini_model, google_api_key=cfg.gemini_api_key, temperature=0)

    tool_map = {}
    for t in TOOLS:
        tool_map[t.name] = t

    model = llm.bind_tools(TOOLS) if hasattr(llm, "bind_tools") else llm
    messages = [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=question)]
    trace = []

    for step in range(1, max_steps + 1):
        reply = model.invoke(messages)
        messages.append(reply)

        tool_calls = getattr(reply, "tool_calls", None)
        if not tool_calls:
            text = getattr(reply, "text", None) or str(reply.content)
            return {"answer": text, "trace": trace, "steps": step}

        for call in tool_calls:
            name = call["name"]
            args = call["args"]
            start = time.perf_counter()

            if name in tool_map:
                result = tool_map[name].invoke(args)
            else:
                result = {"ok": False, "error_code": "UNKNOWN_TOOL"}

            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            status = "ok" if result.get("ok", True) else "error"
            err = result.get("error_code")

            logger.info("tool=%s args=%s status=%s duration_ms=%s error_code=%s", name, args, status, elapsed_ms, err)
            trace.append({
                "step": step,
                "tool": name,
                "args": args,
                "status": status,
                "duration_ms": elapsed_ms,
                "error_code": err,
                "result": result,
            })
            messages.append(ToolMessage(content=json.dumps(result), tool_call_id=call["id"]))

    return {"answer": "Stopped at max_steps.", "trace": trace, "steps": max_steps}
