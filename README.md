# objstore-portability

Hordozható cloud-native alkalmazás objektumtárolással – szakdolgozati projekt.

| Mappa | Tartalom |
| --- | --- |
| `app/` | Backend (FastAPI), tárolási adapterek, kompatibilitási tesztsor, Dockerfile |
| `helm/objstore-app/` | Helm chart, szolgáltatónként egy values-fájl |
| `infra/` | Terraform / OpenTofu modulok (aws, azure, otc) |
| `results/` | Tesztsor-kimenetek, mérési eredmények |
| `.github/workflows/` | Image-építés GitHub Actionsszel (ghcr.io) |

## Kompatibilitási tesztsor

```
cd app
python compat.py --out ../results
```

Eredmény tesztenként: `ok`, `eltéréssel` (működik, de másképp viselkedik), `fail`.
A `--out` mappába `<szolgáltató>-<időbélyeg>.json` és `.csv` kerül.
`--large-mb` / `COMPAT_LARGE_MB`: a multipart teszt fájlmérete (alapból 20 MB).

## Telepítés Kubernetesre

Infrastruktúra (OpenTofu) és Helm-telepítés AWS EKS-re, Azure AKS-re és T Cloud Public CCE-re: [infra/README.md](infra/README.md).
