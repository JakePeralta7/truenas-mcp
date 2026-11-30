# Evaluations

`truenas.xml` contains ten read-only questions for `truenas-mcp`. Every answer
is stable for the reference appliance described below; adjust the answers when
running against a different appliance.

## Reference appliance

| Object | Value |
| --- | --- |
| Boot pool | `boot-pool` |
| Data pool | `tank` |
| Datasets | `tank/data`, `tank/backup` |
| Snapshot | `tank/data@daily` |
| SMB share | `media` → `/mnt/tank/media` |
| NFS share | id `1` → `/mnt/tank/data` |
| Installed app | `plex` (stopped) |
| Virtual machine | `ubuntu` (running) |
| Local user | `alice`, uid `1000`, group `ops` |

## Running the set

Point the server at the reference appliance with a read-only API key:

```powershell
$env:TRUENAS_URL = "wss://nas.example.com/api/current"
$env:TRUENAS_API_KEY = "..."
$env:TRUENAS_READ_ONLY = "true"
```

Then answer each question with `list_*` / `get_*` tools only. No write tool is
needed or registered in read-only mode.
