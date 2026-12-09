# Light Bots Standalone: runs the .bat again as administrator (Windows asks the user first).
try {
  $dir = '"' + $env:PYDIR + '"'
  Start-Process -FilePath $env:LB_BAT -ArgumentList @($dir, '--elevated') -Verb RunAs -ErrorAction Stop
  exit 0
} catch { exit 1 }
