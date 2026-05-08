"""InvoiceOCRAgent — extracts line items from vendor invoices. (Build 10)"""

from restauro_api.celery_app import app


@app.task(name="agents.invoice_ocr", queue="ai_agents")
def run(invoice_intake_id: int) -> dict:
    raise NotImplementedError("InvoiceOCRAgent is implemented in Build 10")
