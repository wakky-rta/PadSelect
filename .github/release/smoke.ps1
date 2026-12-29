# SPDX-License-Identifier: GPL-2.0-only
# Run the packaged GUI on a Windows runner. No firmware, USB device or server is used.
param([Parameter(Mandatory)][string]$ZipPath)

$ErrorActionPreference = 'Stop'
$work = Join-Path ([IO.Path]::GetTempPath()) ("padselect-" + [guid]::NewGuid())
$process = $null
try {
    Expand-Archive -LiteralPath $ZipPath -DestinationPath $work
    $app = Join-Path $work 'SD2SNES-Plus31-PadSelect-v0.1.2-win64'
    $exe = Join-Path $app 'Plus31-PadSelect.exe'
    foreach ($file in 'Read-PadSelect.ps1', 'README.md', 'patch.py', 'delta.json', 'compat.json', 'SHA256SUMS.txt') {
        if (!(Test-Path -LiteralPath (Join-Path $app $file) -PathType Leaf)) {
            throw "Missing release file: $file"
        }
    }
    if ((Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash -ne
        '12939d2bae52939da5a7e4ceb626a6d5d88da0aecda38698ea9e4ca8a56f61fe') {
        throw 'Unexpected PadSelect executable hash'
    }

    # Parse the reader without running it or attempting a connection.
    $tokens = $null
    $errors = $null
    [void][System.Management.Automation.Language.Parser]::ParseFile(
        (Join-Path $app 'Read-PadSelect.ps1'), [ref]$tokens, [ref]$errors)
    if ($errors.Count) { throw ($errors -join [Environment]::NewLine) }
    Write-Output 'PASS: package contents, executable SHA-256 and diagnostic script syntax'

    if (!$IsWindows) { throw 'The GUI smoke test requires PowerShell 7 on Windows' }
    $info = [Diagnostics.FileVersionInfo]::GetVersionInfo($exe)
    $version = $info.FileMajorPart, $info.FileMinorPart, $info.FileBuildPart, $info.FilePrivatePart -join '.'
    if ($version -ne '0.1.2.0') { throw "Unexpected file version: $version" }

    $title = 'PadSelect パッチャー v0.1.2  |  SD2SNES+ Mk.III'
    $process = Start-Process -FilePath $exe -WorkingDirectory $app -PassThru
    $timer = [Diagnostics.Stopwatch]::StartNew()
    do {
        Start-Sleep -Milliseconds 250
        $process.Refresh()
        if ($process.HasExited) { throw "Startup failed with exit code $($process.ExitCode)" }
        if ($timer.Elapsed.TotalSeconds -gt 30) {
            throw "Expected a responsive PadSelect window, got '$($process.MainWindowTitle)'"
        }
    } until ($process.MainWindowHandle -ne [IntPtr]::Zero -and
             $process.MainWindowTitle -ceq $title -and $process.Responding)

    Write-Output "Responsive window: $($process.MainWindowTitle)"
    if (!$process.CloseMainWindow()) { throw 'The main window rejected the close request' }
    if (!$process.WaitForExit(15000) -or $process.ExitCode -ne 0) { throw 'Unclean exit' }
    Write-Output 'PASS: Windows x64 version, startup, responsive main window and clean shutdown'
} finally {
    if ($null -ne $process) {
        if (!$process.HasExited) {
            $process.Kill()
            [void]$process.WaitForExit(5000)
        }
        $process.Dispose()
    }
    if (Test-Path -LiteralPath $work) { Remove-Item -LiteralPath $work -Recurse -Force }
}
