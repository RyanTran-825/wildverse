# Kiểm tra máy đã có đủ công cụ cho WILDVERSE chưa.
# Chạy trong PowerShell, tại thư mục wildverse:
#   powershell -ExecutionPolicy Bypass -File scripts\check-env.ps1

$tools = @(
    @{ Name = "git";     Exe = "git";    Args = @("--version");          Need = "Bắt buộc" },
    @{ Name = "python";  Exe = "python"; Args = @("--version");          Need = "Bắt buộc (3.11 trở lên)" },
    @{ Name = "node";    Exe = "node";   Args = @("--version");          Need = "Bắt buộc (20 trở lên)" },
    @{ Name = "npm";     Exe = "npm";    Args = @("--version");          Need = "Đi kèm Node" },
    @{ Name = "docker";  Exe = "docker"; Args = @("--version");          Need = "Bắt buộc (Docker Desktop)" },
    @{ Name = "compose"; Exe = "docker"; Args = @("compose", "version"); Need = "Đi kèm Docker Desktop" }
)

Write-Host "`n=== Công cụ ===" -ForegroundColor Cyan
foreach ($t in $tools) {
    # Bước 1: lệnh có nằm trong PATH không?
    $cmd = Get-Command $t.Exe -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $cmd) {
        Write-Host ("[THIẾU] {0,-8} -> {1}" -f $t.Name, $t.Need) -ForegroundColor Yellow
        continue
    }
    # Bước 2: chạy lệnh, đọc HẾT output rồi mới lấy dòng đầu
    # (cắt ngang pipeline có thể làm tiến trình bị dừng và trả mã lỗi giả).
    $cmdArgs = $t.Args
    $out = (& $cmd.Source @cmdArgs 2>&1 | Out-String).Trim() -split "`r?`n" | Select-Object -First 1
    if ($LASTEXITCODE -eq 0) {
        Write-Host ("[OK]   {0,-8} {1}" -f $t.Name, $out) -ForegroundColor Green
    } else {
        Write-Host ("[LỖI]  {0,-8} có lệnh nhưng chạy lỗi: {1}" -f $t.Name, $out) -ForegroundColor Red
    }
}

Write-Host "`n=== Docker đang chạy? ===" -ForegroundColor Cyan
$null = docker info --format "{{.ServerVersion}}" 2>$null
if ($LASTEXITCODE -eq 0) { Write-Host "[OK] Docker Engine đang chạy" -ForegroundColor Green }
else { Write-Host "[CHƯA] Hãy mở Docker Desktop rồi chạy lại" -ForegroundColor Yellow }

Write-Host "`n=== Dung lượng ổ đĩa ===" -ForegroundColor Cyan
Get-PSDrive -PSProvider FileSystem | Where-Object { $_.Used -ne $null } | ForEach-Object {
    $freeGB = [math]::Round($_.Free / 1GB, 1)
    $color = if ($freeGB -lt 20) { "Yellow" } else { "Green" }
    Write-Host ("{0}: còn trống {1} GB" -f $_.Name, $freeGB) -ForegroundColor $color
}
Write-Host "Gợi ý: cần ít nhất ~20 GB trống cho Docker + dữ liệu ảnh.`n"
