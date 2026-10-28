# objstore-portability

Hordozható cloud-native alkalmazás objektumtárolással – szakdolgozati projekt.

| Mappa | Tartalom |
| --- | --- |
| `app/` | Backend (FastAPI), tárolási adapterek, kompatibilitási tesztsor, Dockerfile |
| `helm/objstore-app/` | Helm chart, szolgáltatónként egy values-fájl |
| `infra/` | Terraform / OpenTofu modulok (aws, azure, otc) |
| `results/` | Tesztsor-kimenetek, mérési eredmények |
| `.github/workflows/` | Image-építés GitHub Actionsszel (ghcr.io) |
