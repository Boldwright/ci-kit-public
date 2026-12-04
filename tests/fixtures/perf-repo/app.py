"""A stand-in service for ci-kit's own performance job (synthetic: no client data, no network, no database).

Each lookup runs QUERIES_PER_LOOKUP spans named like a database call, each taking about QUERY_MS. The job plants a
regression by changing one of the two numbers in a copy of this file and requires the performance check to fail.
"""
import time

from opentelemetry import trace

QUERIES_PER_LOOKUP = 1
QUERY_MS = 10

tracer = trace.get_tracer("perf-fixture")


def lookup(key: str) -> str:
    for _ in range(QUERIES_PER_LOOKUP):
        with tracer.start_as_current_span("SELECT orders"):
            time.sleep(QUERY_MS / 1000)
    return key.upper()


if __name__ == "__main__":
    print(lookup("synthetic-key"))
