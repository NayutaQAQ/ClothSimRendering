# Run with PowerShell 7. No engine source or machine settings are modified.
[CmdletBinding()]
param(
    [ValidateSet("Play", "BuildAssets", "Capture", "Benchmark")]
    [string] $Mode = "Play",
    [string] $Engine = "D:/UE/UE_5.8",
    [string] $Output,
    [int[]] $Height = @(1080,1440,2160),
    [int] $Repeats = 2,
    [double] $Seconds = 8,
    [double] $Warmup = 5,
    [switch] $Reimport
)
$ErrorActionPreference = "Stop"
$root = (Resolve-Path -LiteralPath "$PSScriptRoot/..").Path
$project = Join-Path $root "ClothLab.uproject"
$ue = Join-Path $Engine "Engine/Binaries/Win64/UnrealEditor-Cmd.exe"
$scene = "/Game/Studio/L_Studio"
if (!$Output) { $Output = Join-Path $root ("Saved/ClothLab/" + (Get-Date -Format "yyyyMMdd-HHmmss")) }
$Output = [System.IO.Path]::GetFullPath($Output)
if ($Mode -eq "Play") {
    $editor = Join-Path $Engine "Engine/Binaries/Win64/UnrealEditor.exe"
    Start-Process -FilePath $editor -ArgumentList @("`"$project`"", $scene, "-game", "-d3d12", "-windowed", "-ResX=1536", "-ResY=864", "-ForceRes", "-nosplash")
    return
}
if ($Mode -eq "BuildAssets") {
    python "$PSScriptRoot/prepare_model.py"
    if ($LASTEXITCODE -ne 0) { throw "Model preparation failed ($LASTEXITCODE)" }
    $assetFlags = @("-run=pythonscript","-script=$root/Content/Python/build_studio.py","-nullrhi",
        "-unattended","-nop4","-nosplash","-stdout","-FullStdOutLogOutput")
    if ($Reimport) { $assetFlags += "-ClothReimport" }
    & $ue $project @assetFlags
    if ($LASTEXITCODE -ne 0) { throw "UE asset authoring failed ($LASTEXITCODE)" }
    return
}

foreach ($h in $Height) {
    if ($h -le 0 -or $h % 9 -ne 0) { throw "Use a positive multiple of nine for 16:9 (got $h)" }
    $w = [int] ($h / 9 * 16)
    $folder = Join-Path $Output "${h}p"
    New-Item -ItemType Directory -Path $folder -Force | Out-Null
    $argsList = @($project,$scene,"-game","-d3d12","-RenderOffscreen","-windowed",
        "-ResX=$w","-ResY=$h","-ForceRes","-unattended","-nosplash","-NoSound","-NoVSync",
        "-stdout","-FullStdOutLogOutput","-ExecCmds=r.ScreenPercentage 100",
        "-ClothOut=$folder","-ClothWarmup=$Warmup")
    if ($Mode -eq "Benchmark") {
        $argsList += @("-ClothBench","-ClothRepeats=$Repeats","-ClothSeconds=$Seconds")
    } else {
        $argsList += @("-ClothCapture","-ClothFullCapture")
    }
    Write-Host "UE $Mode ${w}x$h -> $folder"
    & $ue @argsList *> (Join-Path $folder "ue.log")
    if ($LASTEXITCODE -ne 0) { throw "UE exited $LASTEXITCODE. See $folder/ue.log" }
    $size = Select-String -Path "$folder/ue.log" -SimpleMatch "CLOTHLAB viewport ${w}x$h; screen percentage 100.0"
    $complete = Select-String -Path "$folder/ue.log" -SimpleMatch "CLOTHLAB COMPLETE:"
    if (!$size -or !$complete) { throw "Missing viewport or completion confirmation in $folder/ue.log" }
    if ($Mode -eq "Benchmark" -and !(Test-Path "$folder/frames.csv")) { throw "Missing frame data" }
    if ($Mode -eq "Capture" -and @(Get-ChildItem -LiteralPath $folder -Filter "*.png").Count -ne 10) {
        throw "Expected 10 rendered images in $folder"
    }
}
if ($Mode -eq "Benchmark") {
    python "$PSScriptRoot/summarize.py" $Output
    if ($LASTEXITCODE -ne 0) { throw "Performance summary failed ($LASTEXITCODE)" }
}
