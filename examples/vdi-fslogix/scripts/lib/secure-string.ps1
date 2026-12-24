# ---- scripts/lib/secure-string.ps1: prepended by ssm_run when a script has "# requires: secure-string" ----
# PowerShell remoting, New-ADUser and Set-ADAccountPassword take a SecureString. The password is read from
# Secrets Manager on the instance at run time, so it only exists as plain text in memory, never in a file.
# ConvertTo-SecureString -AsPlainText is the only way to build a SecureString from that value, and
# PSScriptAnalyzer flags every use, so the call is kept in this one function with the reason stated.
function ConvertTo-SecureValue {
    [Diagnostics.CodeAnalysis.SuppressMessageAttribute('PSAvoidUsingConvertToSecureStringWithPlainText', '',
        Justification = 'The value comes from Secrets Manager at run time; a SecureString is required by the callers.')]
    param([Parameter(Mandatory)][string]$Plain)
    ConvertTo-SecureString $Plain -AsPlainText -Force
}
# ---- end of secure-string.ps1 ----
