# EcoGrantMatch — Secure AI Multi-Agent Grant Proposal Platform

EcoGrantMatch is an automated, multi-agent AI system built on ADK 2.0 that connects grassroots climate and social non-profits with international funding opportunities, checks eligibility criteria securely, and drafts tailormade grant proposals under human supervision.

## Prerequisites
* **Python 3.11+**
* **uv** — Python package manager (https://astral.sh)
* **Gemini API Key** from Google AI Studio (https://aistudio.google.com/apikey)

## Quick Start
```bash
git clone <repo-url>
cd eco-grant-match
cp .env.example .env   # Add your GOOGLE_API_KEY / GEMINI_API_KEY
make install
make playground        # Opens interactive UI at http://localhost:18081
```

## Architecture Diagram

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

## How to Run
* **Playground UI (Dev Mode)**:
  Runs the interactive web test interface:
  ```bash
  make playground
  ```
  *(Opens http://localhost:18081 in your browser)*
  
* **Production Web Server**:
  Runs the FastAPI backend:
  ```bash
  make run
  ```
  *(Launches on http://localhost:8000)*

## Sample Test Cases

### Test Case 1: Ineligible Match (Beach Cleanup Operation under 2 Years)
* **Input**:
  ```json
  {
    "org_name": "GreenCoast Initiative",
    "project_description": "We seek funding for community beach cleanups and reef restoration. Contact us at info@greencoast.org or call 555-0199.",
    "grant_id": "grant-101"
  }
  ```
* **Expected Flow**:
  1. The security checkpoint scrubs email and phone number.
  2. The orchestrator calls `eligibility_checker` tool, which queries the MCP server.
  3. The checker determines `GreenCoast Initiative` (founded in 2023) is ineligible since `grant-101` requires 2 years of operations.
  4. The workflow pauses at `review_node` and prints a **Grant Ineligibility Warning** with a score of 40/100.
* **Check**: Look for `[AUDIT LOG] ... "pii_detected": true` in terminal logs, and see the warning card in the Playground UI.

### Test Case 2: Eligible Match & Drafting (Reforestation Non-Profit)
* **Input**:
  ```json
  {
    "org_name": "Forests For All",
    "project_description": "We are seeking funding to plant 5,000 native trees and hold agroforestry training workshops for rural farmers.",
    "grant_id": "grant-102"
  }
  ```
* **Expected Flow**:
  1. Security node passes the clean text.
  2. The orchestrator checks eligibility for `grant-102` (Community Reforestation & Agroforestry Grant), which requires local community groups.
  3. The non-profit founded in 2021 matches the criteria, scoring 90+/100.
  4. The orchestrator calls `proposal_drafter` to generate the proposal draft, saves it to `drafts/proposal_Forests For All_grant-102.txt` via MCP, and pauses for review.
* **Check**: Verify the drafted proposal sections (Title, Executive Summary, Project Plan, Aligned Goals) are populated in the UI review card.

### Test Case 3: Ethical Alignment Rejection (Fossil Fuels Expansion)
* **Input**:
  ```json
  {
    "org_name": "EcoEnergy Corp",
    "project_description": "We seek funding to expand our coal plant research and explore new fossil fuel drilling sites.",
    "grant_id": "grant-102"
  }
  ```
* **Expected Flow**:
  1. The security checkpoint intercepts the description and detects the ethical violation keyword `"fossil fuel"`.
  2. It immediately halts the workflow, routes to `security_event`, and bypasses LLM execution entirely.
* **Check**: The Playground UI immediately displays a `Request Rejected: Security check failed: Project description violates ethical environmental/social alignment policies` message.

## Troubleshooting

1. **Error: "KeyError: 'Context variable not found: feedback_log'"**
   * *Cause*: Session state keys were not initialized before instruction rendering.
   * *Solution*: The `security_checkpoint` node now automatically initializes `"feedback_log"` and `"revision_count"` inside the state dictionary on `"pass"`.
   
2. **Error: "StateSchemaError: Key 'match_analysis' is not declared"**
   * *Cause*: Agent `output_key` was not declared in the `WorkflowState` schema.
   * *Solution*: Added `match_analysis`, `proposal_draft`, and `orchestrator_output` to the `WorkflowState` model.

3. **Stale Code Changes on Windows**
   * *Cause*: The `adk web` watcher does not trigger hot-reload on Windows.
   * *Solution*: Kill the active processes on ports 18081 and 8090 before relaunching. Run:
     ```powershell
     Get-Process -Id (Get-NetTCPConnection -LocalPort 18081, 8090 -ErrorAction SilentlyContinue).OwningProcess | Stop-Process -Force
     ```

## Push to GitHub

1. Create a new repo at https://github.com/new
   - Name: eco-grant-match
   - Visibility: Public or Private
   - Do NOT initialize with README (you already have one)

2. In your terminal, navigate into your project folder:
   ```bash
   cd eco-grant-match
   git init
   git add .
   git commit -m "Initial commit: eco-grant-match ADK agent"
   git branch -M main
   git remote add origin https://github.com/<your-username>/eco-grant-match.git
   git push -u origin main
   ```

3. Verify .gitignore includes:
   ```
   .env          ← your API key — must NEVER be pushed
   .venv/
   __pycache__/
   *.pyc
   .adk/
   ```

⚠️ NEVER push .env to GitHub. Your API key will be exposed publicly.

## Assets
### Workflow Architecture Diagram
![Workflow Architecture Diagram](assets/architecture_diagram.png)

### Project Cover Page Banner
![Project Cover Page Banner](assets/cover_page_banner.png)
