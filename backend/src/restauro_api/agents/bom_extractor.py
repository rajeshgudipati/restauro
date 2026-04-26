"""BOMExtractorAgent — extracts ingredients from dish photo/URL. (Build 3)"""
from restauro_api.celery_app import app


@app.task(name="agents.bom_extractor", queue="ai_agents")
def run(menu_item_id: int) -> dict:
    raise NotImplementedError("BOMExtractorAgent is implemented in Build 3")
