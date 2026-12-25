---
section: Added
---
- Freeze 29 binding controls for the `provided` table, not yet qualified on an engine, and re-freeze all
  165 requests with the empty table. No answer moves. The gate names the digest of what is frozen and of
  what the pinned engine reads, and fails when the pinned engine reads the table (#345).
