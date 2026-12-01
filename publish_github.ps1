param(
    [string]$RepoName = "cartoon-studio",
    [string]$GitHubUser = "ctbtwyk9wt-jpg",
    [switch]$Private
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Host "[Ошибка] Git не найден. Установите: winget install Git.Git" -ForegroundColor Red
    exit 1
}

if (-not (Test-Path ".git")) {
    git init -b main
}

git add .
$status = git status --porcelain
if ($status) {
    git commit -m "Initial release: Cartoon Studio v2 (FastAPI + Ollama + FFmpeg)"
} else {
    Write-Host "Нет новых изменений для коммита." -ForegroundColor Yellow
}

if (Get-Command gh -ErrorAction SilentlyContinue) {
    $visibility = if ($Private) { "--private" } else { "--public" }
    Write-Host "Создаю репозиторий $GitHubUser/$RepoName через GitHub CLI и отправляю код..." -ForegroundColor Cyan
    gh repo create $RepoName $visibility --source=. --remote=origin --push
} else {
    $remoteUrl = "https://github.com/$GitHubUser/$RepoName.git"
    $existing = git remote
    if ($existing -contains "origin") {
        git remote set-url origin $remoteUrl
    } else {
        git remote add origin $remoteUrl
    }
    Write-Host "Отправляю код в $remoteUrl (убедитесь, что пустой репозиторий '$RepoName' создан на GitHub)..." -ForegroundColor Cyan
    git push -u origin main
}

Write-Host "Готово! Репозиторий опубликован: https://github.com/$GitHubUser/$RepoName" -ForegroundColor Green
