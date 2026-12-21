"""Idempotently register the fixed simulated Target A metadata in platform DB."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import select

from app.db.models import Service, Target
from app.db.session import get_engine

TARGET_ID = UUID("11111111-1111-4111-8111-111111111111")
API_ID = UUID("22222222-2222-4222-8222-222222222222")
DB_ID = UUID("33333333-3333-4333-8333-333333333333")

def run() -> None:
    from app.core.config import get_settings
    from sqlalchemy.orm import Session
    engine = get_engine(get_settings())
    with Session(engine) as session:
        target = session.scalar(select(Target).where(Target.id == TARGET_ID))
        if target is None:
            target = Target(id=TARGET_ID, slug="target-a-shop", name="Target A Shop", environment="simulated", is_simulated=True, description="Disposable Target A simulator metadata.")
            session.add(target)
        for service_id, name, service_type in ((API_ID, "shop-api", "api"), (DB_ID, "shop-db", "database")):
            if session.scalar(select(Service).where(Service.id == service_id)) is None:
                session.add(Service(id=service_id, target_id=TARGET_ID, name=name, service_type=service_type))
        session.commit()

if __name__ == "__main__": run()
