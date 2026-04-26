"""MenuValidatorAgent — validates uploaded menu text/PDF via Claude. (Build 2)"""
from restauro_api.celery_app import app


@app.task(name="agents.menu_validator", queue="ai_agents")
def run(menu_intake_id: int) -> dict:
    raise NotImplementedError("MenuValidatorAgent is implemented in Build 2")
