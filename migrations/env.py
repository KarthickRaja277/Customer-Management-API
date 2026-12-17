from alembic import context
from sqlalchemy import create_engine

from app.config import DATABASE_URL
from app.database import Base
from app import models  # noqa: F401  (registers the tables)

engine = create_engine(DATABASE_URL)
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
