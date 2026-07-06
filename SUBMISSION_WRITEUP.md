# SUBMISSION WRITE-UP — EcoGrantMatch

## Problem Statement
Grassroots environmental and social non-profits are often at a disadvantage when applying for international environmental grants. They lack the resources and expertise to navigate complex eligibility requirements and draft highly structured proposals. Concurrently, grant providers are flooded with ineligible applications or proposals that lack ethical alignment.

EcoGrantMatch solves this by providing non-profits with an automated, secure, and guided multi-agent platform that matches them to suitable grants, scrubs private data, filters out unethical projects, and drafts proposals under human review.

## Solution Architecture

```mermaid
graph TD
    classDef agent fill:#1a2b4c,stroke:#00e5ff,stroke-width:2px,color:#fff;
    classDef security fill:#4d1a1a,stroke:#ff3d00,stroke-width:2px,color:#fff;
    classDef hitl fill:#1a3a4d,stroke:#00aeff,stroke-width:2px,color:#fff;
    classDef utility fill:#2b2b2b,stroke:#888,stroke-width:1px,color:#eee;

    START[START] --> SC[Security Checkpoint]:::security
    
    SC -- "pass" --> GO[grant_orchestrator]:::agent
    SC -- "security_violation" --> SE[security_event]:::security
    
    GO --> RN[review_node]:::hitl
    
    RN -- "revise" --> GO
    RN -- "approved" --> FO[final_output]:::utility
    SE --> FO
    
    subgraph Sub-Agents
        EC[eligibility_checker]:::agent
        PD[proposal_drafter]:::agent
    end
    
    GO -- "AgentTool" --> EC
    GO -- "AgentTool" --> PD
    
    subgraph MCP Server
        MCP[EcoGrantMatch MCP Server]:::utility
        MCP --- search_grants
        MCP --- get_grant_details
        MCP --- get_nonprofit_history
        MCP --- save_proposal_draft
    end
    
    EC --- MCP
    GO --- MCP
```

## Concepts Used

* **ADK 2.0 Workflow API**:
  The system utilizes a graph-based stateful workflow defined in `app/agent.py`. It uses sequential, conditional, and cyclic edges to orchestrate the entire process.
  - *Reference*: [agent.py:L286-302](file:///d:/adk-workspace/eco-grant-match/app/agent.py#L286-L302)

* **LlmAgent (Sub-agents) & AgentTool**:
  A specialized multi-agent hierarchy consisting of the lead orchestrator (`grant_orchestrator`) and two specialized sub-agents (`eligibility_checker` and `proposal_drafter`). The orchestrator delegates tasks to the sub-agents using the `AgentTool` wrapper.
  - *Reference*: [agent.py#L73-L133](file:///d:/adk-workspace/eco-grant-match/app/agent.py#L73-L133)

* **MCP (Model Context Protocol) Server**:
  Implemented in `app/mcp_server.py` using `FastMCP`. The server hosts local SQLite-backed mock databases for active grants and non-profit organization history. It registers stdio connection parameters within the ADK `McpToolset` class.
  - *Reference*: [mcp_server.py](file:///d:/adk-workspace/eco-grant-match/app/mcp_server.py) and [agent.py#L57-L66](file:///d:/adk-workspace/eco-grant-match/app/agent.py#L57-L66)

* **Security Checkpoint Node**:
  A custom python workflow node (`security_checkpoint`) that acts as a secure ingress gateway. It enforces PII scrubbing, prompt injection prevention, and ethical compliance checks before delegating work to any LLM.
  - *Reference*: [agent.py#L137-L222](file:///d:/adk-workspace/eco-grant-match/app/agent.py#L137-L222)

* **Human-in-the-Loop (HITL) Resumability**:
  The `review_node` yielding `RequestInput` prompts the user in the browser to approve or suggest revisions, establishing a cyclic loop back to the orchestrator.
  - *Reference*: [agent.py#L232-L289](file:///d:/adk-workspace/eco-grant-match/app/agent.py#L232-L289)

## Security Design

1. **PII Scrubbing**:
   Scrubs emails, phone numbers, and Tax IDs (EINs) in the input text via regex to ensure non-profit contact information remains private.
2. **Prompt Injection Guard**:
   Scans all incoming user input (org name and description) for known injection keywords to prevent model manipulation.
3. **Ethical Policy Enforcement**:
   Domain-specific keyword check that blocks proposals associated with weapons, tobacco, or fossil fuel expansion (e.g. coal plants or oil drilling).
4. **Structured Audit Log**:
   Outputs a structured JSON audit payload for every transaction, tracking decisions, safety metrics, and severity.

## MCP Server Design

The local MCP server exposes 4 tools to integrate with local storage:
1. `search_grants`: Allows agents to search the active grant catalog.
2. `get_grant_details`: Returns specific criteria, eligibility, and funding bounds for a grant.
3. `get_nonprofit_history`: Returns past performance metrics and historical projects of the non-profit to provide context for drafting.
4. `save_proposal_draft`: Saves completed proposals to a local file in the workspace.

## HITL Flow
The `review_node` forces a pause. When a proposal is generated (or if a warning is issued due to ineligibility), the agent presents the current state to the user.
- If the user responds `"approve"`, the proposal is finalized.
- If the user suggests changes, the workflow increments the `revision_count`, logs the feedback in `feedback_log`, and reruns the orchestrator to generate a refined draft.

## Demo Walkthrough
* **Case 1 (Ineligible Warning)**: A user submits `GreenCoast Initiative` seeking funding for beach cleanups. The eligibility checker correctly calculates a match score of 40/100 and points out that the non-profit was founded in 2023 and does not meet the 2-year operation history requirement. The review card warns the user about the mismatch.
* **Case 2 (Successful Proposal)**: A user submits `Forests For All` applying for the reforestation grant (`grant-102`). The eligibility checker finds an excellent match (score 90+/100). The drafter generates a professional proposal, which is presented to the user in the Playground UI.
* **Case 3 (Security Rejection)**: A user inputs a project description containing fossil fuel keywords. The security node immediately blocks the request and outputs a safety error message.

## Impact & Value Statement
EcoGrantMatch dramatically lowers the barrier of entry for local, grassroots non-profits to secure funding, helping drive environmental and social change. By integrating automated safety controls, databases, and multi-agent drafting under human supervision, it ensures that only eligible, high-quality, and ethically aligned proposals are prepared and submitted.
