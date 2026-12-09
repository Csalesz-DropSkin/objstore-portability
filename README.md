# objstore-portability

Hordozható felhőnatív alkalmazás objektumtárolással – szakdolgozati projekt
(Kállay Tamás, Óbudai Egyetem NIK, 2026).

Egy egyszerű fájlmegosztó REST API, amely ugyanazzal a kóddal fut Amazon S3-on,
T Cloud Public OBS-en és Azure Blob Storage-on. A szolgáltatót csak a konfiguráció
választja ki. A repó tartalmazza a kompatibilitási tesztsort, a Helm chartot, a
szolgáltatónkénti OpenTofu-modulokat és a migrációs szkripteket is.

| Mappa | Tartalom |
| --- | --- |
| `app/` | Backend (FastAPI), tárolási adapterek, kompatibilitási tesztsor, Dockerfile |
| `helm/objstore-app/` | Helm chart, szolgáltatónként egy values-fájl |
| `infra/` | OpenTofu/Terraform modulok (`aws`, `azure`, `otc`) |
| `migration/` | Adatmigráció rclone-nal és ellenőrzés |
| `results/` | Tesztsor-kimenetek, mérési eredmények |
| `.github/workflows/` | Image-építés (ghcr.io) és ellenőrzések GitHub Actionsszel |

## 1. Szükséges alkalmazások és eszközök

**Alkalmazások**

| Alkalmazás | Mire való |
| --- | --- |
| Visual Studio Code (vagy más szerkesztő) | A kód megnyitása, szerkesztése |
| Böngésző | Az API kipróbálása a beépített Swagger-felületen (`/docs`) |
| A szolgáltatók webes konzolja (AWS, Azure Portal, T Cloud Public) | A létrehozott erőforrások ellenőrzése |

**Eszközök**

| Eszköz | Verzió | Mire kell |
| --- | --- | --- |
| Python | 3.12 | Az alkalmazás és a tesztsor helyi futtatása |
| pip | – | A Python-függőségek telepítése (`app/requirements.txt`) |
| Docker | – | Az image helyi építése (opcionális, a CI is megépíti) |
| OpenTofu | ≥ 1.6 | Az infrastruktúra létrehozása (`infra/`) |
| kubectl | – | A Kubernetes-fürtök kezelése |
| Helm | 3 | Az alkalmazás telepítése a fürtre |
| AWS CLI | 2 | Bejelentkezés és kubeconfig az EKS-hez |
| Azure CLI | – | Bejelentkezés és kubeconfig az AKS-hez |
| rclone | – | Az adatmigráció (`migration/`) |

Windows alatt mind telepíthető wingettel:

```powershell
winget install Python.Python.3.12
winget install OpenTofu.Tofu
winget install Kubernetes.kubectl
winget install Helm.Helm
winget install Amazon.AWSCLI
winget install Microsoft.AzureCLI
winget install Rclone.Rclone
```

Ezen felül legalább egy szolgáltatónál kell egy tároló (bucket vagy konténer) és egy
hozzá tartozó, legkisebb jogú hozzáférési kulcs. Ezeket az `infra/` modulok hozzák létre.

## 2. A projekt elindítása

### a) Helyi futtatás (a leggyorsabb)

Az alkalmazás a gépen fut, a tároló a felhőben van. Az `app` mappából:

```powershell
cd app
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

A szolgáltatót környezeti változók választják ki. Példa AWS S3-hoz:

```powershell
$env:STORAGE_BACKEND       = "s3"
$env:PROVIDER_NAME         = "aws"
$env:S3_BUCKET             = "<bucket neve>"
$env:S3_REGION             = "eu-central-1"
$env:AWS_ACCESS_KEY_ID     = Read-Host "Access key"
$env:AWS_SECRET_ACCESS_KEY = Read-Host "Secret key"
uvicorn main:app --reload --port 8000
```

| Változó | AWS S3 | T Cloud Public OBS | Azure Blob |
| --- | --- | --- | --- |
| `STORAGE_BACKEND` | `s3` | `s3` | `azure` |
| `PROVIDER_NAME` | `aws` | `otc` | – |
| `S3_BUCKET` | bucket neve | bucket neve | – |
| `S3_REGION` | `eu-central-1` | `eu-de` | – |
| `S3_ENDPOINT_URL` | – | `https://obs.eu-de.otc.t-systems.com` | – |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | app-kulcs | app-kulcs | – |
| `AZURE_STORAGE_CONNECTION_STRING` | – | – | a tárfiók kapcsolati karakterlánca |
| `AZURE_CONTAINER` | – | – | `objstore` |

OBS esetén ezen felül:
`$env:AWS_REQUEST_CHECKSUM_CALCULATION = "when_required"` és
`$env:AWS_RESPONSE_CHECKSUM_VALIDATION = "when_required"`.

A kulcsokat ne írd fájlba, és ne töltsd fel a repóba (a `.gitignore` az `.env*`,
`*.tfvars`, `*.tfstate` és `*.kubeconfig` fájlokat kiszűri).

### b) Kompatibilitási tesztsor

Ugyanazokkal a környezeti változókkal, az `app` mappából:

```powershell
python compat.py --out ..\results
```

A kimenet a `results/` mappába kerül (`<szolgáltató>-<időbélyeg>.json` és `.csv`).
Tesztenkénti eredmény: `ok`, `eltéréssel` (működik, de másképp viselkedik) vagy `fail`.

### c) Telepítés Kubernetesre (EKS, AKS, CCE)

Az infrastruktúra létrehozása OpenTofuval, majd az alkalmazás telepítése Helmmel,
szolgáltatónként egy values-fájllal. A lépések részletesen: [infra/README.md](infra/README.md).
Röviden, például AWS-en:

```powershell
cd infra\aws
tofu init
tofu apply -var enable_cluster=true
helm install objstore ..\..\helm\objstore-app -f ..\..\helm\objstore-app\values-aws.yaml `
  --set storage.s3.bucket=$(tofu output -raw bucket) --set image.tag=<commit>
```

A `helm install` után a tesztsor Kubernetes Jobként automatikusan lefut.

### d) Adatmigráció

AWS S3 → OBS és OBS → Azure Blob irányban, rclone-nal: [migration/README.md](migration/README.md).

## 3. Mi honnan érhető el

| Mit | Helyi futtatásnál | Kubernetesen (`kubectl port-forward svc/objstore-api 8080:80` után) |
| --- | --- | --- |
| Swagger-felület (az API kipróbálása) | http://localhost:8000/docs | http://localhost:8080/docs |
| Az aktív szolgáltató | http://localhost:8000/provider | http://localhost:8080/provider |
| Állapotellenőrzés | http://localhost:8000/healthz | http://localhost:8080/healthz |
| Prometheus-metrikák | http://localhost:8000/metrics | http://localhost:8080/metrics |

Az API végpontjai:

| Metódus | Végpont | Funkció |
| --- | --- | --- |
| `GET` | `/files?prefix=` | Fájlok listázása mappánként |
| `POST` | `/files` | Feltöltés (mappa és szerző metaadattal) |
| `GET` | `/files/{key}/info` | Metaadatok |
| `GET` | `/files/{key}/download` | Letöltés időkorlátos linkkel (5 perc) |
| `GET` | `/files/{key}/versions` | Korábbi verziók |
| `POST` | `/files/{key}/copy?dst=` | Másolás |
| `DELETE` | `/files/{key}` | Törlés |
| `POST` | `/compat/run` | A kompatibilitási tesztsor futtatása az aktív szolgáltatón |

Az image a GitHub Container Registryben van: `ghcr.io/csalesz-dropskin/objstore-app`.

## 4. Belépés, tesztfelhasználó

Az alkalmazásban nincs felhasználókezelés és bejelentkezés: a dolgozat a tárolók
hordozhatóságát vizsgálja, nem a jogosultságkezelést. Az API a `/docs` felületről
bejelentkezés nélkül kipróbálható. Ezért előre létrehozott felhasználónév–jelszó pár sincs.

A tárolóhoz való hozzáférést a szolgáltatónkénti, legkisebb jogú hozzáférési kulcs
adja, amelyet az alkalmazás környezeti változóból vagy Kubernetes Secretből olvas.
Kulcsot a repó nem tartalmaz: a kipróbáláshoz a saját fiókban, az `infra/` modulokkal
kell létrehozni.

Gyors kipróbálás a `/docs` felületen:

1. `GET /provider`: megmutatja, melyik szolgáltató aktív.
2. `POST /files`: tölts fel egy fájlt, például `folder=teszt`, `author=en` értékkel.
3. `GET /files?prefix=teszt/`: a fájl megjelenik a listában.
4. `GET /files/teszt/<fájlnév>/download`: letöltés időkorlátos linken.
5. `POST /compat/run`: a teljes tesztsor lefut, az eredmény JSON-ban jön vissza.
