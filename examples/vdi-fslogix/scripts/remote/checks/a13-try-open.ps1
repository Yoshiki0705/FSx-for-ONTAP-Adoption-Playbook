# A-13. Runs on a second client (Rdsh02) while hold-open.ps1 runs on Rdsh01 (which holds
# hold-RDSH01.txt on win-home and ontap-home open for write, sharing read only). Tries to open the same
# files for write and for read, and prints what each service returned.
$ErrorActionPreference = 'Continue'
$holder = if ($Arg.Holder) { $Arg.Holder } else { 'RDSH01' }
foreach ($n in 'win-home', 'ontap-home') {
    $p = "\\$($Cfg.Domain)\dfs\$n\hold-$holder.txt"
    foreach ($mode in @(@{ a = 'Write'; s = 'ReadWrite' }, @{ a = 'Read'; s = 'ReadWrite' })) {
        try {
            $h = [IO.File]::Open($p, 'Open', $mode.a, $mode.s); $h.Close()
            "{0} open for {1}: allowed" -f $n, $mode.a
        } catch { "{0} open for {1}: refused ({2})" -f $n, $mode.a, $_.Exception.InnerException.Message }
    }
}
