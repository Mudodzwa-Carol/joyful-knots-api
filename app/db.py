import os

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

load_dotenv()  # copies the values in .env into environment variables


def get_db():
    """Give each request its own database connection.

    The `with` block makes the whole request one transaction:
    it commits if the endpoint finishes normally, and undoes
    everything if an error is raised.
    """
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn:
        yield conn
