param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("env", "aws-to-obs", "aws-to-obs-versions", "obs-to-azure", "obs-to-azure-nometa")]
    [string]$Step
)

$ErrorActionPreference = "Stop"
$Results = Join-Path $PSScriptRoot "..\results"

function Need([string]$Name, [string]$Prompt, [switch]$Secret) {
    if (-not [Environment]::GetEnvironmentVariable($Name, "Process")) {
        if ($Secret) {
            $s = Read-Host $Prompt -AsSecureString
            $v = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))
        } else {
            $v = Read-Host $Prompt
        }
        [Environment]::SetEnvironmentVariable($Name, $v, "Process")
    }
}

Need AWS_MIG_BUCKET     "AWS bucket"
Need AWS_MIG_ACCESS_KEY "AWS access key"
Need AWS_MIG_SECRET_KEY "AWS secret key" -Secret
Need OBS_MIG_BUCKET     "OBS bucket"
Need OBS_MIG_ACCESS_KEY "OBS access key"
Need OBS_MIG_SECRET_KEY "OBS secret key" -Secret
Need AZ_MIG_ACCOUNT     "Azure storage account"
Need AZ_MIG_KEY         "Azure account key" -Secret
if (-not $env:AZ_MIG_CONTAINER) { $env:AZ_MIG_CONTAINER = "objstore" }

$env:RCLONE_CONFIG_AWS_TYPE = "s3"
$env:RCLONE_CONFIG_AWS_PROVIDER = "AWS"
$env:RCLONE_CONFIG_AWS_REGION = "eu-central-1"
$env:RCLONE_CONFIG_AWS_ACCESS_KEY_ID = $env:AWS_MIG_ACCESS_KEY
$env:RCLONE_CONFIG_AWS_SECRET_ACCESS_KEY = $env:AWS_MIG_SECRET_KEY

$env:RCLONE_CONFIG_OBS_TYPE = "s3"
$env:RCLONE_CONFIG_OBS_PROVIDER = "Other"
$env:RCLONE_CONFIG_OBS_ENDPOINT = "https://obs.eu-de.otc.t-systems.com"
$env:RCLONE_CONFIG_OBS_REGION = "eu-de"
$env:RCLONE_CONFIG_OBS_FORCE_PATH_STYLE = "false"
$env:RCLONE_CONFIG_OBS_ACCESS_KEY_ID = $env:OBS_MIG_ACCESS_KEY
$env:RCLONE_CONFIG_OBS_SECRET_ACCESS_KEY = $env:OBS_MIG_SECRET_KEY
$env:RCLONE_CONFIG_OBS_NO_CHECK_BUCKET = "true"

$env:RCLONE_CONFIG_AZ_TYPE = "azureblob"
$env:RCLONE_CONFIG_AZ_ACCOUNT = $env:AZ_MIG_ACCOUNT
$env:RCLONE_CONFIG_AZ_KEY = $env:AZ_MIG_KEY
$env:RCLONE_CONFIG_AZ_NO_CHECK_CONTAINER = "true"

if ($Step -eq "env") {
    rclone lsd "aws:$env:AWS_MIG_BUCKET"
    rclone lsd "obs:$env:OBS_MIG_BUCKET"
    rclone lsd "az:$env:AZ_MIG_CONTAINER"
    return
}

switch ($Step) {
    "aws-to-obs"          { $src = "aws:$env:AWS_MIG_BUCKET/migration"; $dst = "obs:$env:OBS_MIG_BUCKET/migration"; $extra = @() }
    "aws-to-obs-versions" { $src = "aws:$env:AWS_MIG_BUCKET/migration"; $dst = "obs:$env:OBS_MIG_BUCKET/migration-versions"; $extra = @("--s3-versions") }
    "obs-to-azure"        { $src = "obs:$env:OBS_MIG_BUCKET/migration"; $dst = "az:$env:AZ_MIG_CONTAINER/migration"; $extra = @() }
    "obs-to-azure-nometa" { $src = "obs:$env:OBS_MIG_BUCKET/migration"; $dst = "az:$env:AZ_MIG_CONTAINER/migration-nometa"; $extra = @() }
}

$log = Join-Path $Results "migration-$Step.log"
$sw = [Diagnostics.Stopwatch]::StartNew()
$meta = @("--metadata")
if ($Step -eq "obs-to-azure-nometa") { $meta = @() }
rclone copy $src $dst @meta --stats 10s --stats-one-line -v --log-file $log @extra
$sw.Stop()
"copy finished in {0:N1} s" -f $sw.Elapsed.TotalSeconds | Tee-Object -FilePath $log -Append
if ($Step -ne "aws-to-obs-versions") {
    rclone check $src $dst --one-way --log-file $log
    "check exit code: $LASTEXITCODE" | Tee-Object -FilePath $log -Append
}
