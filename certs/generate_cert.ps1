# 生成支持 localhost、127.0.0.1 及本机局域网 IP 的自签名 HTTPS 证书
$ErrorActionPreference = "Stop"
$CertDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$OpenSSL = "D:\software\Git\usr\bin\openssl.exe"
if (-not (Test-Path $OpenSSL)) {
    $OpenSSL = (Get-Command openssl -ErrorAction Stop).Source
}

$LanIP = (Get-NetIPAddress -AddressFamily IPv4 |
    Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' -and $_.IPAddress -notlike '198.18.*' -and $_.PrefixOrigin -ne 'WellKnown' } |
    Select-Object -First 1 -ExpandProperty IPAddress)
if (-not $LanIP) { $LanIP = "127.0.0.1" }

$OpenSSLConf = Join-Path $CertDir "openssl_san.cnf"
@"
[req]
default_bits       = 2048
prompt             = no
default_md         = sha256
distinguished_name = dn
x509_extensions    = v3_req

[dn]
C  = CN
ST = Local
L  = Lab
O  = DocPlatform Web Security Lab
CN = localhost

[v3_req]
subjectAltName = @alt_names
basicConstraints = CA:FALSE
keyUsage = digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth

[alt_names]
DNS.1 = localhost
IP.1  = 127.0.0.1
IP.2  = $LanIP
"@ | Set-Content -Path $OpenSSLConf -Encoding ASCII

$KeyPath  = Join-Path $CertDir "server.key"
$CertPath = Join-Path $CertDir "server.crt"

& $OpenSSL req -x509 -nodes -days 365 -newkey rsa:2048 `
    -keyout $KeyPath -out $CertPath -config $OpenSSLConf

Write-Output "HTTPS 证书已生成:"
Write-Output "  Key : $KeyPath"
Write-Output "  Cert: $CertPath"
Write-Output "  SAN : localhost, 127.0.0.1, $LanIP"
