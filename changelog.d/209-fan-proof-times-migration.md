---
section: Migration notes
---
- **Times and severity of the fan proof rules:** a failed start alarmed after 15 s (AHU), 60 s (FCU,
  FPB) or 120 s (TOWER), and now after 15 s at severity 1. Set `start_proof_time` above the slowest
  healthy start. A stop took the same times, and now 60 s at severity 3. Set `command_off_time`
  above the slowest healthy stop. Add the interval at which the host refreshes the status to both
  (#209, #241).
