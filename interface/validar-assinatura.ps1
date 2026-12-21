param([Parameter(Mandatory)][string]$Arquivo)
$ErrorActionPreference = 'Stop'
if ([string]::IsNullOrWhiteSpace($env:SIGNPATH_PUBLISHER)) {
    throw 'Configure SIGNPATH_PUBLISHER com o nome do titular do certificado.'
}
$assinatura = Get-AuthenticodeSignature -LiteralPath $Arquivo
if ($assinatura.Status -ne 'Valid' -or !$assinatura.TimeStamperCertificate) {
    throw "Assinatura ou carimbo de tempo inválido em $Arquivo ($($assinatura.Status))."
}
$titular = $assinatura.SignerCertificate.GetNameInfo(
    [System.Security.Cryptography.X509Certificates.X509NameType]::SimpleName, $false)
if ($titular -ne $env:SIGNPATH_PUBLISHER) {
    throw "Titular inesperado em $Arquivo ($titular)."
}
