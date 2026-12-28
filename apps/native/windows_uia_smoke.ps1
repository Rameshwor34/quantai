# Windows-only native accessibility route test, no browser debugging transport.
# Uses only the CI-owned compiled preview, its window and synthetic controls.
[CmdletBinding()]
param(
    [string] $Exe,
    [string] $Out,
    [switch] $SelfTest
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

if ($env:GITHUB_ACTIONS -ne 'true' -or $env:CI -ne 'true' -or $env:RUNNER_OS -ne 'Windows') {
    throw 'UI Automation smoke is restricted to a hosted Windows CI runner.'
}
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, WindowsBase, System.Drawing, System.Windows.Forms
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class QuantAIWindow {
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
    [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X, Y; }
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint pid);
    [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr hWnd, out RECT rect);
    [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr hWnd, ref POINT point);
    [DllImport("user32.dll")] public static extern IntPtr SetThreadDpiAwarenessContext(IntPtr context);
    [DllImport("user32.dll")] public static extern IntPtr WindowFromPoint(POINT point);
    [DllImport("user32.dll")] public static extern IntPtr GetAncestor(IntPtr hWnd, uint flags);
}
'@

function Assert-QA([bool] $Condition, [string] $Label) {
    if (-not $Condition) { throw $Label }
}
function Normalize-Label([string] $Value) {
    return (($Value -replace '\s+', ' ').Trim())
}
function Test-Inside($Outer, $Inner) {
    return ($Inner.Width -gt 0 -and $Inner.Height -gt 0 -and
        $Inner.Left -ge $Outer.Left -and $Inner.Top -ge $Outer.Top -and
        $Inner.Right -le $Outer.Right -and $Inner.Bottom -le $Outer.Bottom)
}
function Test-VisibleBounds($Viewport, $Bounds) {
    if ($Bounds.IsEmpty -or $Bounds.Width -le 0 -or $Bounds.Height -le 0) { return $false }
    return ($Bounds.Left -ge $Viewport.Left - 1 -and $Bounds.Top -ge $Viewport.Top - 1 -and
        $Bounds.Right -le $Viewport.Right + 1 -and $Bounds.Bottom -le $Viewport.Bottom + 1)
}
function Test-Label([string] $Actual, [string] $Expected, [bool] $Prefix) {
    $a = Normalize-Label $Actual
    $b = Normalize-Label $Expected
    if (-not $b) { return $false }
    if ($Prefix) { return $a.StartsWith($b, [StringComparison]::OrdinalIgnoreCase) }
    return [string]::Equals($a, $b, [StringComparison]::OrdinalIgnoreCase)
}

# The same boundary predicates are run before native launch on the real Windows VM.
function Test-Helpers {
    $viewport = [System.Drawing.Rectangle]::new(10, 20, 500, 700)
    Assert-QA (Test-Inside $viewport ([System.Drawing.Rectangle]::new(30, 40, 40, 30))) 'valid crop rejected'
    Assert-QA (-not (Test-Inside $viewport ([System.Drawing.Rectangle]::new(9, 20, 40, 30)))) 'outside crop accepted'
    Assert-QA (-not (Test-Inside $viewport ([System.Drawing.Rectangle]::new(10, 20, 0, 30)))) 'zero-sized crop accepted'
    Assert-QA (Test-VisibleBounds $viewport ([System.Windows.Rect]::new(12, 22, 40, 30))) 'visible element rejected'
    Assert-QA (-not (Test-VisibleBounds $viewport ([System.Windows.Rect]::new(499, 22, 40, 30)))) 'clipped element accepted'
    Assert-QA (-not (Test-VisibleBounds $viewport ([System.Windows.Rect]::Empty))) 'empty element accepted'
    Assert-QA (Test-Label '  Start   guided rehearsal ' 'Start guided rehearsal' $false) 'normalized exact marker rejected'
    Assert-QA (-not (Test-Label 'Start guided rehearsal other' 'Start guided rehearsal' $false)) 'ambiguous marker accepted'
    Assert-QA (Test-Label '1 of 10 steps executed - synthetic' '1 of 10 steps executed' $true) 'result prefix rejected'
    Write-Host 'Windows UIA boundary helpers: 9/9 passed'
}
Test-Helpers
if ($SelfTest) { exit 0 }
Assert-QA (-not [string]::IsNullOrWhiteSpace($Exe)) 'missing compiled executable'
Assert-QA (-not [string]::IsNullOrWhiteSpace($Out)) 'missing receipt directory'
$exePath = (Resolve-Path -LiteralPath $Exe).Path
Assert-QA ([IO.Path]::GetFileName($exePath) -eq 'quantai-research-preview.exe') 'unexpected executable identity'
$runTemp = [IO.Path]::GetFullPath($env:RUNNER_TEMP).TrimEnd('\') + '\'
$outPath = [IO.Path]::GetFullPath($Out)
Assert-QA ($outPath.StartsWith($runTemp, [StringComparison]::OrdinalIgnoreCase)) 'receipt must remain in CI temp'
[void](New-Item -ItemType Directory -Path $outPath -Force)
$tempPath = Join-Path $runTemp ('quantai-uia-' + [Guid]::NewGuid().ToString('N'))
[void](New-Item -ItemType Directory -Path $tempPath)
$script:App = $null
$script:Handle = [IntPtr]::Zero
$script:Checks = [System.Collections.Generic.List[object]]::new()
$script:Result = [ordered]@{
    schema = 'quantai-windows-uia-smoke-v1'
    scope = 'CI-owned debug preview, native UI Automation actions and actual foreground client-area pixels; generated inputs only; no CDP, physical hardware, screen-reader, store or financial clearance claim.'
    passed = $false
    helper_checks = 9
    checks = @()
    diagnostics = [ordered]@{ window_owned = $false; profile_removed = $false; process_exited = $false }
}
$oldProfile = $env:WEBVIEW2_USER_DATA_FOLDER
$oldArgs = $env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS
$oldTrace = $env:QUANTAI_NATIVE_CI_TRACE
$oldDpi = [IntPtr]::Zero

function Write-Receipt {
    $script:Result.checks = $script:Checks.ToArray()
    $json = $script:Result | ConvertTo-Json -Depth 10
    [IO.File]::WriteAllText((Join-Path $outPath 'native-windows-uia.json'), $json + "`n", [Text.UTF8Encoding]::new($false))
}
function Get-OwnedRoot {
    $script:App.Refresh()
    Assert-QA (-not $script:App.HasExited) 'preview exited before the UI check'
    Assert-QA ($script:Handle -ne [IntPtr]::Zero) 'preview has no owned window handle'
    [uint32]$ownerId = 0
    [void][QuantAIWindow]::GetWindowThreadProcessId($script:Handle, [ref]$ownerId)
    Assert-QA ($ownerId -eq $script:App.Id) 'window handle is not owned by preview process'
    $root = [System.Windows.Automation.AutomationElement]::FromHandle($script:Handle)
    Assert-QA ($null -ne $root -and $root.Current.ProcessId -eq $script:App.Id) 'UIA root not owned by preview process'
    return $root
}
function Get-ClientArea {
    [void](Get-OwnedRoot)
    $r = [QuantAIWindow+RECT]::new()
    $p = [QuantAIWindow+POINT]::new()
    Assert-QA ([QuantAIWindow]::GetClientRect($script:Handle, [ref]$r)) 'cannot read client dimensions'
    Assert-QA ([QuantAIWindow]::ClientToScreen($script:Handle, [ref]$p)) 'cannot locate owned client on screen'
    $rect = [System.Drawing.Rectangle]::new($p.X, $p.Y, ($r.Right-$r.Left), ($r.Bottom-$r.Top))
    Assert-QA (Test-Inside ([System.Windows.Forms.SystemInformation]::VirtualScreen) $rect) 'owned client is not wholly inside the visible desktop'
    return $rect
}
function Set-OwnedForeground {
    $root = Get-OwnedRoot
    if ([QuantAIWindow]::GetForegroundWindow() -ne $script:Handle) {
        [void][QuantAIWindow]::SetForegroundWindow($script:Handle)
        Start-Sleep -Milliseconds 500
    }
    Assert-QA ([QuantAIWindow]::GetForegroundWindow() -eq $script:Handle) 'CI desktop could not activate the owned preview window'
    return $root
}
function Find-OwnedElement {
    param([string[]]$Names, [string[]]$Kinds = @(), [switch]$Prefix, [switch]$Scroll, [switch]$UniqueAction, [string]$AutomationId = "", [int]$Seconds = 25)
    $deadline = [DateTime]::UtcNow.AddSeconds($Seconds)
    $scrollAttempted = $false
    while ([DateTime]::UtcNow -lt $deadline) {
        $root = Get-OwnedRoot
        $client = Get-ClientArea
        $visible = [System.Collections.Generic.List[object]]::new()
        $offscreen = [System.Collections.Generic.List[object]]::new()
        foreach ($name in $Names) {
            # Exact matches use provider-side filtering; prefix is needed for
            # dynamic status and link names that include their descriptive text.
            if ($Prefix -or $AutomationId) {
                $condition = [System.Windows.Automation.Condition]::TrueCondition
            } else {
                $condition = [System.Windows.Automation.PropertyCondition]::new(
                    [System.Windows.Automation.AutomationElement]::NameProperty, $name,
                    [System.Windows.Automation.PropertyConditionFlags]::IgnoreCase)
            }
            try {
                $elements = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $condition)
                foreach ($element in $elements) {
                    try {
                        $info = $element.Current
                        if (-not (Test-Label $info.Name $name ([bool]$Prefix)) -and -not ($AutomationId -and $info.AutomationId -eq $AutomationId)) { continue }
                        if ($Kinds.Count -gt 0 -and $info.ControlType.ProgrammaticName -notin $Kinds) { continue }
                        if ($info.IsOffscreen -or -not (Test-VisibleBounds $client $info.BoundingRectangle)) {
                            $offscreen.Add($element)
                        } else { $visible.Add($element) }
                    } catch [System.Windows.Automation.ElementNotAvailableException] { continue }
                }
            } catch [System.Windows.Automation.ElementNotAvailableException] { continue }
        }
        if ($visible.Count -eq 1 -or ($visible.Count -gt 0 -and -not $UniqueAction)) { return $visible[0] }
        if ($visible.Count -gt 1) {
            throw ('ambiguous visible preview control: ' + ($Names -join ' / '))
        }
        if ($Scroll -and -not $scrollAttempted -and $offscreen.Count -eq 1) {
            $scrollAttempted = $true
            try {
                $pattern = $null
                if ($offscreen[0].TryGetCurrentPattern([System.Windows.Automation.ScrollItemPattern]::Pattern, [ref]$pattern)) {
                    ([System.Windows.Automation.ScrollItemPattern]$pattern).ScrollIntoView()
                }
            } catch [System.Windows.Automation.ElementNotAvailableException] { }
        }
        Start-Sleep -Milliseconds 400
    }
    throw ('visible preview element not found: ' + ($Names -join ' / '))
}
function Invoke-Owned {
    param([string[]]$Names, [string[]]$Kinds, [switch]$Prefix)
    [void](Set-OwnedForeground)
    $element = Find-OwnedElement -Names $Names -Kinds $Kinds -Prefix:$Prefix -Scroll -UniqueAction
    Assert-QA ($element.Current.IsEnabled) ('preview control not enabled: ' + ($Names -join ' / '))
    $invoke = $null
    Assert-QA ($element.TryGetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern, [ref]$invoke)) ('preview control has no InvokePattern: ' + ($Names -join ' / '))
    ([System.Windows.Automation.InvokePattern]$invoke).Invoke()
}
function Assert-OwnedScreenPoints($Rect) {
    # The monitor crop must contain the owned root or one of its child HWNDs.
    # This detects foreign overlays at nine interior sample positions before saving.
    foreach ($fx in @(0.15, 0.50, 0.85)) {
        foreach ($fy in @(0.15, 0.50, 0.85)) {
            $point = [QuantAIWindow+POINT]::new()
            $point.X = $Rect.Left + [int]($Rect.Width * $fx)
            $point.Y = $Rect.Top + [int]($Rect.Height * $fy)
            $hit = [QuantAIWindow]::WindowFromPoint($point)
            Assert-QA ($hit -ne [IntPtr]::Zero -and [QuantAIWindow]::GetAncestor($hit, 2) -eq $script:Handle) 'a sampled pixel belongs to another window; refusing capture'
        }
    }
}
function Save-Screen([string]$Label, [string[]]$Markers) {
    [void](Set-OwnedForeground)
    $rect = Get-ClientArea
    Assert-OwnedScreenPoints $rect
    $bitmap = [System.Drawing.Bitmap]::new($rect.Width, $rect.Height, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $graphics = $null
    try {
        $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
        $graphics.CopyFromScreen($rect.Location, [System.Drawing.Point]::Empty, $rect.Size)
        Assert-QA ([QuantAIWindow]::GetForegroundWindow() -eq $script:Handle) 'ownership changed during capture; discarding screenshot'
        Assert-OwnedScreenPoints $rect
        $colors = [System.Collections.Generic.HashSet[int]]::new()
        $light = 0
        for ($x = 0; $x -lt $rect.Width; $x += [Math]::Max(1, [int]($rect.Width / 40))) {
            for ($y = 0; $y -lt $rect.Height; $y += [Math]::Max(1, [int]($rect.Height / 32))) {
                $color = $bitmap.GetPixel($x, $y)
                [void]$colors.Add($color.ToArgb())
                if ($color.R + $color.G + $color.B -ge 300) { $light++ }
            }
        }
        $path = Join-Path $outPath ("native-windows-uia-$Label.png")
        $bitmap.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
        $script:Checks.Add([ordered]@{
            screen = $Label; verified_markers = $Markers
            width = $rect.Width; height = $rect.Height; sampled_distinct_colors = $colors.Count
            sampled_light_pixels = $light; png_sha256 = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
        })
        Write-Receipt
        Assert-QA ($colors.Count -ge 8 -and $light -ge 4) "client-area pixel sample may be blank: $Label"
    } finally {
        if ($null -ne $graphics) { $graphics.Dispose() }
        $bitmap.Dispose()
    }
}
try {
    # UIA coordinates and the screenshot crop must use the same physical pixels.
    $oldDpi = [QuantAIWindow]::SetThreadDpiAwarenessContext([IntPtr]::new(-4))
    Assert-QA ($oldDpi -ne [IntPtr]::Zero) 'could not establish per-monitor-v2 DPI context'
    $env:WEBVIEW2_USER_DATA_FOLDER = Join-Path $tempPath 'profile'
    # Never activate debugging or add a WebView bridge in this alternate path.
    Remove-Item Env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS -ErrorAction SilentlyContinue
    $env:QUANTAI_NATIVE_CI_TRACE = '1'
    $script:App = Start-Process -FilePath $exePath -WorkingDirectory (Split-Path -Parent $exePath) -PassThru -WindowStyle Normal -RedirectStandardOutput (Join-Path $tempPath 'stdout.log') -RedirectStandardError (Join-Path $tempPath 'stderr.log')
    $deadline = [DateTime]::UtcNow.AddSeconds(65)
    while ([DateTime]::UtcNow -lt $deadline) {
        $script:App.Refresh()
        Assert-QA (-not $script:App.HasExited) 'preview process exited before its window was created'
        if ($script:App.MainWindowHandle -ne [IntPtr]::Zero -and $script:App.MainWindowTitle -eq 'QuantAI Research') {
            $script:Handle = $script:App.MainWindowHandle
            break
        }
        Start-Sleep -Milliseconds 500
    }
    $root = Get-OwnedRoot
    $script:Result.diagnostics.window_owned = $true
    # A normal maximize operation keeps the client crop inside constrained CI monitor dimensions.
    $windowPattern = $null
    if ($root.TryGetCurrentPattern([System.Windows.Automation.WindowPattern]::Pattern, [ref]$windowPattern)) {
        $pattern = [System.Windows.Automation.WindowPattern]$windowPattern
        if ($pattern.Current.CanMaximize) { $pattern.SetWindowVisualState([System.Windows.Automation.WindowVisualState]::Maximized) }
    }
    [void](Set-OwnedForeground)
    [void](Find-OwnedElement -Names @('From research to reproducible evidence'))
    [void](Find-OwnedElement -Names @('Start guided rehearsal') -Kinds @('ControlType.Hyperlink'))
    Save-Screen 'home' @('From research to reproducible evidence','Start guided rehearsal')

    Invoke-Owned -Names @('Start guided rehearsal') -Kinds @('ControlType.Hyperlink')
    [void](Find-OwnedElement -Names @('Guided Rehearsal'))
    [void](Find-OwnedElement -Names @('Run next step') -Kinds @('ControlType.Button') -Scroll)
    Save-Screen 'guided' @('Guided Rehearsal','Run next step')
    Invoke-Owned -Names @('Run next step') -Kinds @('ControlType.Button')
    [void](Find-OwnedElement -Names @('1 of 10 steps executed') -Prefix -Scroll)
    Save-Screen 'guided-result' @('1 of 10 steps executed')

    Invoke-Owned -Names @('Find a tool','Toggle navigation') -Kinds @('ControlType.Button')
    $search = Find-OwnedElement -Names @('Find a tool by name, task or evidence mode') -Kinds @('ControlType.Edit') -AutomationId 'tool-search' -UniqueAction
    $value = $null
    Assert-QA ($search.TryGetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern, [ref]$value)) 'directory search not exposed through ValuePattern'
    $valuePattern = [System.Windows.Automation.ValuePattern]$value
    Assert-QA (-not $valuePattern.Current.IsReadOnly) 'directory search is read-only'
    $valuePattern.SetValue('Project Launcher')
    for ($tryValue = 0; $tryValue -lt 8 -and $valuePattern.Current.Value -ne 'Project Launcher'; $tryValue++) { Start-Sleep -Milliseconds 250 }
    Assert-QA ($valuePattern.Current.Value -eq 'Project Launcher') 'directory search value did not update'
    Invoke-Owned -Names @('Project Launcher') -Kinds @('ControlType.Hyperlink') -Prefix
    [void](Find-OwnedElement -Names @('Project Launcher'))
    [void](Find-OwnedElement -Names @('Run generated examples') -Kinds @('ControlType.Button') -Scroll)
    Save-Screen 'project' @('Project Launcher','Run generated examples')
    Invoke-Owned -Names @('Run generated examples') -Kinds @('ControlType.Button')
    [void](Find-OwnedElement -Names @('Generated sample identity confirmed') -Prefix -Scroll -Seconds 40)
    Save-Screen 'project-result' @('Generated sample identity confirmed')
    $script:Result.passed = $true
} catch {
    $script:Result.error = $_.Exception.Message.Substring(0, [Math]::Min(1000, $_.Exception.Message.Length))
} finally {
    if ($null -ne $script:App) {
        try {
            $script:App.Refresh()
            if (-not $script:App.HasExited) {
                # Terminate only the process tree launched above, never another app or all WebView2 processes.
                & taskkill.exe /PID $($script:App.Id) /T /F | Out-Null
                [void]$script:App.WaitForExit(10000)
            }
            $script:Result.diagnostics.process_exited = $script:App.HasExited
        } catch { $script:Result.diagnostics.process_exited = $false }
    }
    try {
        $trace = @()
        foreach ($name in @('stdout.log','stderr.log')) {
            $logPath = Join-Path $tempPath $name
            if (Test-Path -LiteralPath $logPath) {
                $trace += @(Get-Content -LiteralPath $logPath | Where-Object { $_ -match '^QUANTAI_CI ' } | Select-Object -Last 20)
            }
        }
        $script:Result.diagnostics.native_trace = $trace
    } catch { $script:Result.diagnostics.trace_unavailable = $true }
    for ($n = 0; $n -lt 5 -and (Test-Path -LiteralPath $tempPath); $n++) {
        try { Remove-Item -LiteralPath $tempPath -Recurse -Force -ErrorAction Stop } catch { Start-Sleep -Seconds 1 }
    }
    $script:Result.diagnostics.profile_removed = -not (Test-Path -LiteralPath $tempPath)
    if (-not $script:Result.diagnostics.profile_removed -or ($null -ne $script:App -and -not $script:Result.diagnostics.process_exited)) {
        $script:Result.passed = $false
        $script:Result.diagnostics.cleanup_error = 'owned CI preview process or isolated profile remained after cleanup'
    }
    $env:WEBVIEW2_USER_DATA_FOLDER = $oldProfile
    $env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS = $oldArgs
    $env:QUANTAI_NATIVE_CI_TRACE = $oldTrace
    if ($oldDpi -ne [IntPtr]::Zero) { [void][QuantAIWindow]::SetThreadDpiAwarenessContext($oldDpi) }
    Write-Receipt
}
Write-Host ($script:Result | ConvertTo-Json -Depth 10)
if (-not $script:Result.passed) { exit 1 }
exit 0
