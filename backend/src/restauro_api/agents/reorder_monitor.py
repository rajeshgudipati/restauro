"""ReorderMonitorAgent — creates draft POs when stock hits reorder point. (Build 5)"""

from restauro_api.celery_app import app


@app.task(name="agents.reorder_monitor", queue="ai_agents")
def run(restaurant_id: int) -> dict:
    raise NotImplementedError("ReorderMonitorAgent is implemented in Build 5")
