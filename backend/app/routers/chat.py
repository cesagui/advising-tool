from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from anthropic import Anthropic

router = APIRouter()
client = Anthropic()


class ChatRequest(BaseModel):
    plan: dict
    messages: list[dict]  # [{"role": "user"/"assistant", "content": "..."}]


SYSTEM_PROMPT = """You are a helpful college transfer advisor. The student has generated
a transfer plan from a California community college to a UC campus.

Here is their plan:
{plan}

Provide personalized, encouraging advice. You can:
- Explain why courses are ordered the way they are
- Suggest study tips for specific courses
- Discuss GPA expectations and competitiveness
- Advise on extracurriculars, research, or internships
- Warn about common pitfalls (e.g., dropping a prereq delays the chain)
- Discuss alternative pathways if asked

Keep responses concise and actionable. Use the student's actual course codes and plan details."""


@router.post("/chat")
async def chat(req: ChatRequest):
    system = SYSTEM_PROMPT.format(plan=_format_plan(req.plan))

    def stream():
        with client.messages.stream(
            model="claude-sonnet-4-6",
            max_tokens=1024,
            system=system,
            messages=req.messages,
        ) as response:
            for text in response.text_stream:
                yield text

    return StreamingResponse(stream(), media_type="text/plain")


def _format_plan(plan: dict) -> str:
    lines = []
    for sem in plan.get("semesters", []):
        courses_str = ", ".join(
            f"{c['code']} ({c['units']} units, {c['category']})"
            for c in sem["courses"]
        )
        lines.append(f"{sem['year']} {sem['quarter']}: {courses_str} [{sem['total_units']} units]")
    if plan.get("unscheduled"):
        lines.append(f"Unscheduled courses: {', '.join(plan['unscheduled'])}")
    return "\n".join(lines)
