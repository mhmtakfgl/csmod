param([string]$Python = "$PSScriptRoot\.venv\Scripts\python.exe")
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force build | Out-Null
$Version = & $Python -c "import tomllib;print(tomllib.load(open('pyproject.toml','rb'))['project']['version'])"
if ($LASTEXITCODE -or $Version -notmatch '^[0-9]+[.][0-9]+[.][0-9]+$') {throw 'Invalid project version'}
& $Python -m PyInstaller --clean --noconfirm --onefile --windowed --icon "$PSScriptRoot\src\csmod\assets\csmod.ico" --add-data "$PSScriptRoot\src\csmod\assets\arena.png;csmod/assets" --add-data "$PSScriptRoot\src\csmod\assets\csmod-logo.png;csmod/assets" --add-data "$PSScriptRoot\src\csmod\assets\csmod.ico;csmod/assets" --paths src --specpath build --distpath "dist/$Version" --name CSMod src/csmod/app.py
exit $LASTEXITCODE


