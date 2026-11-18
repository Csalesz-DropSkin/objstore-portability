# Infrastruktúra és Kubernetes-telepítés

Szolgáltatónként egy OpenTofu/Terraform modul:

| Mappa | Tárolás | Kubernetes (`enable_cluster = true`) |
| --- | --- | --- |
| `aws/` | S3 bucket, verziókezelés, lifecycle, IAM felhasználó + kulcs | EKS, 1 node, publikus alhálók (NAT gateway nélkül) |
| `azure/` | Storage account, `objstore` konténer, verziókezelés, lifecycle | AKS (Free tier), 1 node |
| `otc/` | OBS bucket, verziókezelés, lifecycle, kötelező tagek | CCE, 1 node; saját VPC, EIP a fürt API-ján (IP-re szűkítve) és a node-on |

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

A T Cloud Public-hoz nem kell külön parancssori eszköz, a kubeconfigot az OpenTofu adja.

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

## T Cloud Public (CCE)

A céges tenant szabályai miatt minden erőforrásra kötelező a négy tag (`Owner`, `Purpose`,
`System`, `ExpireDate`). A modul ezeket a `tags` változóból minden taggelhető erőforrásra
ráteszi; tagek nélkül a `tofu plan` hibát ad.

Egyszeri előfeltétel: a CCE-t a konzolon engedélyezni kell (Cloud Container Engine megnyitása,
majd az első belépéskor kért jogosultság-megadás), különben a fürt létrehozása hibát ad.

A hozzáférési adatokat környezeti változóként add meg, ne fájlban:

```powershell
$env:OS_DOMAIN_NAME  = "<tenant / domain neve>"
$env:OS_PROJECT_NAME = "eu-de"
$env:OS_ACCESS_KEY   = Read-Host "Access key"
$env:OS_SECRET_KEY   = Read-Host "Secret key"
```

```powershell
cd infra\otc
copy terraform.tfvars.example terraform.tfvars
```

A `terraform.tfvars` fájlban ellenőrizd a tageket (az `ExpireDate` legyen a mérés vége vagy a
beadási határidő). A fürt API-ját csak a saját publikus IP-címed érheti el:

```powershell
$myip = (Invoke-RestMethod https://api.ipify.org) + "/32"
tofu init
tofu apply -var enable_cluster=true -var admin_cidr=$myip
```

A CCE-fürt és a node létrehozása kb. 10–15 perc. Utána:

```powershell
tofu output -raw kubeconfig | Out-File -Encoding ascii otc.kubeconfig
$env:KUBECONFIG = "$PWD\otc.kubeconfig"
kubectl config get-contexts
kubectl config use-context external
kubectl get nodes
```

Az `otc.kubeconfig` fájlt a `.gitignore` kiszűri. A fürtöt a konzolon a CCE alatt is
érdemes megnézni: a CCE-fürtre a provider nem tud tageket tenni, ezért a négy tag a fürt
leírásába kerül, és ha a konzol engedi, a fürt adatlapján is add hozzá őket. A node
security groupjában (VPC → Security Groups, `…-cce-node-…`) ellenőrizd, hogy nincs-e
`0.0.0.0/0` forrású bejövő szabály (például SSH); ha van, a mérés idejére töröld.

Az alkalmazás kulcsa legyen egy legkisebb jogú OBS-hozzáférés (ne az adminisztrátori kulcs):

```powershell
$ak = Read-Host "App access key"
$sk = Read-Host "App secret key"
kubectl create secret generic storage-credentials `
  --from-literal=AWS_ACCESS_KEY_ID=$ak `
  --from-literal=AWS_SECRET_ACCESS_KEY=$sk

helm install objstore ..\..\helm\objstore-app `
  -f ..\..\helm\objstore-app\values-otc.yaml `
  --set storage.s3.bucket=$(tofu output -raw bucket) `
  --set image.tag=<commit>
```

A `values-otc.yaml` bekapcsolja a `checksumWhenRequired` beállítást: a boto3 újabb
verzióinak alapértelmezett ellenőrzőösszegeit az OBS nem fogadja el
(`XAmzContentSHA256Mismatch`), ezért a chart ilyenkor a két `AWS_*_CHECKSUM_*` változót
`when_required` értékre állítja.

## Eredmény és kipróbálás (mindhárom fürtön ugyanígy)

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

A T Cloud Public-nál a `-var enable_cluster=false` a VPC-t, a két EIP-t, a kulcspárt és a
node-ot is törli; a tagelt OBS-bucket marad. A lebontás után a konzolon ellenőrizd, hogy
nem maradt-e EIP vagy EVS-kötet.

A `terraform.tfstate` fájl tartalmazza a kulcsokat is: a `.gitignore` kiszűri, ne töltsd fel sehova.
