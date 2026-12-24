
# Antigravity Domain-Aware Import Logic
try:
    from lib.paths import REPO_ROOT
except ImportError:
    import sys
    from pathlib import Path
    SCRIPTS_DIR = Path(__file__).resolve().parents[1]
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.append(str(SCRIPTS_DIR))
    for domain in ["health", "context", "delivery", "orchestration", "analysis", "models", "knowledge", "dev"]:
        d_path = str(SCRIPTS_DIR / domain)
        if d_path not in sys.path:
            sys.path.append(d_path)

import sys
from pathlib import Path

from lib.common import print_json


def parse_frontmatter(content):
    if not content.startswith("---"):
        return {}, content
    parts = content.split("---", 2)
    if len(parts) < 3:
        return {}, content
    
    fm_text = parts[1]
    body = parts[2]
    fm = {}
    for line in fm_text.strip().splitlines():
        if ":" in line:
            key, val = line.split(":", 1)
            fm[key.strip()] = val.strip()
    return fm, body

def load_matrix():
    """
    Dynamically builds agent matrix by scanning the .agent/agents/ folder.
    Resolves the path relative to this script file so it works regardless of CWD.
    """
    # Resolve from script location: .agent/scripts/orchestration/ -> .agent/agents/
    _script_dir = Path(__file__).resolve().parent
    agents_dir = _script_dir.parents[1] / "agents"
    # Fallback: CWD-based (for backward compatibility when run from repo root)
    if not agents_dir.exists():
        agents_dir = Path(".agent/agents")
    matrix = {"agents": []}
    
    if not agents_dir.exists():
        return matrix

    for agent_file in agents_dir.rglob("*.md"):
        try:
            content = agent_file.read_text(encoding="utf-8")
            fm, _ = parse_frontmatter(content)
            
            if not fm:
                continue
                
            # Extract domains from frontmatter (comma-separated string)
            domains = [d.strip() for d in fm.get("domains", "").split(",") if d.strip()]
            
            # Add agent to the matrix
            matrix["agents"].append({
                "id": agent_file.stem,
                "domains": domains,
                "description": fm.get("description", "No description provided."),
                "skills": [s.strip() for s in fm.get("skills", "").split(",") if s.strip()]
            })
        except Exception as e:
            print(f"⚠️ Error parsing {agent_file}: {e}")
            
    return matrix

CROSS_REPO_SIGNALS = [
    "neighboring repos", "other services", "compare repos", "all charts",
    "consistency across", "cross-service", "neighboring repos", "audit across",
    "other repos", "system-wide", "other projects", "all services",
    "compare other", "cross-repo", "other services", "other repos",
]

def is_cross_repo_request(task_description: str) -> bool:
    """Hard-override detector: returns True if task requires cross-repo/cross-service scope.
    These tasks always route to orchestrator, bypassing the auction entirely."""
    task_lower = task_description.lower()
    return any(signal in task_lower for signal in CROSS_REPO_SIGNALS)


def find_candidates(task_description):
    """
    Search for candidates based on the dynamic matrix.
    """
    # Hard-override: cross-repo signals always go to orchestrator
    if is_cross_repo_request(task_description):
        print("🌐 Cross-repo/cross-service signal detected → hard-routing to orchestrator (no auction)")
        return [{"id": "orchestrator", "score": 99, "indicators": ["cross-repo-override"], "description": "Cross-repo scope requires orchestrator"}]

    matrix = load_matrix()
    candidates = []
    task_lower = task_description.lower()
    
    for agent in matrix["agents"]:
        match_score = 0
        matched_indicators = []
        
        # 1. Direct domain match (+1 for each)
        for domain in agent["domains"]:
            if domain.lower() in task_lower:
                match_score += 1
                matched_indicators.append(f"domain:{domain}")
        
        # 2. Skill match (SKILLS) (+2 each as it is more precise)
        for skill in agent.get("skills", []):
            # Check both full skill name and its parts (e.g., 'go' in 'go-patterns')
            skill_clean = skill.lower().replace("-", " ")
            if skill.lower() in task_lower or skill_clean in task_lower:
                match_score += 2
                matched_indicators.append(f"skill:{skill}")
        
        # 3. Agent ID match (if task is explicitly for them) (+3)
        if agent["id"].lower() in task_lower:
            match_score += 3
            matched_indicators.append(f"identity:{agent['id']}")

        if match_score > 0:
            candidates.append({
                "id": agent["id"],
                "score": match_score,
                "indicators": matched_indicators,
                "description": agent["description"]
            })
            
    # Sort by relevance
    candidates.sort(key=lambda x: x["score"], reverse=True)
    return candidates

def run_auction(session_id, role, subtask_desc):
    """
    Simulates the bidding process.
    Takes a role and subtask description, returns the best candidate.
    """
    print(f"📢 Auction started for role: [{role}]")
    print(f"📝 Subtask: {subtask_desc}")
    
    candidates = find_candidates(subtask_desc)
    
    if not candidates:
        # Fallback to orchestrator if no one fits
        print("⚠️ No direct domain matches. Assigning default agent: orchestrator.")
        return {"id": "orchestrator", "status": "assigned_fallback"}

    print(f"👥 Candidates found: {[c['id'] for c in candidates]}")
    
    # If multiple candidates, mark for The Arena (Phase 3)
    if len(candidates) > 1:
        print(f"⚔️ Conflict detected! Candidates {candidates[0]['id']} and {candidates[1]['id']} will enter The Arena.")
        return {
            "id": "PENDING_ARENA",
            "candidates": [c["id"] for c in candidates],
            "role": role
        }
    
    winner = candidates[0]
    print(f"🏆 Winner: {winner['id']} (Score: {winner['score']})")
    return {"id": winner["id"], "status": "assigned_via_auction"}

if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Usage: agent_auctioneer.py <session_id> <role> <subtask_desc>")
        sys.exit(1)
        
    session_id = sys.argv[1]
    role = sys.argv[2]
    subtask_desc = sys.argv[3]
    
    result = run_auction(session_id, role, subtask_desc)
    print_json(result)
