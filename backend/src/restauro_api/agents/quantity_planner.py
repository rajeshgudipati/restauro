"""QuantityPlannerAgent — weekly ingredient needs from calendar + BOMs. (Build 4)"""
from restauro_api.celery_app import app


@app.task(name="agents.quantity_planner", queue="ai_agents")
def run(restaurant_id: int, date_from: str, date_to: str) -> dict:
    raise NotImplementedError("QuantityPlannerAgent is implemented in Build 4")
