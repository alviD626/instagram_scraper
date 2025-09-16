from sqlalchemy import UUID
from sqlalchemy import create_engine, delete, MetaData, select, Table, update
from sqlalchemy.engine.url import URL
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import sessionmaker

from app.repositories.db.db_utils import dbConfigs


db_url = URL.create(
    drivername="postgresql+psycopg2",
    username=dbConfigs.dbuser,
    password=dbConfigs.password,
    host=dbConfigs.host,
    port=dbConfigs.port,
    database=dbConfigs.dbname,
)

engine = create_engine(db_url, echo=False)
metadata = MetaData()
Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_session() -> sessionmaker:
    return Session()


def get_table(table_name: str) -> Table:
    return Table(table_name, metadata, autoload_with=engine)


def create_tables() -> None:
    Base.metadata.create_all(engine)


def insert_record(session: sessionmaker, record: declarative_base) -> None:
    try:
        session.add(record)
        session.commit()
    except SQLAlchemyError as e:
        print(f"Error inserting record '{record.id}' in '{record.__tablename__}': {e}")
        session.rollback()


def query_records(
    session: sessionmaker, table: Table | type[declarative_base], **filters
) -> list | None:
    try:
        query = select(table)
        if filters:
            for column, value in filters.items():
                query = query.where(table.c[column] == value)
        result = session.execute(query).mappings()
        return result.all()
    except SQLAlchemyError as e:
        print(f"Error querying records from table '{table.name}': {e}")
        return None


def get_record(
    session: sessionmaker, table: Table, record_id: UUID | int
) -> dict | None:
    try:
        query = select(table).where(table.c.id == record_id)
        result = session.execute(query).mappings()
        return result.first()
    except SQLAlchemyError as e:
        print(f"Error retrieving record '{record_id}' from '{table.name}': {e}")
        return None


def update_record(
    session: sessionmaker, table: Table, record_id: UUID | int, **values
) -> None:
    try:
        update_stmt = update(table).where(table.c.id == record_id).values(**values)
        session.execute(update_stmt)
        session.commit()
    except SQLAlchemyError as e:
        print(f"Error updating record '{record_id}' in '{table.name}': {e}")
        session.rollback()


def delete_record(session: sessionmaker, table: Table, record_id: UUID | int) -> None:
    try:
        delete_stmt = delete(table).where(table.c.id == record_id)
        session.execute(delete_stmt)
        session.commit()
    except SQLAlchemyError as e:
        print(f"Error deleting record '{record_id}' from '{table.name}': {e}")
        session.rollback()
