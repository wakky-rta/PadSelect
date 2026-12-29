#requires -Version 7.0
# SPDX-License-Identifier: GPL-2.0-only
# One local, read-only snapshot. Does not start QUsb2Snes or any game.
[CmdletBinding()]
param([ValidateRange(1,65535)][int]$Port = 23074)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$socket = [System.Net.WebSockets.ClientWebSocket]::new()
$socket.Options.Proxy = $null
function Send-PadMessage {
    param([ValidateSet('DeviceList','Attach','Info','GetAddress')][string]$Action,
          [string[]]$Items = @(), [ValidateSet('SNES','CMD')][string]$Space = 'SNES')
    $msg = @{Opcode=$Action; Space=$Space; Operands=@($Items)} | ConvertTo-Json -Compress
    $buffer = [System.ArraySegment[byte]]::new([System.Text.Encoding]::UTF8.GetBytes($msg))
    $timer = [System.Threading.CancellationTokenSource]::new(7000)
    try {
        $null = $socket.SendAsync($buffer, [System.Net.WebSockets.WebSocketMessageType]::Text,
                                $true, $timer.Token).GetAwaiter().GetResult()
    } finally { $timer.Dispose() }
}
function Receive-PadMessage {
    param([int]$Length = 0)
    $timer = [System.Threading.CancellationTokenSource]::new(12000)
    $buffer = [byte[]]::new(4096)
    $received = [System.IO.MemoryStream]::new()
    try {
        do {
            $part = $socket.ReceiveAsync([System.ArraySegment[byte]]::new($buffer), $timer.Token).GetAwaiter().GetResult()
            $expected = if ($Length) { 'Binary' } else { 'Text' }
            if ($part.MessageType.ToString() -ne $expected -or $part.Count -eq 0) { throw '応答の種類が異なります。' }
            $received.Write($buffer,0,$part.Count)
            if ($received.Length -gt 65536 -or ($Length -and $received.Length -gt $Length)) { throw '応答が長すぎます。' }
        } until ($part.EndOfMessage -and ($Length -eq 0 -or $received.Length -eq $Length))
        if ($Length) { return ,$received.ToArray() }
        $obj = [System.Text.Encoding]::UTF8.GetString($received.ToArray()) | ConvertFrom-Json
        if ($obj.Results -isnot [array]) { throw 'Results が配列ではありません。' }
        foreach ($item in $obj.Results) { if ($item -isnot [string]) { throw '応答の形式が異なります。' } }
        return $obj.Results
    } finally { $timer.Dispose(); $received.Dispose() }
}
function Read-PadRegion {
    param([string]$Address, [int]$Length, [string]$Space = 'SNES')
    Send-PadMessage GetAddress @($Address,$Length.ToString('X')) $Space
    return ,(Receive-PadMessage $Length)
}
function ConvertTo-PadHex([byte[]]$Data) {
    return [System.BitConverter]::ToString($Data).Replace('-','')
}
function Get-PadWord([byte[]]$Data, [int]$Offset) {
    return ([int]$Data[$Offset] + 256*[int]$Data[$Offset+1])
}
function Read-PadBlob {
    param([int]$Address, [int]$Length)
    $result = [byte[]]::new($Length)
    for ($i=0; $i -lt $Length; $i+=256) {
        $n=[Math]::Min(256,$Length-$i)
        $part=Read-PadRegion (($Address+$i).ToString("X6")) $n
        [Array]::Copy($part,0,$result,$i,$n)
    }
    return ,$result
}
# Generated using the unmodified v3.1 release and the shipped delta.
$payloadLen = 472
$stockSHA = '22fec3bc784546d70e79696b405d950aff355b6f429f266ceacffe0cc2e5ba02'
$legacySHA = 'df63f079bc0b7b4d1fe452c3eaa790c0e5db8c879d3e078d6f91cc951c44eeb2'
$newSHA = '0fe931755e92b45b4fb223c261bfce27ec1ade97668525abcff57df896652a6e'
$checks = @(
    'C0A431:00F5C1:00F5C1:E4C5C1',
    'C0B22A:2226F5C1:2216F5C1:AF1210FE',
    'C0B3A0:2263F5C1:224DF5C1:AF1210FE',
    'C1C675:4CBCF6:4C67F6:688009',
    'C1C6A8:4C24F6EA:4CCFF5EA:AFE407FF',
    'C0FF06:4AC6C1:4AC6C1:4AC6C1',
    'C0B296:AFE207FF:AFE207FF:AFE207FF',
    'C0BAA3:AFE207FF:AFE207FF:AFE207FF'
)
$rc = 1
try {
    Write-Output "PadSelect v0.1.1 | Mk.III | 読み取り専用 | 127.0.0.1:$Port"
    $timer = [System.Threading.CancellationTokenSource]::new(6000)
    try { $null = $socket.ConnectAsync([uri]"ws://127.0.0.1:$Port/", $timer.Token).GetAwaiter().GetResult() }
    finally { $timer.Dispose() }
    Send-PadMessage DeviceList
    $devices = @(Receive-PadMessage | Where-Object { $_ -match 'SD2SNES|FXPAK' })
    if ($devices.Count -ne 1) { throw 'SD2SNES / FXPAK を1台だけ接続してください。' }
    Send-PadMessage Attach @($devices[0])
    Send-PadMessage Info
    $info = @(Receive-PadMessage)
    if ($info.Count -lt 3 -or $info[0].Trim() -ne '3.1') { throw '対象の USB バージョン 3.1 を確認できません。' }
    $nb = Read-PadRegion FF41C0 512
    if ((ConvertTo-PadHex $nb[0..5]) -ne '4E4202020002' -or $nb[26] -or
        (ConvertTo-PadHex $nb[160..163]) -ne '332E3100' -or $nb[29] -or ($nb[6] -band 0x69)) {
        throw '通常のオフライン練習用ゲームを起動した状態で確認してください。'
    }
    $id = Read-PadRegion 2BC0 8 CMD
    if ((ConvertTo-PadHex $id[0..2]) -ne '53AC03') { throw '本体の識別値を確認できません。' }
    $board=$id[4] -band 15
    if ($board -notin 1,2) { throw 'Mk.III を確認できません。' }
    Write-Output ('MK3_BOARD='+$board)
    $marker=ConvertTo-PadHex (Read-PadRegion C1F516 16)
    $init=ConvertTo-PadHex (Read-PadRegion C0B22A 4)
    $abi=$marker -eq '5032534C4F5430310028002100240022' -and $init -eq '2226F5C1'
    Write-Output ('C1F516='+$marker+'  C0B22A='+$init)
    $payload=Read-PadBlob 0xC1F500 $payloadLen
    $sha=[System.Security.Cryptography.SHA256]::Create()
    try {
        $code=ConvertTo-PadHex ($sha.ComputeHash($payload))
        $v01=ConvertTo-PadHex ($sha.ComputeHash($payload,0,387))
    } finally { $sha.Dispose() }
    $stock=$code -eq $stockSHA
    $legacy=$v01 -eq $legacySHA -and (ConvertTo-PadHex $payload[387..($payloadLen-1)]) -match '^0+$' 
    $current=$code -eq $newSHA -and $abi
    foreach ($entry in $checks) {
        $pair=$entry.Split(':')
        $actual=ConvertTo-PadHex (Read-PadRegion $pair[0] ($pair[1].Length/2))
        $stock=$stock -and $actual -eq $pair[3]
        $legacy=$legacy -and $actual -eq $pair[2]
        $current=$current -and $actual -eq $pair[1]
        if ($pair[0] -eq 'C0B22A' -and $actual -ne $init) { throw '読み取り中に初期化命令が変化しました。' }
    }
    if ((ConvertTo-PadHex $payload[22..37]) -ne $marker) { throw '読み取り中に識別情報が変化しました。' }
    $profile=if ($current) {'0.1.1'} elseif ($legacy) {'0.1.0'} elseif ($stock) {'STOCK'} else {'UNKNOWN'}
    Write-Output ('PADSELECT_VERSION='+$profile+'  CODE_SHA256='+$code)
    if (!$current) {
        Write-Output 'PADSELECT_SLOT=UNAVAILABLE'
        if ($stock) { throw '公式v3.1の変更対象領域と一致。PadSelectは適用されていません。' }
        if ($legacy) { throw '旧版 v0.1.0 です。ON: 2P でのPCからの番号変更・復帰には未対応です。' }
        throw '常駐コードまたは変更位置が不明です。2領域だけでは対応を証明できません。'
    }
    $cfg = Read-PadRegion FF0100 512
    $ctrl = Read-PadRegion FE1000 20
    $hook = ConvertTo-PadHex (Read-PadRegion 2A18 4 CMD)
    $gates = Read-PadRegion FF0710 16
    $ajr = (Read-PadRegion F90700 1)[0] -band 1
    $beforePads = Read-PadRegion FF07E2 4
    $menuKey = Get-PadWord (Read-PadRegion FF0704 2) 0
    $ra = ConvertTo-PadHex (Read-PadRegion FF0364 2)
    $diag = Read-PadRegion FF0C00 4
    $published = Get-PadWord (Read-PadRegion 2BF0 2 CMD) 0
    $pads = Read-PadRegion FF07E2 4
    $after = Read-PadRegion FF41C0 512
    $end = Read-PadRegion FE1000 20
    $e = Read-PadRegion FF0100 512
    $g2 = Read-PadRegion FF0710 16
    # Input words and history may change each frame. Only compare stable state.
    $ci = (0..5)+(12,13)+(15..19)
    $gi = 0,2,3,4,6,8,9,11,15
    if ((ConvertTo-PadHex $after[0..449]) -ne (ConvertTo-PadHex $nb[0..449]) -or
        (ConvertTo-PadHex $end[$ci]) -ne (ConvertTo-PadHex $ctrl[$ci]) -or
        (ConvertTo-PadHex $e) -ne (ConvertTo-PadHex $cfg) -or
        (ConvertTo-PadHex $gates[$gi]) -ne (ConvertTo-PadHex $g2[$gi]) -or
        (ConvertTo-PadHex (Read-PadRegion C1F516 16)) -ne $marker -or
        (ConvertTo-PadHex (Read-PadRegion C0B22A 4)) -ne $init -or
        (ConvertTo-PadHex (Read-PadRegion 2A18 4 CMD)) -ne $hook) { throw '読み取り中に状態が変わりました。' }
    Write-Output 'PADSELECT_SLOT=P2SLOT01'
    $mode=$cfg[0xA3]; $tag=$cfg[0xB8]; $dual=$cfg[0x1D3]; $witness=$cfg[0x13F]
    $request=Get-PadWord $ctrl 0
    $slot=$ctrl[15] -band 127
    $saveKey=Get-PadWord $ctrl 2
    $loadKey=Get-PadWord $ctrl 4
    $slotKey=Get-PadWord $ctrl 16
    $pad2=Get-PadWord $pads 2
    Write-Output ('CFG+A3={0:X2}  TAG={1:X2}  FF023F={2:X2}  CS_CTRL={3:X2}  PAD2_EN={4}  AJR={5}  2A18={6}' -f $mode,$tag,$witness,$ctrl[18],$dual,$ajr,$hook)
    Write-Output ('REQ={0:X4}  STATE={1:X4}  LOAD_FLAG={2:X2}  SOURCE={3:X4}  PAD2={4:X4}  2BF0={5:X4}' -f $request,(Get-PadWord $ctrl 12),$ctrl[19],(Get-PadWord $pads 0),$pad2,$published)
    if (!$pad2) { Write-Output 'PAD2=0000 は無入力です。2P未接続と接続中の無操作は区別できません。' }
    Write-Output ('ゲーム中のボタン操作={0}  メニュー={1}  ステートスロット={2}  選択={3}  SDマスク={4:X2}  常駐={5}' -f $cfg[18],$gates[0],$cfg[0xA5],$slot,$gates[6],$gates[11])
    Write-Output ('保存={0:X4}  読込={1:X4}  スロットキー={2:X4}  メニューキー={3:X4}' -f $saveKey,$loadKey,$slotKey,$menuKey)
    if ($cfg[17] -ne 1 -or !($nb[6] -band 2) -or !($id[3] -band 1)) { throw 'ゲーム中フックが有効ではありません。' }
    if ($dual -gt 1 -or $cfg[18] -gt 1 -or $cfg[0xA5] -gt 1) { throw 'ボタン・2P・スロットの設定値が不正です。' }
    if ($cfg[0x13D] -ne $gates[0] -or $gates[0] -gt 1) { throw 'ゲーム中メニューの設定が一致しません。' }
    if (!$ctrl[18]) {
        Write-Output 'STATE_PORT=OFF  ステート操作 OFF または対象外です。'
        Write-Output 'PC_2P_SETTINGS=CHECK'
        $rc=0
    } else {
        if ($request -eq 0x0101) {
            if ($mode -eq 5 -and $ctrl[18] -eq 5 -and $dual -eq 1 -and !$tag -and !$witness -and
                $hook -eq '224AC6C1' -and $ajr -and !$pad2 -and $cfg[0xA5] -and $slotKey -eq 0x2000 -and
                $saveKey -eq 0x1010 -and $loadKey -eq 0x1020 -and $menuKey -eq 0x4230 -and
                $ctrl[15] -in 1,2,3,4) {
                $direction = @('', '上', '右', '下', '左')[$slot]
                Write-Output '2P は未接続のままで構いません。1P がマウスなら、触れずに少し待ってください。'
                Write-Output ("1P が通常パッドなら、ゲーム操作に影響しない場面で現在の{0}番に対応する Select＋{1} を一度押して離してください。" -f $slot,$direction)
            }
            throw '初期化前です。実機でゲームを進め、手を離して再確認してください。'
        }
        if ($request -or (Get-PadWord $ctrl 12) -or ($ctrl[15] -band 128)) { throw '処理中または状態不明です。' }
        if ($mode -ne $ctrl[18]) { throw 'CFG と制御値が一致しません。' }
        $p2=$mode -eq 1 -and $tag -eq 0xA5 -and $witness -eq 2 -and $dual -eq 1
        if ($p2) {
            if ($hook -ne '224AC6C1') { throw '2Pの入力経路を確認できません。' }
            Write-Output 'STATE_PORT=2P  ON: 2P の実行時設定と入力経路を確認しました。'
            if (!$ajr) { throw 'ゲーム側のパッド自動読取が無効です。2P限定操作は使用できません。' }
        } elseif ($tag -or $witness) { throw 'TAG、FF023F、2P設定が一致しません。' }
        elseif ($mode -eq 3) { Write-Output 'STATE_PORT=1P  ON: 1P です。' }
        elseif ($mode -eq 5 -and !$dual) { Write-Output 'STATE_PORT=DISABLED  ON: 2P かつ2P設定 OFF のため、両ポートのステート操作が無効です。' }
        elseif ($mode -eq 1) { Write-Output 'STATE_PORT=ON  従来の ON です。1Pからも操作できます。' }
        else { throw '制御値が想定と異なります。' }

        # Compare the in-game settings for the specific ON: 2P / both PC selectors=2P workflow.
        # No transfer, slot change, write or direct action is attempted.
        $issues=[System.Collections.Generic.List[string]]::new()
        if (!$p2) { $issues.Add('実機のステート設定が ON: 2P ではありません。') }
        if ($cfg[18] -or $gates[0]) {
            Write-Output '制限対象はステート操作です。その他の有効なショートカットは1Pから発動する場合があります。'
        }
        if (!$cfg[18] -or !$gates[0]) {
            $issues.Add('PC直接操作には「ゲーム中のボタン操作」と「ゲーム中メニュー」が両方 ON である必要があります。物理2Pの利用とは条件が異なります。')
        }
        if (!$cfg[0xA5]) { $issues.Add('ステートスロットを ON にしてください。') }
        if ($saveKey -eq 0x0050 -and $loadKey -eq 0x0060) {
            Write-Output '物理パッドの割り当ては X＋R で保存、X＋L で読込です。'
        }
        if ($saveKey -ne 0x1010 -or $loadKey -ne 0x1020 -or $slotKey -ne 0x2000) {
            $issues.Add('PC直接操作は標準の Start＋R、Start＋L、Select＋方向のみ対応です。')
        }
        if ($menuKey -ne 0x4230 -or (Get-PadWord $cfg 0x147) -ne 0x4230) {
            $issues.Add('メニューキーは標準設定（4230）が必要です。')
        }
        if (($nb[6] -band 4) -or $gates[4]) { $issues.Add('Super FX はPC直接操作の対象外です。') }
        if (($id[3] -band 0x14) -or $gates[2] -or $gates[3] -or $gates[8] -or $gates[9] -or $gates[15]) {
            $issues.Add('通常コアと対応フックの組合せを確認できません。')
        }
        if ($ra -ne '0100' -or !($nb[24] -band 1) -or ($nb[6] -band 16) -or
            (ConvertTo-PadHex $nb[448,449]) -eq '4853') {
            $issues.Add('RetroAchievements を ON、Hardcore を OFF にし、実績ホストを終了してください。')
        }
        if ($slot -notin 1,2,3,4 -or $gates[6] -gt 15 -or $gates[11] -gt 4 -or
            ($gates[11] -eq 4 -and !($gates[6] -band 8))) { $issues.Add('選択番号・SDマスク・常駐番号を再確認してください。') }
        $last=Get-PadWord $diag 2
        $selected=0,0x2800,0x2100,0x2400,0x2200
        if ($diag[1] -or $ctrl[19] -notin 0,1,0x55 -or
            ($ctrl[19] -eq 0x55 -and $last -and ($slot -gt 4 -or $last -ne $selected[$slot]))) {
            $issues.Add('ロードフラグまたは直前の処理記録を確認できません。')
        }
        $cur=Get-PadWord $end 8
        if ($published -notin 0,1,0x11,0x21 -or (ConvertTo-PadHex $pads) -ne '00000000' -or
            (ConvertTo-PadHex $beforePads) -ne '00000000' -or
            ($cur -band 0x1010) -eq 0x1010 -or ($cur -band 0x1020) -eq 0x1020) {
            $issues.Add('入力の待機状態を確認できません。実機のパッドやマウスから手を離してください。')
        }
        if ($issues.Count) {
            Write-Output 'PC_2P_SETTINGS=CHECK'
            foreach ($reason in $issues) { Write-Output ('  ・'+$reason) }
        } else {
            Write-Output 'PC_2P_SETTINGS=MATCH'
            Write-Output 'PC側は「保存・ロード」「番号変更・復帰」ともに 2P。実機のゲーム中メニューは閉じてください。'
        }
        Write-Output 'PCの直接操作は Savestate2snes Plus31 側でも診断してください。F9 は SD の4番を上書きします。'
        $rc=0
    }
    Write-Output '読取終了。各設定の確認のみで、実機での動作や上書き可否は判定していません。'
} catch { Write-Output ('STOP / ' + $_.Exception.Message) }
finally { $socket.Dispose() }
exit $rc
