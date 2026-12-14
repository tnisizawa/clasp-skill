# PowerShell の push 前確認

| 入口 | 用途 |
|---|---|
| `Test-ClaspPreflight`（下記） | 選択configのmanifest・scopeを読み取り確認 |
| `run_clasp_push.py` | named userを解決してpush |

引数の正本は `python <skill-home>/scripts/run_clasp_push.py --help`。
native `clasp --help` で `--project` があることも確認する（確認済み: 3.3.0）。
非対応なら停止し、設定の一時入替へ自動で切り替えない。

設定ファイルは表示せず変数へ読み込む。下の関数を定義し、承認済み環境のconfigと、
プロジェクト仕様で定めたscope配列を渡す。scopeの順序・重複は比較結果に影響しない。

```powershell
function Test-ClaspPreflight {
  param(
    [Parameter(Mandatory)][string]$ConfigPath,
    [Parameter(Mandatory)][AllowEmptyCollection()][string[]]$ExpectedScopes
  )
  try {
    $ClaspConfigPath = (Resolve-Path -LiteralPath $ConfigPath -ErrorAction Stop).Path
    $ClaspConfig = Get-Content -LiteralPath $ClaspConfigPath -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop
    $ClaspRootDir = if ($ClaspConfig.srcDir) { $ClaspConfig.srcDir } elseif ($ClaspConfig.rootDir) { $ClaspConfig.rootDir } else { '.' }
    $ClaspSourceRoot = Join-Path (Split-Path -Parent $ClaspConfigPath) $ClaspRootDir
    $ClaspManifestPath = Join-Path $ClaspSourceRoot 'appsscript.json'
    $ClaspManifest = Get-Content -LiteralPath $ClaspManifestPath -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop
    $ClaspExpected = @($ExpectedScopes | Sort-Object -Unique)
    $ClaspActual = @($ClaspManifest.oauthScopes | Sort-Object -Unique)
    # 空集合同士も比較できるよう、両集合に同じsentinelを加える。
    $ClaspScopeDiff = @(Compare-Object -ReferenceObject (@('') + $ClaspExpected) -DifferenceObject (@('') + $ClaspActual))
  } catch {
    throw 'clasp preflight: config or manifest could not be read or compared'
  }
  $ClaspSummary = [pscustomobject]@{
    RootDirConfigured = [bool]($ClaspConfig.srcDir -or $ClaspConfig.rootDir)
    ManifestPath = $ClaspManifestPath
    ScopesMatch = ($ClaspScopeDiff.Count -eq 0)
    TimeZoneJapan = ($ClaspManifest.timeZone -eq 'Asia/Tokyo')
  }
  $ClaspSummary
  if (-not $ClaspSummary.ScopesMatch) { throw 'clasp preflight: OAuth scope mismatch' }
  if (-not $ClaspSummary.TimeZoneJapan) { throw 'clasp preflight: expected Asia/Tokyo' }
}
```

```powershell
# ExpectedScopes は例。プロジェクトの仕様に合わせる。
Test-ClaspPreflight -ConfigPath '.clasp.json' -ExpectedScopes @('https://www.googleapis.com/auth/spreadsheets')
```

失敗時はpushへ進まず、仕様とmanifestを照合する。関数は設定・scopeを書き換えない。
認証は `SKILL.md` のnamed-user確認も実施する。認証の生JSON・プロジェクト一覧を出力せず、
取得した値を変数内で照合して結果だけ報告する。
別tool callでは関数・変数は引き継がれないため、そのcallでも選択configを明示する。
補助HTTP診断の変数も `$ResponseHost` のようにし、予約変数 `$Host` を使わない。
