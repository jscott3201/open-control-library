"""What the pinned Engine reads of a frozen request, until it reads the `provided` table.

A frozen request carries the table. The reader at `ENGINE_PIN` does not know it and refuses the
whole request. So the qualification sends a projection: the same bytes without the table, and
only when the table is empty. `binding_qualification.check_table_unread` fails as soon as the
pinned Engine reads the table, and this module goes then (fixture README, "The `provided` table
and the pinned Engine").
"""

import json

from tools.lint.tests.binding_literals import digest, encoded, unique

# The aggregate of the 165 projected requests. `binding_sites.REQUESTS_SHA256` is the aggregate
# of the frozen ones. This one is what the pinned Engine answered.
ENGINE_READS_SHA256 = "dab97b5ab0b823e92c2b121c397bb17af3ee4a65b4c2f0a90c4f0c60ce315871"


def engine_request(raw):
    """Remove an empty `provided` table from one frozen request. Refuse any other table."""
    request = json.loads(raw, object_pairs_hook=unique)
    if request["host"].pop("provided", None) != []:
        raise ValueError("only an empty provided table is projected")
    return encoded(request)


def engine_requests(requests):
    """Project the frozen requests, under the lock of the bytes that the Engine reads."""
    reads = {key: engine_request(raw) for key, raw in requests.items()}
    if digest(b"".join(reads[k] for k in sorted(reads))) != ENGINE_READS_SHA256:
        raise ValueError("projected request digest mismatch")
    return reads
