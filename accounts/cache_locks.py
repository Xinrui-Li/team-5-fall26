"""Locks for values in the shared cache that are read, changed and saved."""

from contextlib import contextmanager

from django.db import connection, transaction


@contextmanager
def cache_key_lock(key):
    """Let one request at a time update the cache value stored under ``key``.

    The cache has no atomic increment: even the database cache's ``incr()``
    reads the value and then writes it, so simultaneous requests could read
    the same count and lose one. A PostgreSQL advisory lock makes the others
    wait until this transaction commits, in every server process. Different
    keys don't wait for each other.
    """
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [key]
            )
        yield
