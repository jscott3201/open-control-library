---
section: Changed
---
- The gate refuses a bundle whose receipt does not show a complete, passed run of every scenario in
  Reference and in Checked execution (V-5), and names the run that is missing or failed. A new step
  shows that `oce verify` fails a graph that only Checked refuses. No content id changes (#469).
