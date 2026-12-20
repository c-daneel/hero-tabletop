$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$ModelsDir = Join-Path $ProjectRoot "public\models"
$MobileDir = Join-Path $ProjectRoot "blender\mobile_meshes"
$BlenderExe = "D:\blender\blender-5.2.1-windows-x64\blender.exe"

if (-not (Test-Path $BlenderExe)) {
    throw "Blender not found at $BlenderExe"
}

$env:BLENDER_USER_RESOURCES = "D:\blender\blender-5.2.1-windows-x64\portable"
$env:TEMP = "D:\blender\temp"
$env:TMP = "D:\blender\temp"
$env:APPDATA = "D:\blender\user-roaming"
$env:LOCALAPPDATA = "D:\blender\local-cache"

$ExtraArgs = @($args)
$ScriptPath = Join-Path $ProjectRoot "blender\build_all_sculpts.py"

& $BlenderExe --background --python $ScriptPath -- $ModelsDir $MobileDir @ExtraArgs
