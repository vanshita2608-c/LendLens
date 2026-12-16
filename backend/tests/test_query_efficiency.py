import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.db.session import engine
from app.main import app
from app.models import Loan, Repayment

client = TestClient(app)


@pytest.mark.parametrize("path", ["/api/dashboard/summary", "/api/portfolio/summary"])
def test_summaries_do_not_load_rows_one_by_one(path):
    """These run on every page load; per-loan queries or full ORM loads stall the free-tier server."""
    queries, loaded = [], []
    on_query = lambda *args: queries.append(args[2])
    on_load = lambda target, _: loaded.append(target)
    event.listen(engine, "before_cursor_execute", on_query)
    for model in (Loan, Repayment):
        event.listen(model, "load", on_load)
    try:
        assert client.get(path).status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", on_query)
        for model in (Loan, Repayment):
            event.remove(model, "load", on_load)
    assert len(queries) <= 10
    assert not loaded
