param([string]$Mensagem = "Atualizar OpenPeriferic")
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

function Invoke-CheckedCommand {
    param([string]$Programa, [string[]]$Parametros)
    & $Programa @Parametros
    if ($LASTEXITCODE -ne 0) { throw "Falha ao executar $Programa. Publicação interrompida." }
}

$login = 'euth006'
$repo = "$login/OpenPeriferic"
$url = "https://github.com/$repo.git"
if (-not (Test-Path -LiteralPath '.git')) {
    Invoke-CheckedCommand git @('init','-b','main')
}
if ((git branch --show-current) -ne 'main') { throw "Selecione a branch main." }
if ((git remote) -contains 'origin') {
    if ((git remote get-url --push origin) -ne $url) { throw "O destino origin difere de $url." }
} else {
    Invoke-CheckedCommand git @('remote','add','origin',$url)
}
$arquivos = @('PublicarAuto.cmd','publicar_auto.py','DiagnosticarDongle.cmd','DiagnosticarTeclado.cmd','.gitignore','.github/workflows/publicar.yml','publicar.ps1','Publicar.cmd','instalador.iss','main.py','requirements.txt','README.md','LICENSE','interface')
Invoke-CheckedCommand git (@('add','--') + $arquivos)
git diff --cached --quiet
if ($LASTEXITCODE -eq 1) {
    Invoke-CheckedCommand git @('-c',"user.name=$login",'-c',"user.email=$login@users.noreply.github.com",'commit','-m',$Mensagem)
} elseif ($LASTEXITCODE) { throw "Não foi possível verificar as alterações." }
Invoke-CheckedCommand git @('push','-u','origin','main')
Write-Output "Acompanhe os testes e o instalador em https://github.com/$repo/actions"
