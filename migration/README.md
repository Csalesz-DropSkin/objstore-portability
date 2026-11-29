# Migration test

Copies a generated test dataset with rclone in two directions and records what arrived:

1. AWS S3 -> T Cloud Public OBS (S3 -> S3)
2. T Cloud Public OBS -> Azure Blob Storage (S3 -> own API)

Plus one extra run with `--s3-versions` to see how object versions are handled.

## Prerequisites

- rclone (`winget install Rclone.Rclone`)
- Python with the app dependencies (`pip install -r app/requirements.txt`)
- The storage part of the three OpenTofu modules (buckets and access keys), no clusters needed
- All steps on the same day: the buckets' lifecycle rules delete old object versions after one day

## Steps (PowerShell, from the `migration` folder)

```powershell
.\migrate.ps1 env                       # asks for the keys once, lists the three buckets
python generate_data.py                 # 300 objects into AWS, writes results/migration-manifest.json
.\migrate.ps1 aws-to-obs
python verify.py --target obs --label aws-to-obs
.\migrate.ps1 aws-to-obs-versions
python verify.py --target obs --label aws-to-obs-versions --prefix migration-versions/
.\migrate.ps1 obs-to-azure
python verify.py --target azure --label obs-to-azure
```

Results are written to `results/migration-*.json` and `results/migration-*.log`.
Keys are only kept as environment variables of the current PowerShell window.
