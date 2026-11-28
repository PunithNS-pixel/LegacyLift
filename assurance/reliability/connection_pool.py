import queue
import threading


class PooledConnection:

    def __init__(self, connection, pool):
        self._connection = connection
        self._pool = pool
        self._closed = False

    def __getattr__(self, name):
        if self._closed:
            raise RuntimeError("Connection already returned")
        return getattr(self._connection, name)

    def close(self):
        if not self._closed:
            self._closed = True
            self._pool.release(self._connection)


class ConnectionPool:

    def __init__(self, factory, max_size=20):
        self.factory = factory
        self.max_size = max_size
        self.available = queue.LifoQueue(maxsize=max_size)
        self.slots = threading.BoundedSemaphore(max_size)
        self.lock = threading.Lock()

        self.created = 0
        self.reused = 0
        self.discarded = 0

    def acquire(self):

        if not self.slots.acquire(timeout=10):
            raise TimeoutError("Database connection pool exhausted")

        connection = None

        try:
            try:
                connection = self.available.get_nowait()

                cursor = connection.cursor()
                cursor.execute("SELECT 1")
                cursor.fetchone()
                cursor.close()
                connection.rollback()

                with self.lock:
                    self.reused += 1

            except queue.Empty:
                connection = self.factory()

                with self.lock:
                    self.created += 1

            except Exception:
                if connection is not None:
                    self.discard(connection)

                connection = self.factory()

                with self.lock:
                    self.created += 1

            return PooledConnection(connection, self)

        except Exception:
            self.slots.release()
            raise

    def discard(self, connection):
        try:
            connection.close()
        except Exception:
            pass

        with self.lock:
            self.discarded += 1

    def release(self, connection):
        try:
            connection.rollback()
            self.available.put_nowait(connection)

        except Exception:
            self.discard(connection)

        finally:
            self.slots.release()

    def statistics(self):
        with self.lock:
            return {
                "max_connections": self.max_size,
                "connections_created": self.created,
                "connections_reused": self.reused,
                "connections_discarded": self.discarded,
                "idle_connections": self.available.qsize()
            }
