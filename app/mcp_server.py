import os
import json
from mcp.server.fastmcp import FastMCP

# Create a FastMCP server
mcp = FastMCP("EcoGrantMatch")

# Mock Grant Database
GRANTS_DB = [
    {
        "grant_id": "grant-101",
        "title": "Global Ocean Protection Initiative",
        "funder": "Blue Marine Foundation",
        "eligibility_criteria": "Registered NGOs working on marine conservation, ocean cleanup, or coastal preservation. Must have at least 2 years of active operation.",
        "description": "Funding projects focused on protecting marine ecosystems, reducing plastic pollution, and restoring coral reefs globally.",
        "funding_limit": 100000.0,
        "deadline": "2026-12-31"
    },
    {
        "grant_id": "grant-102",
        "title": "Community Reforestation & Agroforestry Grant",
        "funder": "EarthGreen Alliance",
        "eligibility_criteria": "Local community groups or environmental non-profits. Projects must involve local community members and planting native species.",
        "description": "Supporting grassroots reforestation efforts, urban greening, and community agroforestry systems to combat climate change.",
        "funding_limit": 50000.0,
        "deadline": "2026-10-15"
    },
    {
        "grant_id": "grant-103",
        "title": "Youth Climate Advocacy Fund",
        "funder": "NextGen Climate Action",
        "eligibility_criteria": "Youth-led non-profits or organizations with a primary focus on mobilizing youth (under 30) for climate policy advocacy.",
        "description": "Grants to support grassroots youth organizing, climate education workshops, and representation at environmental summits.",
        "funding_limit": 25000.0,
        "deadline": "2026-09-01"
    },
    {
        "grant_id": "grant-104",
        "title": "Clean Energy for Schools",
        "funder": "Solar Futures Foundation",
        "eligibility_criteria": "Educational non-profits or community organizations partnering with local public schools in low-income areas.",
        "description": "Funding solar panel installations, energy efficiency audits, and clean energy education for public schools.",
        "funding_limit": 75000.0,
        "deadline": "2026-11-30"
    }
]

# Mock Non-profit History Database
NONPROFITS_DB = {
    "GreenCoast Initiative": {
        "mission": "Protect coastal ecosystems and ocean life through community-led beach cleanups and education.",
        "founded": 2023,
        "past_projects": [
            "Coastal Cleanup 2024: Removed 15 tons of waste from local beaches.",
            "Reef Restoration: Restored 500 square meters of coral reef in partnership with local divers."
        ],
        "impact_metrics": "Cleaned 20 miles of shoreline; engaged 1200+ volunteers; restored 2 critical reef areas."
    },
    "Forests For All": {
        "mission": "Restoring native forest cover in rural communities and promoting sustainable agriculture.",
        "founded": 2021,
        "past_projects": [
            "Plant-A-Tree 2023: Planted 10,000 native trees on degraded community land.",
            "Agroforestry Workshop: Trained 150 local farmers in sustainable soil management."
        ],
        "impact_metrics": "10,000 trees planted with 85% survival rate; 150 farmers trained; 3 pilot agroforestry farms established."
    }
}

@mcp.tool()
def search_grants(query: str) -> str:
    """Searches the database of active grants using keywords in title or description.

    Args:
        query: The search term or keywords (e.g., 'ocean', 'reforestation', 'youth').

    Returns:
        A JSON string containing matching grant opportunities.
    """
    query = query.lower()
    matches = []
    for grant in GRANTS_DB:
        if query in grant["title"].lower() or query in grant["description"].lower() or query in grant["eligibility_criteria"].lower():
            matches.append(grant)
    return json.dumps(matches, indent=2)

@mcp.tool()
def get_grant_details(grant_id: str) -> str:
    """Retrieves full details for a specific grant by its unique ID.

    Args:
        grant_id: The unique ID of the grant (e.g., 'grant-101').

    Returns:
        A JSON string containing the grant's details, or an error message if not found.
    """
    for grant in GRANTS_DB:
        if grant["grant_id"] == grant_id:
            return json.dumps(grant, indent=2)
    return json.dumps({"error": f"Grant with ID {grant_id} not found."})

@mcp.tool()
def get_nonprofit_history(org_name: str) -> str:
    """Retrieves historical background, mission, and past projects for a non-profit organization.

    Args:
        org_name: The name of the non-profit organization (e.g., 'GreenCoast Initiative').

    Returns:
        A JSON string with the organization's history and metrics, or an empty template if not found.
    """
    # Case-insensitive lookup
    for name, data in NONPROFITS_DB.items():
        if name.lower() == org_name.lower():
            return json.dumps({"org_name": name, **data}, indent=2)
    
    # Return empty template if not found
    return json.dumps({
        "org_name": org_name,
        "mission": "Grassroots community initiatives.",
        "founded": 2025,
        "past_projects": ["Initial community outreach and project planning."],
        "impact_metrics": "Established initial volunteer network."
    }, indent=2)

@mcp.tool()
def save_proposal_draft(filename: str, content: str) -> str:
    """Saves a draft grant proposal to a local file in the workspace directory.

    Args:
        filename: Name of the file to save (e.g., 'proposal_draft_ocean.txt').
        content: The text content of the proposal.

    Returns:
        A JSON string confirming success or error details.
    """
    # Ensure the filename is safe
    safe_filename = os.path.basename(filename)
    if not safe_filename.endswith((".txt", ".md")):
        safe_filename += ".txt"
        
    try:
        # Save in the project directory
        os.makedirs("drafts", exist_ok=True)
        filepath = os.path.join("drafts", safe_filename)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        return json.dumps({"status": "success", "filepath": filepath})
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})

if __name__ == "__main__":
    mcp.run()
