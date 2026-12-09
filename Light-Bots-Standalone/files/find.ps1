# Light Bots Standalone: finds RL Career Hub's Python and prints the path to python.exe.
# Read-only: it only looks, it changes nothing.
$ErrorActionPreference = 'SilentlyContinue'
$c = New-Object System.Collections.Generic.List[string]
function Add($p) { if ($p) { $c.Add([string]$p) } }

# 1. Default install folder, and the Addon Manager copy in the real Documents folder (wherever it is)
Add "$env:LOCALAPPDATA\Programs\RL Career Hub"
Add "$env:LOCALAPPDATA\Programs\rl-career-hub"
$docs = [Environment]::GetFolderPath('MyDocuments')
if ($docs) { Add "$docs\RLC Hub Addon Manager\RL Career Hub" }

# 2. Where Windows says it is installed (Apps list)
foreach ($k in 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
               'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
               'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*') {
  Get-ItemProperty $k | Where-Object { $_.DisplayName -like '*Career Hub*' } | ForEach-Object {
    Add $_.InstallLocation
    if ($_.DisplayIcon) { Add (Split-Path (($_.DisplayIcon -replace '"', '') -replace ',\d+$', '')) }
  }
}

# 3. The game, if it is open right now
Get-Process | Where-Object { $_.Path -and $_.Path -match 'career' } | ForEach-Object { Add (Split-Path $_.Path) }

# 4. Shortcuts on the desktop and in the Start menu
$sh = New-Object -ComObject WScript.Shell
foreach ($dir in [Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'),
                 [Environment]::GetFolderPath('CommonDesktopDirectory'), [Environment]::GetFolderPath('CommonPrograms')) {
  if ($dir -and (Test-Path -LiteralPath $dir)) {
    Get-ChildItem -LiteralPath $dir -Recurse -Filter *.lnk | Where-Object { $_.Name -like '*Career Hub*' } | ForEach-Object {
      $t = $sh.CreateShortcut($_.FullName).TargetPath
      if ($t) { Add (Split-Path $t) }
    }
  }
}

# 5. Program Files and the top of every drive
foreach ($d in $env:ProgramFiles, ${env:ProgramFiles(x86)}) { if ($d) { Add "$d\RL Career Hub" } }
Get-PSDrive -PSProvider FileSystem | ForEach-Object {
  Add "$($_.Root)RL Career Hub"
  Add "$($_.Root)Games\RL Career Hub"
  Add "$($_.Root)Program Files\RL Career Hub"
}

foreach ($p in $c) {
  foreach ($py in (Join-Path $p 'resources\python\python.exe'), (Join-Path $p 'python\python.exe'), (Join-Path $p 'python.exe')) {
    if (Test-Path -LiteralPath $py) { $py; exit 0 }
  }
}
exit 1
