param([ValidateSet('start','stop','status','export','report')][string]$Action='status',[string]$Destination='')
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$py=(Get-Command python.exe).Source
switch ($Action) {
 'start' {
   $settings=Get-Content -Raw settings.json | ConvertFrom-Json
   if ($settings.until -lt [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()) { throw 'The temporary collection interval has expired.' }
   Start-Process -FilePath $py -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -ArgumentList '-B','recorder.py','run' -RedirectStandardError "errors-$([DateTime]::UtcNow.Ticks).log" -PassThru | Select-Object Id
 }
 'export' {
   $archive=(Get-Content -Raw settings.json | ConvertFrom-Json).archive
   if (!$archive) { $archive=$PSScriptRoot }
   if (!$Destination) { $Destination=Join-Path (Split-Path -Parent $archive) "Evidence-$([DateTime]::Now.ToString('yyyyMMdd-HHmmss')).zip" }
   if ([IO.Path]::GetFullPath($Destination).StartsWith($PSScriptRoot + [IO.Path]::DirectorySeparatorChar)) { throw 'Choose a destination outside the recorder.' }
   $Destination=[IO.Path]::GetFullPath($Destination)
   $usage=(Get-Content status.json -Raw | ConvertFrom-Json).used
   $drive=[IO.DriveInfo]::new([IO.Path]::GetPathRoot([IO.Path]::GetFullPath($Destination)))
   if ($drive.AvailableFreeSpace -lt $usage+13GB) { throw 'Insufficient free space for a private export. Choose another drive.' }
   & $py -B recorder.py export $Destination
   if ($LASTEXITCODE) { throw 'Export failed. The partial archive must not be used.' }
   Write-Output $Destination
 }
 'stop' { & $py -B recorder.py stop }
 'report' { & $py -B recorder.py report }
 'status' { & $py -B recorder.py status }
}