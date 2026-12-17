from pydantic import BaseModel


class PlanInfo(BaseModel):
    plan_id: str
    display_name: str
    requests_per_hour: int | None


class PlanUpdate(BaseModel):
    plan: str  # "free" | "premium" | "enterprise"