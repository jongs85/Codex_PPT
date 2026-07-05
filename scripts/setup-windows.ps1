# ytvision 설치 스크립트 (Windows PC용)
# 사용법: PowerShell에서 저장소 루트 디렉토리로 이동 후
#   powershell -ExecutionPolicy Bypass -File scripts\setup-windows.ps1
$ErrorActionPreference = "Stop"

Set-Location (Join-Path $PSScriptRoot "..")

Write-Host "=== ytvision Windows 설치 ===" -ForegroundColor Cyan

# 1. Python 3.10+ 확인
function Find-Python {
    $candidates = @(
        @{ cmd = "py";      args = @("-3") },
        @{ cmd = "python";  args = @() },
        @{ cmd = "python3"; args = @() }
    )
    foreach ($c in $candidates) {
        if (Get-Command $c.cmd -ErrorAction SilentlyContinue) {
            $check = & $c.cmd @($c.args + @("-c", "import sys; print(1 if sys.version_info >= (3,10) else 0)")) 2>$null
            if ($check -eq "1") { return $c }
        }
    }
    return $null
}

$py = Find-Python
if ($null -eq $py) {
    Write-Host "Python 3.10 이상이 필요합니다." -ForegroundColor Yellow
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        Write-Host "winget으로 Python을 설치합니다..."
        winget install --id Python.Python.3.12 -e --accept-source-agreements --accept-package-agreements
        Write-Host "설치가 끝났습니다. 새 PowerShell 창을 열고 이 스크립트를 다시 실행해 주세요." -ForegroundColor Yellow
        exit 0
    } else {
        Write-Host "https://www.python.org/downloads/ 에서 Python을 설치한 뒤 다시 실행해 주세요."
        Write-Host "(설치 시 'Add python.exe to PATH' 체크 필수)"
        exit 1
    }
}
$version = & $py.cmd @($py.args + @("--version"))
Write-Host "Python: $version"

# 2. ffmpeg/ffprobe 확인 — claude-real-video의 장면 전환 감지에 필요
$needFfmpeg = -not ((Get-Command ffmpeg -ErrorAction SilentlyContinue) -and (Get-Command ffprobe -ErrorAction SilentlyContinue))
if ($needFfmpeg) {
    Write-Host "ffmpeg가 필요합니다." -ForegroundColor Yellow
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        Write-Host "winget으로 ffmpeg를 설치합니다..."
        winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements
        Write-Host "ffmpeg 설치 완료. PATH 반영을 위해 설치가 끝난 뒤 새 PowerShell 창에서 사용하세요." -ForegroundColor Yellow
    } else {
        Write-Host "https://www.gyan.dev/ffmpeg/builds/ 에서 ffmpeg를 설치하고 PATH에 추가한 뒤 다시 실행해 주세요."
        exit 1
    }
} else {
    Write-Host "ffmpeg: OK"
}

# 3. 가상환경 생성 및 설치
if (-not (Test-Path ".venv")) {
    & $py.cmd @($py.args + @("-m", "venv", ".venv"))
}
& ".\.venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
& ".\.venv\Scripts\pip.exe" install -e . --quiet
Write-Host "패키지 설치 완료 (claude-real-video 포함)"

# 4. .env 준비
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host ""
    Write-Host "⚠️  .env 파일이 생성되었습니다. Anthropic API 키를 입력해 주세요:" -ForegroundColor Yellow
    Write-Host "    notepad .env   (ANTHROPIC_API_KEY=sk-ant-... 형태로 입력)"
}

Write-Host ""
Write-Host "=== 설치 완료 ===" -ForegroundColor Green
if ($needFfmpeg) {
    Write-Host "※ ffmpeg를 방금 설치했다면 반드시 새 PowerShell 창을 열고 사용하세요." -ForegroundColor Yellow
}
Write-Host "사용법:"
Write-Host '  .\.venv\Scripts\Activate.ps1'
Write-Host '  ytvision "https://www.youtube.com/watch?v=..."'
Write-Host ""
Write-Host "가상환경 활성화 없이 바로 쓰려면:"
Write-Host '  .\.venv\Scripts\ytvision.exe "https://www.youtube.com/watch?v=..."'
