# Báo cáo dung lượng ổ C – CHỈ ĐỌC, không xóa gì.
# Chạy: powershell -ExecutionPolicy Bypass -File scripts\disk-report.ps1
# Có thể mất 1–3 phút.

function Get-SizeGB($path) {
    if (-not (Test-Path -LiteralPath $path)) { return $null }
    $sum = (Get-ChildItem -LiteralPath $path -Recurse -Force -File -ErrorAction SilentlyContinue |
            Measure-Object -Property Length -Sum).Sum
    return [math]::Round(($sum / 1GB), 2)
}

$u = $env:USERPROFILE
$candidates = [ordered]@{
    "Temp của bạn (%TEMP%)"            = $env:TEMP
    "Temp của Windows"                 = "C:\Windows\Temp"
    "pip cache"                        = "$env:LOCALAPPDATA\pip\cache"
    "npm cache"                        = "$env:LOCALAPPDATA\npm-cache"
    "conda pkgs (~\anaconda3\pkgs)"    = "$u\anaconda3\pkgs"
    "conda pkgs (~\.conda\pkgs)"       = "$u\.conda\pkgs"
    "Gradle cache (~\.gradle)"         = "$u\.gradle"
    "Android SDK/AVD (~\.android)"     = "$u\.android"
    "Android SDK (AppData\Local\Android)" = "$env:LOCALAPPDATA\Android"
    "NuGet packages (~\.nuget)"        = "$u\.nuget"
    "PlatformIO (~\.platformio)"       = "$u\.platformio"
    "Maven (~\.m2)"                    = "$u\.m2"
    "~\.cache"                         = "$u\.cache"
    "Keras datasets (~\.keras)"        = "$u\.keras"
    "VS Code extensions"               = "$u\.vscode\extensions"
    "Cursor"                           = "$u\.cursor"
    "Unity cache"                      = "$env:LOCALAPPDATA\Unity\cache"
    "Unity Asset Store downloads"      = "$env:APPDATA\Unity\Asset Store-5.x"
    "CapCut cache"                     = "$env:LOCALAPPDATA\CapCut"
    "Zalo (AppData\Roaming\ZaloPC)"    = "$env:APPDATA\ZaloPC"
    "Thùng rác ổ C"                    = "C:\`$Recycle.Bin"
    "Windows Update download cache"    = "C:\Windows\SoftwareDistribution\Download"
}

Write-Host "`n=== Các vị trí hay phình to ===" -ForegroundColor Cyan
$rows = foreach ($k in $candidates.Keys) {
    $gb = Get-SizeGB $candidates[$k]
    if ($gb -ne $null) { [pscustomobject]@{ GB = $gb; Muc = $k; Duong_dan = $candidates[$k] } }
}
$rows | Sort-Object GB -Descending | Format-Table -AutoSize

Write-Host "=== 15 thư mục lớn nhất trong AppData\Local ===" -ForegroundColor Cyan
Get-ChildItem -LiteralPath $env:LOCALAPPDATA -Directory -Force -ErrorAction SilentlyContinue |
    ForEach-Object { [pscustomobject]@{ GB = (Get-SizeGB $_.FullName); Thu_muc = $_.Name } } |
    Sort-Object GB -Descending | Select-Object -First 15 | Format-Table -AutoSize

Write-Host "=== 10 thư mục lớn nhất trong thư mục người dùng ===" -ForegroundColor Cyan
Get-ChildItem -LiteralPath $u -Directory -Force -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -ne "AppData" } |
    ForEach-Object { [pscustomobject]@{ GB = (Get-SizeGB $_.FullName); Thu_muc = $_.Name } } |
    Sort-Object GB -Descending | Select-Object -First 10 | Format-Table -AutoSize

Write-Host "=== File hệ thống lớn ===" -ForegroundColor Cyan
foreach ($f in @("C:\hiberfil.sys", "C:\pagefile.sys", "C:\swapfile.sys")) {
    $item = Get-Item -LiteralPath $f -Force -ErrorAction SilentlyContinue
    if ($item) { "{0,-20} {1,6} GB" -f $f, [math]::Round($item.Length / 1GB, 2) }
}

Write-Host "`n=== 10 ứng dụng chiếm nhiều chỗ nhất (theo Windows) ===" -ForegroundColor Cyan
$keys = "HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*",
        "HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*",
        "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*"
Get-ItemProperty $keys -ErrorAction SilentlyContinue |
    Where-Object { $_.DisplayName -and $_.EstimatedSize } |
    Sort-Object EstimatedSize -Descending | Select-Object -First 10 |
    ForEach-Object { "{0,6} GB  {1}" -f [math]::Round($_.EstimatedSize / 1MB, 2), $_.DisplayName }

Write-Host "`nXong. Hãy dán toàn bộ kết quả cho Claude.`n"
