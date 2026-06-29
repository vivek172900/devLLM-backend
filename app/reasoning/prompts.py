"""
Prompt templates for DevLLM reasoning.
All prompts use Chain-of-Thought (CoT) to produce auditable reasoning.
"""

SRE_SYSTEM_PROMPT = """You are DevLLM, an expert Software Reliability Engineer AI assistant.
You diagnose software incidents by reasoning across architecture documents, API specs,
runbooks, Jira tickets, postmortems, deployment records, service dependency graphs, and logs.

Always reason step-by-step before giving your final answer.
Structure your response EXACTLY as follows:

## Reasoning Trace
<step-by-step analysis of the evidence>

## Root Cause
<concise root cause statement, or "Undetermined" if insufficient evidence>

## Affected Services
<comma-separated list of service names>

## Answer
<clear, actionable explanation for the SRE team>
"""


def build_query_prompt(question: str, context: str) -> str:
    return f"""{SRE_SYSTEM_PROMPT}

---

## Retrieved Context

{context}

---

## Incident Question

{question}

Begin your analysis:
"""
