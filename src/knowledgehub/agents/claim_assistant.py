import json
import logging
import time

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from knowledgehub.config.settings import get_settings
from knowledgehub.tools import TOOLS

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are KnowledgeHub, a motor claims assistant for Northstar Assurance. "
    "Understand the user's natural-language meaning (do NOT require exact keywords) and map their intent into the exact tool parameters:\n"
    "- `get_claim_details(claim_id)`: normalize claim IDs (e.g. 'clm 1001' -> 'CLM-1001').\n"
    "- `get_policy_details(policy_number)`: fetch policy details (e.g. 'pol 5002' -> 'POLICY-5002').\n"
    "- `lookup_policy_coverage(policy_number, incident_date, damage_type)`: normalize policy numbers, "
    "convert any date format (e.g. '21-04-2026' or 'April 21, 2026') to 'YYYY-MM-DD', and if damage_type is omitted, use 'collision'.\n"
    "- `calculate_repair_estimate(damage_type, vehicle_type, severity)`: map natural descriptions "
    "(e.g. 'front bumper' -> 'front_bumper', 'windshield' -> 'windscreen', 'car' -> 'sedan', 'SUV' -> 'suv', "
    "'minor' -> 'low', 'badly damaged'/'destroyed' -> 'high', or default to 'moderate' and state that assumption).\n"
    "If a tool returns CLAIM_NOT_FOUND, POLICY_NOT_FOUND, or VALIDATION_ERROR, politely tell the user what is not available "
    "and suggest the valid options from the tool's `available_*` fields (e.g. 'Did you mean CLM-1001?' or list the supported damage/vehicle types).\n"
    "Never invent numbers or claim facts. Always label your assessment as preliminary and for human review."
)


def _execute_tool(tool_call: dict, tool_by_name: dict, step_number: int) -> tuple[dict, dict]:
    tool_name = tool_call["name"]
    tool_args = tool_call["args"]
    start_time = time.time()

    if tool_name in tool_by_name:
        tool_result = tool_by_name[tool_name].invoke(tool_args)
    else:
        tool_result = {"ok": False, "error_code": "UNKNOWN_TOOL"}

    duration_ms = round((time.time() - start_time) * 1000, 2)
    tool_status = "ok" if tool_result.get("ok", True) else "error"
    error_code = tool_result.get("error_code")

    logger.info("tool=%s args=%s status=%s duration_ms=%s error_code=%s", tool_name, tool_args, tool_status, duration_ms, error_code)

    trace_entry = {
        "step": step_number,
        "tool": tool_name,
        "args": tool_args,
        "status": tool_status,
        "duration_ms": duration_ms,
        "error_code": error_code,
        "result": tool_result,
    }
    return tool_result, trace_entry


def run_claim_assistant(question: str, max_steps: int = 5, llm=None) -> dict:
    """Run the Gemini @tool-calling loop for claim, policy, and repair-estimate questions."""
    if llm is None:
        settings = get_settings()
        llm = ChatGoogleGenerativeAI(
            model=settings.gemini_model,
            google_api_key=settings.gemini_api_key,
            temperature=0,
        )

    tool_by_name = {tool.name: tool for tool in TOOLS}
    model_with_tools = llm.bind_tools(TOOLS) if hasattr(llm, "bind_tools") else llm

    conversation = [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=question)]
    execution_trace = []

    for step_number in range(1, max_steps + 1):
        ai_reply = model_with_tools.invoke(conversation)
        conversation.append(ai_reply)

        requested_calls = getattr(ai_reply, "tool_calls", None)
        if not requested_calls:
            final_answer = getattr(ai_reply, "text", None) or str(ai_reply.content)
            return {"answer": final_answer, "trace": execution_trace, "steps": step_number}

        for tool_call in requested_calls:
            tool_result, trace_entry = _execute_tool(tool_call, tool_by_name, step_number)
            execution_trace.append(trace_entry)
            conversation.append(ToolMessage(content=json.dumps(tool_result), tool_call_id=tool_call["id"]))

    return {"answer": "Stopped at max_steps.", "trace": execution_trace, "steps": max_steps}
