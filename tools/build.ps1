# Build the portable Windows application from the project root.
param([string]$Python = "python", [string]$OutputDir = ".")
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
New-Item -ItemType Directory -Path '.work' -Force | Out-Null

function New-RepoLensIcon {
    param([string]$OutputPath)
    Add-Type -AssemblyName System.Drawing
    $images = @()
    $sizes = 16, 24, 32, 48, 64, 128, 256
    foreach ($side in $sizes) {
        $bitmap = [System.Drawing.Bitmap]::new($side, $side)
        $gfx = [System.Drawing.Graphics]::FromImage($bitmap)
        $gfx.SmoothingMode = 'AntiAlias'
        $gfx.ScaleTransform($side/40, $side/40)
        $blue = [System.Drawing.ColorTranslator]::FromHtml('#2667F6')
        $pen = [System.Drawing.Pen]::new($blue, 6.5)
        $pen.StartCap = 'Round'
        $pen.EndCap = 'Round'
        $gfx.DrawLine($pen, 26, 26, 36, 36)
        $gfx.FillEllipse([System.Drawing.Brushes]::White, 3, 3, 28, 28)
        $pen.Width = 4.7
        $gfx.DrawEllipse($pen, 3, 3, 28, 28)
        $pen.Width = 3.7
        $gfx.DrawLine($pen, 11, 21, 11, 16)
        $gfx.DrawLine($pen, 17, 21, 17, 11)
        $gfx.DrawLine($pen, 23, 21, 23, 13)
        $stream = [System.IO.MemoryStream]::new()
        $bitmap.Save($stream, [System.Drawing.Imaging.ImageFormat]::Png)
        $images += ,$stream.ToArray()
        $stream.Dispose()
        $pen.Dispose()
        $gfx.Dispose()
        $bitmap.Dispose()
    }
    $writer = [System.IO.BinaryWriter]::new([System.IO.File]::Create($OutputPath))
    try {
        $writer.Write([uint16]0)
        $writer.Write([uint16]1)
        $writer.Write([uint16]$images.Length)
        $offset = 6 + $images.Length * 16
        for ($i = 0; $i -lt $sizes.Length; $i++) {
            $n = [byte]($sizes[$i] % 256)
            $writer.Write($n)
            $writer.Write($n)
            $writer.Write([uint16]0)
            $writer.Write([uint16]1)
            $writer.Write([uint16]32)
            $writer.Write([int32]$images[$i].Length)
            $writer.Write([int32]$offset)
            $offset += $images[$i].Length
        }
        foreach ($bytes in $images) {
            $writer.Write([byte[]]$bytes)
        }
    } finally {
        $writer.Dispose()
    }
}

New-RepoLensIcon -OutputPath (Join-Path (Get-Location).Path '.work\logo.ico')
& $Python -m PyInstaller --noconfirm --onefile --windowed --noupx --log-level WARN `
  --name "GitHub 项目分析与对比" --icon "$((Get-Location).Path)\.work\logo.ico" --distpath $OutputDir --workpath .work/pack `
  --specpath .work --add-data "$((Get-Location).Path)\src\static:static" `
  --add-data "$((Get-Location).Path)\src\examples:examples" src/app.py
if ($LASTEXITCODE -ne 0) {throw 'PyInstaller failed'}
Get-Item -LiteralPath (Join-Path $OutputDir 'GitHub 项目分析与对比.exe') | Select-Object -Property Name, Length, LastWriteTime
