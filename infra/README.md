# Infrastruktúra és Kubernetes-telepítés

Szolgáltatónként egy OpenTofu/Terraform modul:

| Mappa | Tárolás | Kubernetes (`enable_cluster = true`) |
| --- | --- | --- |
| `aws/` | S3 bucket, verziókezelés, lifecycle, IAM felhasználó + kulcs | EKS, 1 node, publikus alhálók (NAT gateway nélkül) |
| `azure/` | Storage account, `objstore` konténer, verziókezelés, lifecycle | AKS (Free tier), 1 node |
| `otc/` | később | később |

A fürt alapból **ki van kapcsolva**: a tárolás olcsó és maradhat, a fürtöt csak mérés idejére
kapcsold be, utána vedd vissza (`enable_cluster=false`).

## Előfeltételek (Windows, PowerShell)

```powershell
winget install OpenTofu.Tofu
winget install Amazon.AWSCLI
winget install Microsoft.AzureCLI
winget install Kubernetes.kubectl
winget install Helm.Helm
```

Telepítés után nyiss új PowerShell-ablakot.

Az image a `ghcr.io/csalesz-dropskin/objstore-app` címen van. A fürtök csak akkor tudják
letölteni, ha a csomag **publikus** (GitHub → Packages → objstore-app → Package settings →
Change visibility → Public). Titok nincs benne.

Az image-címke legyen annak a commitnak a teljes azonosítója, amivel mérsz:

```powershell
git rev-parse HEAD
```

## AWS (EKS)

A Terraformot a saját, adminisztrátori IAM-felhasználóddal futtasd, **ne** az alkalmazás kulcsával:

```powershell
aws configure
cd infra\aws
tofu init
tofu apply -var enable_cluster=true
```

Az EKS létrehozása kb. 15 perc. Utána:

```powershell
aws eks update-kubeconfig --region eu-central-1 --name objstore-portability-eks
kubectl get nodes

kubectl create secret generic storage-credentials `
  --from-literal=AWS_ACCESS_KEY_ID=$(tofu output -raw access_key_id) `
  --from-literal=AWS_SECRET_ACCESS_KEY=$(tofu output -raw secret_access_key)

helm install objstore ..\..\helm\objstore-app `
  -f ..\..\helm\objstore-app\values-aws.yaml `
  --set storage.s3.bucket=$(tofu output -raw bucket) `
  --set image.tag=<commit>
```

## Azure (AKS)

```powershell
az login
az account show --query id -o tsv
cd infra\azure
copy terraform.tfvars.example terraform.tfvars
```

A `terraform.tfvars` fájlba írd be az előfizetés azonosítóját (ez a fájl nem kerül fel a GitHubra), majd:

```powershell
tofu init
tofu apply -var enable_cluster=true
az aks get-credentials --resource-group rg-objstore-portability --name objstore-portability-aks
kubectl get nodes

kubectl create secret generic storage-credentials `
  --from-literal=AZURE_STORAGE_CONNECTION_STRING="$(tofu output -raw connection_string)"

helm install objstore ..\..\helm\objstore-app `
  -f ..\..\helm\objstore-app\values-azure.yaml `
  --set image.tag=<commit>
```

Az Azure for Students előfizetés csak néhány régiót enged (spaincentral, austriaeast,
italynorth, francecentral, swedencentral). Ha a node VM-mérete kvóta miatt nem indul,
próbáld a hibaüzenetben felsorolt méretek egyikével, például: `-var node_vm_size=Standard_B2as_v2`.

## Eredmény és kipróbálás (mindkét fürtön ugyanígy)

A `helm install` után a kompatibilitási tesztsor Kubernetes Jobként lefut:

```powershell
kubectl wait --for=condition=complete job/objstore-compat --timeout=300s
kubectl logs job/objstore-compat | Out-File -Encoding utf8 ..\..\results\aws-eks-<datum>.json
```

A webes felület (`/docs`) a gépedről:

```powershell
kubectl port-forward svc/objstore-api 8080:80
```

majd a böngészőben: http://localhost:8080/docs

## Lebontás

```powershell
helm uninstall objstore
tofu apply -var enable_cluster=false
```

Ez a fürtöt törli, a tárolót megtartja. Mindent törölni: `tofu destroy`.

A `terraform.tfstate` fájl tartalmazza a kulcsokat is: a `.gitignore` kiszűri, ne töltsd fel sehova.
