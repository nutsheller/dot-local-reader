param(
 [Parameter(Mandatory=$true)][ValidatePattern('^[a-p]{32}$')][string]$ExtensionId,
 [Parameter(Mandatory=$true)][string]$WslDistro,
 [Parameter(Mandatory=$true)][ValidatePattern('^/')][string]$WslPython,
 [Parameter(Mandatory=$true)][ValidatePattern('^/')][string]$ModelPath,
 [Parameter(Mandatory=$true)][string]$ReferenceWav
)
$ErrorActionPreference='Stop'
$hostDir=Join-Path $PSScriptRoot 'host'
$ref=(Resolve-Path -LiteralPath $ReferenceWav).Path
if (-not (Test-Path -LiteralPath $ref -PathType Leaf) -or [IO.Path]::GetExtension($ref) -ine '.wav') { throw 'ReferenceWav must be an existing WAV file.' }
$py=(& py -3 -c 'import sys;print(sys.executable)' | Select-Object -First 1).Trim()
if (-not (Test-Path -LiteralPath $py -PathType Leaf)) { throw 'Install Windows Python with the py launcher.' }
$csc=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (-not (Test-Path -LiteralPath $csc)) { throw '.NET Framework C# compiler not found.' }
$exe=Join-Path $hostDir 'DotLocalReader.exe'
& $csc /nologo /target:exe "/out:$exe" (Join-Path $hostDir 'Host.cs')
if ($LASTEXITCODE -ne 0) { throw 'Could not build the local host.' }
$origin="chrome-extension://$ExtensionId/"
$utf8=[Text.UTF8Encoding]::new($false)
[IO.File]::WriteAllText((Join-Path $hostDir 'windows-python.txt'),$py,$utf8)
[IO.File]::WriteAllText((Join-Path $hostDir 'extension-origin.txt'),$origin,$utf8)
$config=@{distro=$WslDistro;wsl_python=$WslPython;model=$ModelPath;reference=$ref}|ConvertTo-Json
[IO.File]::WriteAllText((Join-Path $hostDir 'local-config.json'),$config,$utf8)
$name='local.dotreader.preview'
$manifestPath=Join-Path $hostDir 'native-host.json'
$manifest=@{name=$name;description='Dot Local Reader preview';type='stdio';path=$exe;allowed_origins=@($origin)}|ConvertTo-Json
[IO.File]::WriteAllText($manifestPath,$manifest,$utf8)
$key="HKCU:\Software\Microsoft\Edge\NativeMessagingHosts\$name"
New-Item -Path $key -Force | Out-Null
Set-Item -Path $key -Value $manifestPath
Write-Output 'Registered for this Windows account and extension ID.'
