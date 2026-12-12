import os
import yaml
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
QUESTIONS_DIR = os.path.join(BASE_DIR, "data", "questions")

class RoleInfo(BaseModel):
    id: str
    display_name: str
    bank_file: str
    aliases: List[str] = Field(default_factory=list)
    question_counts_by_difficulty: Dict[int, int] = Field(default_factory=dict)
    total_questions: int = 0
    has_bank: bool = True
    status: str = "production"
    is_draft: bool = False

# Known aliases mapping to canonical role IDs
CANONICAL_ALIASES: Dict[str, List[str]] = {
    "software_developer": [
        "software developer", "software engineer", "developer", "programmer",
        "software dev", "swe", "sde", "backend developer", "frontend developer"
    ],
    "sales_executive": [
        "sales executive", "sales", "sales rep", "sales representative",
        "bdr", "sdr", "account executive", "inside sales", "business development executive"
    ],
    "customer_support": [
        "customer support", "customer service", "support", "helpdesk",
        "customer support associate", "support agent", "customer care", "client support"
    ],
    "bank_po": [
        "bank po", "bank probationary officer", "probationary officer", "po",
        "banker", "banking executive"
    ],
    "staff_nurse": [
        "staff nurse", "nurse", "registered nurse", "nursing", "clinical nurse"
    ],
    "teacher": [
        "teacher", "educator", "school teacher", "instructor", "faculty"
    ],
    "hr": [
        "hr", "human resources", "hr executive", "hr manager", "hr generalist", "hr associate", "talent acquisition"
    ],
    "accountant": [
        "accountant", "accountant / finance executive", "finance executive", "accounts executive",
        "senior accountant", "finance", "accounting", "chartered accountant", "cost accountant"
    ],
    "data_analyst": [
        "data analyst", "junior data analyst", "senior data analyst", "bi analyst",
        "business intelligence analyst", "analytics executive", "data analytics"
    ],
    "marketing_executive": [
        "marketing executive", "digital marketing executive", "marketing specialist",
        "growth marketer", "digital marketer", "performance marketer", "marketing"
    ],
    "fresher_behavioural": [
        "general / fresher behavioural", "fresher behavioural", "general behavioural",
        "behavioural", "behavioral", "fresher", "general", "fresher behavioral", "general behavioral"
    ],
    "business_analyst": [
        "business analyst", "ba", "business analysis", "senior business analyst", "junior business analyst"
    ],
    "digital_marketing": [
        "digital marketing specialist", "digital marketing", "seo", "sem", "performance marketing", "meta ads", "google ads"
    ],
    "financial_analyst": [
        "financial analyst", "fp&a", "finance analyst", "equity research analyst", "investment analyst"
    ],
    "full_stack_developer": [
        "full stack developer", "full stack", "fullstack developer", "fullstack", "mern developer", "mern stack developer"
    ],
    "operations_manager": [
        "operations manager", "ops manager", "operations", "supply chain manager", "operations lead"
    ]
}

def load_role_registry() -> Dict[str, RoleInfo]:
    """Scans data/questions/*.yaml to dynamically build the canonical role registry."""
    registry: Dict[str, RoleInfo] = {}
    if not os.path.exists(QUESTIONS_DIR):
        return registry

    for fn in sorted(os.listdir(QUESTIONS_DIR)):
        if fn.endswith(".yaml"):
            role_id = fn[:-5]
            if role_id not in CANONICAL_ALIASES:
                continue
            file_path = os.path.join(QUESTIONS_DIR, fn)
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    ydata = yaml.safe_load(f) or {}
                display_name = ydata.get("role") or role_id.replace("_", " ").title()
                levels = ydata.get("levels", {})

                # Standard difficulty mapping:
                # fresher -> 1, 1-3 years -> 2, senior -> 3
                diff_counts = {
                    1: len(levels.get("fresher", {}).get("main_questions", [])),
                    2: len(levels.get("1-3 years", {}).get("main_questions", [])),
                    3: len(levels.get("senior", {}).get("main_questions", []))
                }
                total = sum(diff_counts.values())
                aliases = CANONICAL_ALIASES.get(role_id, [display_name.lower(), role_id])
                status = str(ydata.get("status", "production")).strip().lower()
                is_draft = (status == "draft")

                registry[role_id] = RoleInfo(
                    id=role_id,
                    display_name=display_name,
                    bank_file=fn,
                    aliases=aliases,
                    question_counts_by_difficulty=diff_counts,
                    total_questions=total,
                    has_bank=True,
                    status=status,
                    is_draft=is_draft
                )
            except Exception as e:
                # Skip unparseable files
                continue

    return registry

_ROLE_REGISTRY: Optional[Dict[str, RoleInfo]] = None

def reload_role_registry() -> Dict[str, RoleInfo]:
    """Reloads the role registry from disk."""
    global _ROLE_REGISTRY
    _ROLE_REGISTRY = load_role_registry()
    return _ROLE_REGISTRY

def get_role_registry() -> Dict[str, RoleInfo]:
    global _ROLE_REGISTRY
    if _ROLE_REGISTRY is None:
        _ROLE_REGISTRY = load_role_registry()
    return _ROLE_REGISTRY

def get_supported_roles() -> List[Dict[str, Any]]:
    """Returns list of supported roles for GET /roles API."""
    reg = get_role_registry()
    return [r.model_dump() for r in reg.values()]

def resolve_role(role_input: str) -> Optional[RoleInfo]:
    """
    Resolves role input (name, alias, or id) to canonical RoleInfo.
    Returns None if the role is unsupported / unknown.
    """
    if not role_input or not isinstance(role_input, str):
        return None

    clean = role_input.strip().lower()
    reg = get_role_registry()

    # 1. Exact ID match
    if clean in reg:
        return reg[clean]

    # 2. Exact or normalized display name match
    for r in reg.values():
        if clean == r.display_name.lower() or clean == r.id.replace("_", " "):
            return r

    # 3. Alias match
    for r in reg.values():
        for alias in r.aliases:
            if clean == alias.lower():
                return r

    # 4. Normalized snake_case check
    snake = clean.replace(" ", "_").replace("-", "_")
    if snake in reg:
        return reg[snake]

    return None

def get_role_or_raise(role_input: str) -> RoleInfo:
    """
    Resolves role or raises ValueError with clear list of supported roles.
    Unknown roles must NEVER silently fall back to a generic template.
    """
    role_info = resolve_role(role_input)
    if role_info is None:
        reg = get_role_registry()
        supported = [r.display_name for r in reg.values()]
        raise ValueError(
            f"Unknown role '{role_input}'. Unknown roles are rejected. "
            f"Please choose from supported roles: {', '.join(supported)}."
        )
    return role_info
