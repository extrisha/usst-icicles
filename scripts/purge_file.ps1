<#
.SYNOPSIS
    版权/隐私撤稿辅助脚本：打印使用 git filter-repo 彻底清理某个文件历史的精确步骤。
    为防止误操作，本脚本默认只输出核对信息与命令，不会自动改写 Git 历史或执行 force push。
.EXAMPLE
    pwsh -File scripts/purge_file.ps1 -RepoRelativePath "courses/公共基础/高等数学A1/试卷/example.pdf"
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$RepoRelativePath
)

$normalized = $RepoRelativePath.Replace('\', '/').TrimStart('/')
if ([string]::IsNullOrWhiteSpace($normalized)) {
    Write-Error "路径不能为空。"
    exit 1
}

Write-Host "=== usst-icicles 版权/隐私撤稿清理指引 ===" -ForegroundColor Yellow
Write-Host "目标文件: $normalized"
Write-Host ""
Write-Host "1. 确认已安装 git-filter-repo（可用 pip/uv 或 scoop 安装）：" -ForegroundColor Cyan
Write-Host "   git filter-repo --version"
Write-Host ""
Write-Host "2. 建议在全新裸克隆中执行清理，避免污染本地工作区：" -ForegroundColor Cyan
Write-Host "   git clone --mirror https://github.com/extrisha/usst-icicles.git usst-icicles-purge.git"
Write-Host "   cd usst-icicles-purge.git"
Write-Host "   git filter-repo --invert-paths --path `"$normalized`""
Write-Host ""
Write-Host "3. 如该文件在 course.json 的 fileMeta / externalResources 中有登记，请同步删除对应条目并提交。" -ForegroundColor Cyan
Write-Host ""
Write-Host "4. 核对无误后强推到远端，并在 GitHub Actions 手动触发 Deploy workflow 刷新 Cloudflare Pages 缓存：" -ForegroundColor Cyan
Write-Host "   git push --force --all"
Write-Host "   git push --force --tags"
Write-Host ""
Write-Host "5. 若该文件托管于 GitHub Releases，请直接在对应 Release 页面删除该资产。" -ForegroundColor Cyan
