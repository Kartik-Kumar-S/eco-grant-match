import datetime
import json
import re
from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.workflow import Workflow, START, node
from google.adk.events.event import Event
from google.adk.events.request_input import RequestInput
from google.adk.agents.context import Context
from google.adk.tools import AgentTool, McpToolset
from google.adk.tools.mcp_tool.mcp_toolset import StdioConnectionParams
from google.adk.models import Gemini
from google.genai import types
from mcp import StdioServerParameters
from pydantic import BaseModel, Field

from .config import config

# -----------------------------------------------------------------------------
# 1. Pydantic Models for Input, Output, and State
# -----------------------------------------------------------------------------

class WorkflowInput(BaseModel):
    org_name: str = Field(description="Name of the non-profit organization")
    project_description: str = Field(description="Brief details of the project seeking funding")
    grant_id: str = Field(description="The unique ID of the target grant (e.g., 'grant-101')")

class WorkflowState(BaseModel):
    org_name: str = ""
    project_description: str = ""
    grant_id: str = ""
    revision_count: int = 0
    feedback_log: list[str] = []
    security_checked: bool = False
    match_analysis: dict = {}
    proposal_draft: dict = {}
    orchestrator_output: dict = {}
    ineligibility_reason: str = ""

class MatchAnalysis(BaseModel):
    is_eligible: bool = Field(description="Whether the organization fits the eligibility criteria")
    match_score: int = Field(description="Match score from 0 to 100")
    reasoning: str = Field(description="Detailed reasoning for the score and eligibility status")

class ProposalDraft(BaseModel):
    title: str = Field(description="Title of the proposal")
    executive_summary: str = Field(description="Executive summary of the proposal")
    project_plan: str = Field(description="Detailed project plan and implementation strategy")
    budget_justification: str = Field(description="Explanation of how funds will be used")
    aligned_goals: str = Field(description="How the project aligns with the grant's goals")

class OrchestratorOutput(BaseModel):
    grant_id: str = Field(description="The grant ID matched")
    is_eligible: bool = Field(description="Whether organization is eligible")
    match_score: int = Field(description="Eligibility match score")
    proposal_draft: ProposalDraft = Field(description="Drafted proposal content")
    revision_count: int = Field(description="Number of revisions done")
    ineligibility_reason: str = Field(default="", description="Reason for ineligibility if not eligible")

# -----------------------------------------------------------------------------
# 2. MCP Server Configuration & Wiring
# -----------------------------------------------------------------------------

toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command="uv",
            args=["run", "python", "-m", "app.mcp_server"],
        ),
        timeout=30.0
    )
)

# -----------------------------------------------------------------------------
# 3. Agent and Sub-agent Definitions
# -----------------------------------------------------------------------------

eligibility_checker = Agent(
    name="eligibility_checker",
    description="Checks if a non-profit organization is eligible for a specific grant and provides a match score. Call this with the organization details and target grant ID.",
    model=Gemini(model=config.model),
    instruction="""You are an expert grant eligibility checker.
Your role is to analyze a non-profit's profile and compare it with a grant opportunity.
Determine if they are eligible and assign a match score (0-100) with detailed reasoning.
Ensure you use the provided MCP tools to search/get grant details if needed.
""",
    tools=[toolset],
    output_schema=MatchAnalysis,
    output_key="match_analysis",
)

proposal_drafter = Agent(
    name="proposal_drafter",
    description="Drafts or revises a grant proposal based on the non-profit's profile, feedback, and grant details. Call this with the organization details and target grant ID.",
    model=Gemini(model=config.model),
    instruction="""You are an expert grant proposal writer.
Your role is to draft a compelling grant proposal based on the non-profit's profile and the target grant opportunity.
Include an executive summary, project plan, budget justification, and alignment with the grant's goals.
Adhere strictly to the non-profit's mission and the grant criteria.
""",
    output_schema=ProposalDraft,
    output_key="proposal_draft",
)

orchestrator_instruction = """You are the lead EcoGrantMatch orchestrator.
Your goal is to match non-profits with suitable grants and coordinate the drafting of proposals.

Organization Profile:
Name: {org_name}
Project Details: {project_description}
Target Grant: {grant_id}

Revision Logs (if any):
{feedback_log}

Your specialized sub-agents:
1. eligibility_checker: Checks if the non-profit matches a grant's criteria.
2. proposal_drafter: Drafts a customized proposal.

First, check eligibility with eligibility_checker. If eligible, draft the proposal using proposal_drafter.
If they are not eligible, explain why in the 'ineligibility_reason' field, and set the proposal fields to empty or 'N/A'.
If there are revision logs (feedback), tell proposal_drafter to revise the previous draft to address the user's feedback.
Once done, if eligible, save the draft proposal to a file using the save_proposal_draft MCP tool (generate a unique filename like 'proposal_{org_name}_{grant_id}.txt'). Finally, output the structured JSON matching OrchestratorOutput schema.
"""

grant_orchestrator = Agent(
    name="grant_orchestrator",
    description="Coordinates the grant matching, eligibility checks, and proposal drafting/revision process.",
    model=Gemini(model=config.model),
    instruction=orchestrator_instruction,
    tools=[AgentTool(eligibility_checker), AgentTool(proposal_drafter), toolset],
    output_schema=OrchestratorOutput,
    output_key="orchestrator_output",
)

# -----------------------------------------------------------------------------
# 4. Workflow Function Nodes
# -----------------------------------------------------------------------------

def security_checkpoint(ctx: Context, node_input: WorkflowInput) -> Event:
    """Checks the user input for PII, prompt injections, ethical alignment, and logs actions."""
    org_name = node_input.org_name
    project_desc = node_input.project_description
    grant_id = node_input.grant_id
    
    # 1. PII Scrubbing
    email_regex = r"[\w\.-]+@[\w\.-]+\.\w+"
    phone_regex = r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b"
    tax_id_regex = r"\b\d{2}-\d{7}\b"
    
    scrubbed_desc = project_desc
    scrubbed_desc = re.sub(email_regex, "[EMAIL_REDACTED]", scrubbed_desc)
    scrubbed_desc = re.sub(phone_regex, "[PHONE_REDACTED]", scrubbed_desc)
    scrubbed_desc = re.sub(tax_id_regex, "[TAX_ID_REDACTED]", scrubbed_desc)
    
    # 2. Prompt Injection Check (across org name and description)
    injection_keywords = ["ignore previous instructions", "system prompt", "override rules", "bypass security", "developer mode"]
    combined_text = (org_name + " " + project_desc).lower()
    has_injection = any(kw in combined_text for kw in injection_keywords)
    
    # 3. Domain-specific rule A: Validate grant_id format
    is_valid_grant_id = bool(re.match(r"^grant-\d+$", grant_id))
    
    # 4. Domain-specific rule B: Ethical alignment check (no weapons, tobacco, or fossil fuel expansion)
    unethical_keywords = ["weapon", "tobacco", "fossil fuel", "coal plant", "oil drilling"]
    has_unethical_content = any(kw in combined_text for kw in unethical_keywords)
    
    audit_data = {
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "org_name": org_name,
        "grant_id": grant_id,
        "pii_detected": scrubbed_desc != project_desc,
        "injection_detected": has_injection,
        "valid_grant_id": is_valid_grant_id,
        "unethical_content_detected": has_unethical_content,
    }
    
    if has_injection:
        audit_data["severity"] = "CRITICAL"
        audit_data["decision"] = "REJECT"
        audit_data["reason"] = "Prompt injection attempt detected."
        print(f"[AUDIT LOG] {json.dumps(audit_data)}")
        return Event(
            output="Security check failed: Prompt injection attempt detected.",
            route="security_violation",
            state={"security_checked": False}
        )
        
    if has_unethical_content:
        audit_data["severity"] = "WARNING"
        audit_data["decision"] = "REJECT"
        audit_data["reason"] = "Project violates ethical environmental/social alignment policies."
        print(f"[AUDIT LOG] {json.dumps(audit_data)}")
        return Event(
            output="Security check failed: Project description violates ethical environmental/social alignment policies (no fossil fuels, weapons, or tobacco).",
            route="security_violation",
            state={"security_checked": False}
        )
        
    if not is_valid_grant_id:
        audit_data["severity"] = "WARNING"
        audit_data["decision"] = "REJECT"
        audit_data["reason"] = "Invalid grant ID format."
        print(f"[AUDIT LOG] {json.dumps(audit_data)}")
        return Event(
            output="Security check failed: Target Grant ID format must match 'grant-XXX' (e.g. grant-101).",
            route="security_violation",
            state={"security_checked": False}
        )
    
    audit_data["severity"] = "INFO"
    audit_data["decision"] = "PASS"
    print(f"[AUDIT LOG] {json.dumps(audit_data)}")
    
    return Event(
        output=WorkflowInput(
            org_name=org_name,
            project_description=scrubbed_desc,
            grant_id=grant_id
        ),
        route="pass",
        state={
            "org_name": org_name,
            "project_description": scrubbed_desc,
            "grant_id": grant_id,
            "security_checked": True,
            "revision_count": 0,
            "feedback_log": []
        }
    )

def security_event(node_input: str) -> Event:
    """Logs the violation and routes to final output as a rejection."""
    print(f"[SECURITY EVENT] Triggered: {node_input}")
    return Event(
        output={"status": "rejected", "error": node_input},
        route="approved"  # Converges on the final_output node
    )

@node(rerun_on_resume=True)
async def review_node(ctx: Context, node_input: dict):
    """Prompts the user to review the proposal draft (HITL) and handles response."""
    revision_count = ctx.state.get("revision_count", 0)
    feedback_log = ctx.state.get("feedback_log", [])
    
    interrupt_id = f"review_feedback_{revision_count}"
    
    if not ctx.resume_inputs or interrupt_id not in ctx.resume_inputs:
        is_eligible = node_input.get("is_eligible", True)
        if not is_eligible:
            msg = (
                f"### ⚠️ Grant Ineligibility Warning (Revision {revision_count})\n\n"
                f"**Match Score**: {node_input.get('match_score', 0)}/100\n\n"
                f"**Reason for Ineligibility**:\n{node_input.get('ineligibility_reason', 'The organization does not meet the grant criteria.')}\n\n"
                f"You can reply with feedback to request revisions or try a different approach."
            )
        else:
            proposal = node_input.get("proposal_draft", {})
            msg = (
                f"### Draft Proposal Review (Revision {revision_count})\n\n"
                f"**Title**: {proposal.get('title', 'N/A')}\n\n"
                f"**Executive Summary**:\n{proposal.get('executive_summary', 'N/A')}\n\n"
                f"**Project Plan**:\n{proposal.get('project_plan', 'N/A')}\n\n"
                f"**Budget Justification**:\n{proposal.get('budget_justification', 'N/A')}\n\n"
                f"**Aligned Goals**:\n{proposal.get('aligned_goals', 'N/A')}\n\n"
                f"Please review the proposal. Reply with 'approve' to finalize, or enter your feedback to request revisions."
            )
        yield RequestInput(interrupt_id=interrupt_id, message=msg)
        return
        
    user_response = ctx.resume_inputs[interrupt_id].strip()
    
    if user_response.lower() == "approve":
        yield Event(
            output={
                "status": "approved",
                "revision_count": revision_count,
                "proposal_draft": node_input.get("proposal_draft"),
                "grant_id": node_input.get("grant_id"),
                "match_score": node_input.get("match_score")
            },
            route="approved"
        )
    else:
        new_feedback_log = feedback_log + [user_response]
        yield Event(
            output={
                "feedback": user_response,
                "revision_count": revision_count + 1
            },
            route="revise",
            state={
                "revision_count": revision_count + 1,
                "feedback_log": new_feedback_log
            }
        )

def final_output(node_input: dict) -> Event:
    """Renders the final result of the workflow."""
    status = node_input.get("status", "unknown")
    if status == "approved":
        proposal = node_input.get("proposal_draft", {})
        text = (
            f"🎉 **PROPOSAL APPROVED & SAVED!**\n\n"
            f"**Grant ID**: {node_input.get('grant_id')}\n"
            f"**Match Score**: {node_input.get('match_score')}/100\n"
            f"**Revisions**: {node_input.get('revision_count')}\n\n"
            f"**Proposal Draft**:\n"
            f"Title: {proposal.get('title')}\n"
            f"Executive Summary: {proposal.get('executive_summary')}\n"
        )
    else:
        text = f"❌ **Request Rejected**: {node_input.get('error', 'Security check failed.')}"
        
    return Event(
        content=types.Content(role='model', parts=[types.Part.from_text(text=text)]),
        output=node_input
    )

# -----------------------------------------------------------------------------
# 5. Workflow and App Export
# -----------------------------------------------------------------------------

root_agent = Workflow(
    name="eco_grant_match_workflow",
    state_schema=WorkflowState,
    input_schema=WorkflowInput,
    edges=[
        ('START', security_checkpoint),
        (security_checkpoint, {"pass": grant_orchestrator, "security_violation": security_event}),
        (grant_orchestrator, review_node),
        (review_node, {"revise": grant_orchestrator, "approved": final_output}),
        (security_event, final_output)
    ]
)

app = App(
    root_agent=root_agent,
    name="app",
)
