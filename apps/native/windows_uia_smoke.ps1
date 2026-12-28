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
using System.IO;
using System.Text;
using System.Reflection;
using System.Threading;
using System.Runtime.InteropServices;
public static class QuantAIWindow {
    // Typed CLR null avoids Windows PowerShell's string coercion in File.Replace.
    // The destination and randomly named pending file are in the same owned directory.
    public static void WriteAtomicText(string path, string text) {
        string pending = path + "." + Guid.NewGuid().ToString("N") + ".pending";
        try {
            File.WriteAllText(pending, text, new UTF8Encoding(false));
            if (File.Exists(path)) File.Replace(pending, path, null);
            else File.Move(pending, path);
        } finally {
            if (File.Exists(pending)) File.Delete(pending);
        }
    }
    // A provider may block while opening a modal or expanded region. Keep
    // the authorized action bounded on an MTA helper; timeout aborts the
    // journey and the caller cleans up only its own CI process.
    public static void PatternAction(object pattern, string action, int milliseconds) {
        if (action != "Invoke" && action != "Expand" && action != "Toggle")
            throw new ArgumentException("Unreviewed UIA action");
        MethodInfo method = pattern.GetType().GetMethod(action, Type.EmptyTypes);
        if (method == null) throw new ArgumentException("Missing UIA action");
        Exception failure = null;
        Thread worker = new Thread(() => {
            try { method.Invoke(pattern, null); }
            catch (Exception ex) { failure = ex; }
        });
        worker.IsBackground = true;
        worker.SetApartmentState(ApartmentState.MTA);
        worker.Start();
        if (!worker.Join(milliseconds)) throw new TimeoutException("UIA action exceeded bound: " + action);
        if (failure != null) throw new InvalidOperationException("UIA action failed: " + action, failure);
    }
    public sealed class PatternProbe {
        public int Calls;
        public int DelayMilliseconds;
        public void Invoke() { if (DelayMilliseconds > 0) Thread.Sleep(DelayMilliseconds); Calls++; }
    }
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

function New-ProviderCondition([string]$Name, [string[]]$Kinds, [bool]$Prefix, [string]$AutomationId) {
    # Avoid materializing the entire WebView accessibility subtree for prefix and ID queries.
    $conditions = [System.Collections.Generic.List[System.Windows.Automation.Condition]]::new()
    if ($Kinds.Count -gt 0) {
        $types = @{
            'ControlType.Hyperlink' = [System.Windows.Automation.ControlType]::Hyperlink
            'ControlType.Button' = [System.Windows.Automation.ControlType]::Button
            'ControlType.Edit' = [System.Windows.Automation.ControlType]::Edit
        }
        $kindConditions = [System.Collections.Generic.List[System.Windows.Automation.Condition]]::new()
        foreach ($kind in $Kinds) {
            Assert-QA ($types.ContainsKey($kind)) "unsupported UIA control type: $kind"
            $kindConditions.Add([System.Windows.Automation.PropertyCondition]::new(
                [System.Windows.Automation.AutomationElement]::ControlTypeProperty, $types[$kind]))
        }
        if ($kindConditions.Count -eq 1) { $conditions.Add($kindConditions[0]) }
        else { $conditions.Add([System.Windows.Automation.OrCondition]::new($kindConditions.ToArray())) }
    }
    if (-not $Prefix) {
        $nameCondition = [System.Windows.Automation.PropertyCondition]::new(
            [System.Windows.Automation.AutomationElement]::NameProperty, $Name,
            [System.Windows.Automation.PropertyConditionFlags]::IgnoreCase)
        if ($AutomationId) {
            $idCondition = [System.Windows.Automation.PropertyCondition]::new(
                [System.Windows.Automation.AutomationElement]::AutomationIdProperty, $AutomationId)
            $conditions.Add([System.Windows.Automation.OrCondition]::new([System.Windows.Automation.Condition[]]@($nameCondition, $idCondition)))
        }
        else { $conditions.Add($nameCondition) }
    }
    if ($conditions.Count -eq 0) { return [System.Windows.Automation.Condition]::TrueCondition }
    if ($conditions.Count -eq 1) { return $conditions[0] }
    return [System.Windows.Automation.AndCondition]::new($conditions.ToArray())
}

# Cleanup may not block on redirected log streams or a remote filesystem operation.
# Admit only the exact direct child naming convention created by this CI harness.
function Test-OwnedPreviewPath([string]$Root, [string]$Path) {
    $rootFull = [IO.Path]::GetFullPath($Root).TrimEnd([char[]]@([char]92, [char]47))
    $full = [IO.Path]::GetFullPath($Path)
    return ([string]::Equals([IO.Path]::GetDirectoryName($full), $rootFull, [StringComparison]::OrdinalIgnoreCase) -and
        [IO.Path]::GetFileName($full) -match '^quantai-uia-[0-9a-f]{32}$')
}
function Remove-OwnedPreviewDirectory([string]$Root, [string]$Path) {
    Assert-QA (Test-OwnedPreviewPath $Root $Path) 'refusing to clean outside the exact owned CI directory'
    $full = [IO.Path]::GetFullPath($Path)
    $attempts = @()
    for ($n = 0; $n -lt 3 -and (Test-Path -LiteralPath $full -ErrorAction Stop); $n++) {
        Assert-QA (Test-Path -LiteralPath $full -PathType Container -ErrorAction Stop) "owned cleanup path is not a directory"
        Assert-QA (([IO.File]::GetAttributes($full) -band [IO.FileAttributes]::ReparsePoint) -eq 0) 'refusing reparse-point cleanup root'
        # The child command receives only the admitted, quoted literal path.
        # It cannot keep the parent waiting longer than its watchdog.
        $literal = "'" + $full.Replace("'", "''") + "'"
        $command = '$ErrorActionPreference = "Stop"; $p = ' + $literal + '; if (Test-Path -LiteralPath $p) { Remove-Item -LiteralPath $p -Recurse -Force -ErrorAction Stop }; if (Test-Path -LiteralPath $p) { exit 2 }; exit 0'
        $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($command))
        $child = $null
        try {
            $child = Start-Process -FilePath (Join-Path $PSHOME 'powershell.exe') -ArgumentList @('-NoProfile','-NonInteractive','-EncodedCommand',$encoded) -PassThru -WindowStyle Hidden
            $finished = $child.WaitForExit(15000)
            if (-not $finished) {
                $child.Kill()
                [void]$child.WaitForExit(3000)
            }
            $code = if ($child.HasExited) { $child.ExitCode } else { $null }
            $attempts += [ordered]@{ timeout = (-not $finished); exit_code = $code }
        } catch {
            $attempts += [ordered]@{ error = $_.Exception.GetType().Name }
            if ($null -ne $child) {
                try { if (-not $child.HasExited) { $child.Kill(); [void]$child.WaitForExit(3000) } } catch {}
            }
        } finally {
            if ($null -ne $child) { $child.Dispose() }
        }
        if (Test-Path -LiteralPath $full -ErrorAction Stop) { Start-Sleep -Seconds 1 }
    }
    return [ordered]@{ removed = (-not (Test-Path -LiteralPath $full -ErrorAction Stop)); attempts = $attempts }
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
    $prefixQuery = New-ProviderCondition 'Project Launcher' @('ControlType.Hyperlink') $true ''
    # PropertyCondition normalizes managed ControlType to its integer ID.
    Assert-QA ($prefixQuery -is [System.Windows.Automation.PropertyCondition] -and
        $prefixQuery.Property -eq [System.Windows.Automation.AutomationElement]::ControlTypeProperty -and
        $prefixQuery.Value -is [int] -and
        $prefixQuery.Value -eq [System.Windows.Automation.ControlType]::Hyperlink.Id) 'prefix link query lacks provider-side type'
    $idQuery = New-ProviderCondition 'Find a tool by name, task or evidence mode' @('ControlType.Edit') $false 'tool-search'
    Assert-QA ($idQuery -is [System.Windows.Automation.AndCondition] -and $idQuery.GetConditions().Count -eq 2) 'edit query lacks combined provider conditions'
    $exactQuery = New-ProviderCondition 'Run next step' @('ControlType.Button') $false ''
    Assert-QA ($exactQuery -is [System.Windows.Automation.AndCondition] -and $exactQuery.GetConditions().Count -eq 2) 'exact action query lacks type and name'
    $unsupportedTypeRejected = $false
    try { [void](New-ProviderCondition 'unsupported' @('ControlType.Window') $false '') } catch { $unsupportedTypeRejected = $true }
    Assert-QA $unsupportedTypeRejected 'unreviewed type accepted'
    # Exercise both actual Windows filesystem branches before launching the app.
    $helperDir = Join-Path $env:RUNNER_TEMP ('quantai-uia-atomic-' + [Guid]::NewGuid().ToString('N'))
    [void](New-Item -ItemType Directory -Path $helperDir)
    try {
        $helperPath = Join-Path $helperDir 'phase.json'
        [QuantAIWindow]::WriteAtomicText($helperPath, '{"phase":"started"}')
        Assert-QA ([IO.File]::ReadAllText($helperPath) -eq '{"phase":"started"}') 'atomic initial phase write failed'
        [QuantAIWindow]::WriteAtomicText($helperPath, '{"phase":"next"}')
        Assert-QA (([IO.File]::ReadAllText($helperPath) -eq '{"phase":"next"}') -and
            @((Get-ChildItem -LiteralPath $helperDir -Force)).Count -eq 1) 'atomic phase replacement failed'
    } finally {
        Remove-Item -LiteralPath $helperDir -Force -Recurse
    }
    $probe = [QuantAIWindow+PatternProbe]::new()
    [QuantAIWindow]::PatternAction($probe, 'Invoke', 2000)
    Assert-QA ($probe.Calls -eq 1) 'bounded action did not execute once'
    $probe.DelayMilliseconds = 500
    $bounded = $false
    try { [QuantAIWindow]::PatternAction($probe, 'Invoke', 25) } catch {
        $bounded = $_.Exception.Message -match 'exceeded bound'
    }
    Assert-QA $bounded 'blocking provider action did not stop at bound'
    $cleanupProbe = Join-Path $env:RUNNER_TEMP ('quantai-uia-' + [Guid]::NewGuid().ToString('N'))
    Assert-QA (Test-OwnedPreviewPath $env:RUNNER_TEMP $cleanupProbe) 'owned cleanup path rejected'
    Assert-QA (-not (Test-OwnedPreviewPath $env:RUNNER_TEMP $env:RUNNER_TEMP)) 'CI temp root accepted for cleanup'
    Assert-QA (-not (Test-OwnedPreviewPath $env:RUNNER_TEMP (Join-Path $cleanupProbe 'nested'))) 'nested non-owned cleanup path accepted'
    [void](New-Item -ItemType Directory -Path (Join-Path $cleanupProbe 'nested') -Force)
    [IO.File]::WriteAllText((Join-Path $cleanupProbe 'nested\fixture.txt'), 'synthetic cleanup probe')
    $cleanupResult = Remove-OwnedPreviewDirectory $env:RUNNER_TEMP $cleanupProbe
    Assert-QA ($cleanupResult.removed -and -not [IO.Directory]::Exists($cleanupProbe)) 'bounded owned cleanup did not remove probe'
    Write-Host 'Windows UIA boundary helpers: 21/21 passed'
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
    helper_checks = 21
    navigation_passed = $false
    directory_passed = $false
    checks = @()
    diagnostics = [ordered]@{ window_owned = $false; profile_removed = $false; process_exited = $false; current_phase = "initialize"; last_completed_phase = ""; phase_elapsed_seconds = [ordered]@{} }
}
$oldProfile = $env:WEBVIEW2_USER_DATA_FOLDER
$oldArgs = $env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS
$oldTrace = $env:QUANTAI_NATIVE_CI_TRACE
$oldDpi = [IntPtr]::Zero
$script:PhaseClock = [System.Diagnostics.Stopwatch]::StartNew()

function Write-Receipt {
    $script:Result.checks = $script:Checks.ToArray()
    $json = $script:Result | ConvertTo-Json -Depth 10
    $receiptPath = Join-Path $outPath 'native-windows-uia.json'
    [QuantAIWindow]::WriteAtomicText($receiptPath, $json + "`n")
}
function Set-Phase([string]$Next) {
    $previous = $script:Result.diagnostics.current_phase
    $script:Result.diagnostics.phase_elapsed_seconds[$previous] = [Math]::Round($script:PhaseClock.Elapsed.TotalSeconds, 3)
    $script:Result.diagnostics.last_completed_phase = $previous
    $script:Result.diagnostics.current_phase = $Next
    $script:PhaseClock.Restart()
    Write-Host "Windows UIA phase: $Next"
    Write-Receipt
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
            $condition = New-ProviderCondition $name $Kinds ([bool]$Prefix) $AutomationId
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
    param([string[]]$Names, [string[]]$Kinds, [switch]$Prefix, [switch]$AllowExpansion)
    $phase = $script:Result.diagnostics.current_phase
    Set-Phase "$phase/foreground"
    [void](Set-OwnedForeground)
    Set-Phase "$phase/find-control"
    $element = Find-OwnedElement -Names $Names -Kinds $Kinds -Prefix:$Prefix -Scroll -UniqueAction
    Set-Phase "$phase/select-pattern"
    Assert-QA ($element.Current.IsEnabled) ('preview control not enabled: ' + ($Names -join ' / '))
    $pattern = $null
    $action = $null
    if ($element.TryGetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern, [ref]$pattern)) {
        $action = 'Invoke'
    } elseif ($AllowExpansion -and $element.TryGetCurrentPattern([System.Windows.Automation.ExpandCollapsePattern]::Pattern, [ref]$pattern)) {
        Assert-QA (([System.Windows.Automation.ExpandCollapsePattern]$pattern).Current.ExpandCollapseState -eq [System.Windows.Automation.ExpandCollapseState]::Collapsed) 'directory disclosure was not collapsed'
        $action = 'Expand'
    } elseif ($AllowExpansion -and $element.TryGetCurrentPattern([System.Windows.Automation.TogglePattern]::Pattern, [ref]$pattern)) {
        Assert-QA (([System.Windows.Automation.TogglePattern]$pattern).Current.ToggleState -eq [System.Windows.Automation.ToggleState]::Off) 'directory disclosure toggle was not off'
        $action = 'Toggle'
    }
    Assert-QA ($null -ne $action) ('preview control lacks a reviewed action pattern: ' + ($Names -join ' / '))
    if ($AllowExpansion) { $script:Result.diagnostics.directory_action_pattern = $action }
    [void](Set-OwnedForeground)
    Set-Phase "$phase/action-$action"
    [QuantAIWindow]::PatternAction($pattern, $action, 15000)
    Set-Phase "$phase/action-complete"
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
    Set-Phase 'launch-window'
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
    Set-Phase 'home-visible-markers'
    [void](Find-OwnedElement -Names @('From research to reproducible evidence'))
    [void](Find-OwnedElement -Names @('Start guided rehearsal') -Kinds @('ControlType.Hyperlink'))
    Set-Phase 'capture-home'
    Save-Screen 'home' @('From research to reproducible evidence','Start guided rehearsal')

    Set-Phase 'activate-guided'
    Invoke-Owned -Names @('Start guided rehearsal') -Kinds @('ControlType.Hyperlink')
    Set-Phase 'guided-visible-markers'
    [void](Find-OwnedElement -Names @('Guided Rehearsal'))
    [void](Find-OwnedElement -Names @('Run next step') -Kinds @('ControlType.Button') -Scroll)
    Set-Phase 'capture-guided'
    Save-Screen 'guided' @('Guided Rehearsal','Run next step')
    Set-Phase 'activate-generated-step'
    Invoke-Owned -Names @('Run next step') -Kinds @('ControlType.Button')
    Set-Phase 'generated-step-marker'
    [void](Find-OwnedElement -Names @('1 of 10 steps executed') -Prefix -Scroll)
    Set-Phase 'capture-guided-result'
    Save-Screen 'guided-result' @('1 of 10 steps executed')

    # Independently exercise the normal home action before the disclosure test.
    Set-Phase 'return-home-link'
    Invoke-Owned -Names @('QuantAI') -Kinds @('ControlType.Hyperlink') -Prefix
    Set-Phase 'return-home-markers'
    [void](Find-OwnedElement -Names @('From research to reproducible evidence'))
    [void](Find-OwnedElement -Names @('Validate local files') -Kinds @('ControlType.Hyperlink'))
    Save-Screen 'return-home' @('From research to reproducible evidence','Validate local files')
    Set-Phase 'activate-project-link'
    Invoke-Owned -Names @('Validate local files') -Kinds @('ControlType.Hyperlink')
    Set-Phase 'project-visible-markers'
    [void](Find-OwnedElement -Names @('Project Launcher'))
    [void](Find-OwnedElement -Names @('Run generated examples') -Kinds @('ControlType.Button') -Scroll)
    Set-Phase 'capture-project'
    Save-Screen 'project' @('Project Launcher','Run generated examples')
    Set-Phase 'activate-generated-project'
    Invoke-Owned -Names @('Run generated examples') -Kinds @('ControlType.Button')
    Set-Phase 'generated-project-marker'
    [void](Find-OwnedElement -Names @('Generated sample identity confirmed') -Prefix -Scroll -Seconds 40)
    Set-Phase 'capture-project-result'
    Save-Screen 'project-result' @('Generated sample identity confirmed')
    $script:Result.navigation_passed = $true
    Set-Phase 'direct-navigation-complete'
    Set-Phase 'open-shared-directory'
    Invoke-Owned -Names @('Find tools','Browse tools') -Kinds @('ControlType.Button') -AllowExpansion
    Set-Phase 'locate-directory-search'
    $search = Find-OwnedElement -Names @('Find a tool by name, task or evidence mode') -Kinds @('ControlType.Edit') -AutomationId 'tool-search' -UniqueAction
    Set-Phase 'set-directory-search'
    $value = $null
    Assert-QA ($search.TryGetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern, [ref]$value)) 'directory search not exposed through ValuePattern'
    $valuePattern = [System.Windows.Automation.ValuePattern]$value
    Assert-QA (-not $valuePattern.Current.IsReadOnly) 'directory search is read-only'
    $valuePattern.SetValue('Guided Rehearsal')
    for ($tryValue = 0; $tryValue -lt 8 -and $valuePattern.Current.Value -ne 'Guided Rehearsal'; $tryValue++) { Start-Sleep -Milliseconds 250 }
    Assert-QA ($valuePattern.Current.Value -eq 'Guided Rehearsal') 'directory search value did not update'
    Set-Phase 'activate-directory-guided-link'
    Invoke-Owned -Names @('Guided Rehearsal') -Kinds @('ControlType.Hyperlink') -Prefix
    Set-Phase 'directory-guided-markers'
    [void](Find-OwnedElement -Names @('Guided Rehearsal'))
    [void](Find-OwnedElement -Names @('Run next step') -Kinds @('ControlType.Button') -Scroll)
    Save-Screen 'directory-guided' @('Guided Rehearsal','Run next step')
    $script:Result.directory_passed = $true
    Set-Phase 'cleanup'
    # A completed UI journey remains provisional until owned cleanup completes.
} catch {
    $script:Result.diagnostics.failed_phase = $script:Result.diagnostics.current_phase
    $script:Result.error = $_.Exception.Message.Substring(0, [Math]::Min(1000, $_.Exception.Message.Length))
} finally {
    if ($script:Result.diagnostics.current_phase -ne 'cleanup') {
        $script:Result.diagnostics.phase_elapsed_seconds[$script:Result.diagnostics.current_phase] = [Math]::Round($script:PhaseClock.Elapsed.TotalSeconds, 3)
        $script:Result.diagnostics.current_phase = 'cleanup'
        $script:PhaseClock.Restart()
        # A receipt I/O error must never skip owned process/profile cleanup.
        try { Write-Receipt } catch {
            $script:Result.passed = $false
            $script:Result.diagnostics.phase_checkpoint_error = $_.Exception.GetType().Name
        }
    }
    if ($null -ne $script:App) {
        try {
            $script:App.Refresh()
            if (-not $script:App.HasExited) {
                # Terminate only the process tree launched above, never another app or all WebView2 processes.
                $script:Result.diagnostics.cleanup_phase = 'terminate-owned-process'
                try { Write-Receipt } catch { $script:Result.diagnostics.phase_checkpoint_error = $_.Exception.GetType().Name }
                $killer = Start-Process -FilePath taskkill.exe -ArgumentList @('/PID',"$($script:App.Id)",'/T','/F') -PassThru -WindowStyle Hidden
                if (-not $killer.WaitForExit(15000)) {
                    $killer.Kill()
                    $script:Result.diagnostics.taskkill_timeout = $true
                }
                $script:App.Refresh()
                if (-not $script:App.HasExited) { $script:App.Kill() }
                [void]$script:App.WaitForExit(10000)
            }
            $script:Result.diagnostics.process_exited = $script:App.HasExited
        } catch { $script:Result.diagnostics.process_exited = $false }
    }
    # Optional trace collection must not delay mandatory owned cleanup.
    # The independent diagnostic gate captures native traces after a primary failure.
    $script:Result.diagnostics.trace_collection = 'omitted_from_primary_cleanup'
    $script:Result.diagnostics.cleanup_phase = 'remove-owned-profile'
    try { Write-Receipt } catch {
        $script:Result.diagnostics.phase_checkpoint_error = $_.Exception.GetType().Name
    }
    try {
        $cleanupResult = Remove-OwnedPreviewDirectory $runTemp $tempPath
        $script:Result.diagnostics.profile_removed = $cleanupResult.removed
        $script:Result.diagnostics.profile_cleanup_attempts = $cleanupResult.attempts
    } catch {
        $script:Result.diagnostics.profile_removed = $false
        $script:Result.diagnostics.profile_cleanup_exception = $_.Exception.GetType().Name
    }
    if (-not $script:Result.diagnostics.profile_removed -or ($null -ne $script:App -and -not $script:Result.diagnostics.process_exited)) {
        $script:Result.diagnostics.cleanup_error = 'owned CI preview process or isolated profile remained after cleanup'
    }
    $env:WEBVIEW2_USER_DATA_FOLDER = $oldProfile
    $env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS = $oldArgs
    $env:QUANTAI_NATIVE_CI_TRACE = $oldTrace
    if ($oldDpi -ne [IntPtr]::Zero) { [void][QuantAIWindow]::SetThreadDpiAwarenessContext($oldDpi) }
    $script:Result.diagnostics.phase_elapsed_seconds['cleanup'] = [Math]::Round($script:PhaseClock.Elapsed.TotalSeconds, 3)
    if ($script:Result.diagnostics.profile_removed -and ($null -eq $script:App -or $script:Result.diagnostics.process_exited)) {
        $script:Result.diagnostics.last_completed_phase = 'cleanup'
        $script:Result.diagnostics.current_phase = 'complete'
    }
    # A checkpoint written earlier is never a complete-platform pass.
    $script:Result.passed = ($script:Result.navigation_passed -and $script:Result.directory_passed -and
        $script:Result.diagnostics.process_exited -and $script:Result.diagnostics.profile_removed -and
        -not ($script:Result.Contains('error')) -and -not ($script:Result.diagnostics.Contains('phase_checkpoint_error')))
    Write-Receipt
}
Write-Host ($script:Result | ConvertTo-Json -Depth 10)
if (-not $script:Result.passed) { exit 1 }
exit 0
