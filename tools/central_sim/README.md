# central_sim

Local helper scripts to simulate central-side consumption of Redis-ingested events.
- Reads `event:{event_id}` hash and `eventbin:{event_id}:thumb|clip` binaries
- Useful for local E2E verification without the full central stack
