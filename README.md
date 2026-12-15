# BGT60TR13C Breathing

Infineon の 60 GHz レーダーで、座っている人の胸の動きを非接触で記録する研究用ツールです。macOS / Windows 用の簡易計測アプリと、別の実験プログラムから使える Python モジュールを収録しています。shinkokyu-radar や 79 GHz レーダー、クラウドのアカウントは不要です。

## 1. アプリで試す

[最新版のダウンロード](https://github.com/Suke-go/bgt60tr13c-breathing/releases/latest) の **Assets** から以下の ZIP を選びます。Python のインストールは不要です。

| 環境 | ファイル |
|---|---|
| Mac（Apple Silicon、M1 以降） | `BGT60-Breathing-macos-arm64.zip` |
| Mac（Intel） | `BGT60-Breathing-macos-x64.zip` |
| Windows（x64） | `BGT60-Breathing-windows-x64.zip` |

1. ZIP を展開し、Mac では `BGT60-Breathing.app` をアプリケーションフォルダに移して開きます。Windows では `_internal` フォルダを残したまま、隣の `BGT60-Breathing.exe` を開きます。
2. **デモ** を押します。基板なしでオフラインでも試せます。約10秒で波形が現れ、数周期後に毎分15回前後を表示します。
3. **停止** を押して **フォルダを開く** で保存結果を確認します。保存先は開始前に変更できます。

Mac 版は開発者証明書での署名・Apple の公証を行っていません。Windows 版も未署名です。初回起動時に OS が確認を求める場合があります。配布元と SHA256SUMS.txt を確認してください。各 OS の CI では ZIP を展開し、デモの記録と OpenOCD の起動を検証します。v0.2.0 での USB 実測は未検証です。

### Python から詳細グラフを表示する場合

![模擬信号を表示した画面。上段に胸の変位、下段に距離ごとの反射](examples/demo.png)

上の図は毎分15回、距離約61 cmに設定した**模擬信号**です。実測では呼吸以外の動きも映ります。呼吸数は周期的な体動からの推定値です。医療用の測定精度は検証していません。

ソースから使う場合は Python 3.11（Tk 同梱）を用意してください。Mac ではターミナルで次を実行します。

```sh
git clone https://github.com/Suke-go/bgt60tr13c-breathing.git
cd bgt60tr13c-breathing
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[app]"
python -m csk_radar --demo --plot
```

上記の最終行を `python -m csk_radar.desktop` にすると、配布アプリと同じ画面が開きます。

Windows で Python 3.11（64 bit、Tk 同梱）と Git を用意し、PowerShell で次のコマンドを実行します。GitHub から ZIP をダウンロードして展開した場合は、展開先のフォルダで `demo.cmd` をダブルクリックするだけです。

```powershell
git clone https://github.com/Suke-go/bgt60tr13c-breathing.git
cd bgt60tr13c-breathing
.\demo.cmd
```

初回は `setup.cmd` が専用の仮想環境を作り、依存パッケージを取得します。10秒ほどで波形が現れ、数周期後に毎分15回前後と出れば正常です。ウィンドウを閉じると終了します。デモは USB 機器にアクセスしません。

## 2. 実機で測る

### 対応する構成

- [XENSIV Connected Sensor Kit](https://www.infineon.com/assets/row/public/documents/30/45/infineon-xensiv-connected-sensor-kit-csk-productbrief-en.pdf) の **KIT_CSK_BGT60TR13C**。CYSBSYSKIT-DEV-01（CY8C624AFNI-S2D43）に BGT60TR13C Wing を搭載した構成で確認しました。
- KitProg3 の USB-UART と CMSIS-DAP が使えるデータ通信用 USB ケーブル。DPS368 は使いません。
- 初回実測ではインターネット接続と OS 標準の curl を使います。

**起動プログラムに依存します。** 動作確認機は既存ファームが CPU クロック、SCB10 の UART（115200 bps）、ピンを初期化する構成です。購入直後の全キットで同じ動作をするかは未確認です。互換性の条件と起動手順は [csk_radar/data/load.tcl](csk_radar/data/load.tcl) にあります。起動ファームやバックアップは同梱していません。

「実測を開始」と `start.cmd`、 `--load` は対象の基板をリセットして、実行中の処理を中断します。取得プログラムは RAM で実行し、フラッシュに書き込みません。KitProg3 の識別情報だけでは Wing の種類を判別できないため、対象の基板を確認してから実行してください。

### 操作

1. shinkokyu-radar やシリアルモニターを閉じ、対象の基板を KitProg3 側から PC に接続します。
2. BGT60TR13C のチップ面を胸の正面に向け、40〜70 cm 離して固定します。キーボードを使う場合は手や腕が間に入らない高さにします。
3. **再検索** を押して対象のポートを選び、**実測を開始** を押します。初回に OpenOCD とレーダー設定を取得し、SHA-256 を照合します。以降は端末内のキャッシュを使います。
4. 30秒ほど静かに座ります。直近30秒の変位推定と検出距離を確認し、胸までの距離と比べて向きを調整します。
5. **停止** を押します。通常終了時はレーダーを停止し、PC の応答が途絶えた場合も約15秒で取得を停止します。USB を抜き差しすると元のプログラムが起動します。

### コマンドで時間やポートを指定する

Mac は上記の仮想環境を有効にして実行します。`--port` には一覧に出たデバイス名を指定します。

```sh
python -m csk_radar --list
python -m csk_radar --load --plot --port /dev/cu.usbmodemXXXX --seconds 60
```

Windows はソースのフォルダで実行します。

```powershell
.\setup.cmd
.\.venv\Scripts\python.exe -m csk_radar --list
.\start.cmd --port COM12 --seconds 60
```

COM12 は例です。`--list` に表示されたポートに置き換えます。単一の KitProg3 なら `--port` を省けます。画面を開かずに計測する場合は、以下を使います。

```powershell
.\.venv\Scripts\python.exe -m csk_radar --load --seconds 60 --output recordings
```

| 表示 | 意味と対処 |
|---|---|
| collecting | 計測開始後または欠測後の約10秒間、データを蓄積中 |
| no target / weak motion | 近距離に十分な反射がない、または動きが小さい。高さと角度を確認 |
| clipped | 信号が飽和。近すぎる反射物を避ける |
| motion / uncertain | 体動が多い、周期が不明瞭、または有効周期が不足。しばらく静かに待つ |
| periodic | 周期的な動きが見えている。推定した毎分回数を表示 |

## 3. 記録を読み出す

配布アプリの既定の保存先は `~/Documents/BGT60 Breathing/` です。実測は `live_日時/`、デモは `demo_日時/` に保存します。コマンド版では実行ディレクトリの `recordings/live_日時/` に保存します。デモは `demo_日時/` に分かれます。計測データを外部に送信する処理はありません。

| ファイル | 内容 |
|---|---|
| frames.bin | 検査を通ったパケット。1受信、1フレーム512点。8チャープの平均後の12ビットADC値 |
| times.csv | フレーム連番、基板の32ビットカウンター、PC受信時刻、累積CRCエラー数 |
| estimates.csv | 約1秒ごとの判定、距離、変位幅、規則性、体動、呼吸数と周期。判定が不確かなときは呼吸数が空欄 |
| meta.json | 実機とデモの区別、フレーム周波数、データ形式 |
| signal.png | `--plot` でグラフを開いたまま終了したときの最終画面 |

10秒以上の連続記録を CSV に展開する例です。Python 環境が必要です。Windows の以下の例はコマンド版の最新の実測フォルダを選びます。配布アプリで保存した場合は、Mac でも Windows でも `python -m csk_radar.export "実測フォルダのパス" --distance 0.48` が使えます。`--distance` は実際の胸までの距離（m）に合わせます。

```powershell
$recording = Get-ChildItem .\recordings -Directory -Filter 'live_*' | Sort-Object Name -Descending | Select-Object -First 1
.\.venv\Scripts\python.exe -m csk_radar.export $recording.FullName --distance 0.48
```

- `adc_mean8.csv` に各フレームの ADC 値を保存します。
- `waves_bin番号.csv` に指定距離の複素FFT、位相、相対変位、呼吸帯域（0.1〜0.55 Hz）、速い振動（0.8〜2.5 Hz）を保存します。速い振動には体動や呼吸の高調波が含まれます。**心拍や心電図としては未検証です。**
- アプリは複数の距離から胸の位置を追跡します。CSV は指定した距離の反射を固定して解析するため、画面上の波形と異なることがあります。欠測を含む記録は連続区間に分けてから解析してください。

## 4. 自分の Python プログラムから使う

セットアップ後は [examples/read_frames.py](examples/read_frames.py) をそのまま実行できます。オプションなしで模擬信号、`--port COM12` で実機を使います。

```powershell
.\.venv\Scripts\python.exe examples/read_frames.py
```

```python
from itertools import islice
from csk_radar import Monitor, open_radar

monitor = Monitor()
with open_radar("COM12", load=True) as frames:
    for f in islice(frames, 375):
        state = monitor.update(f.seq, f.ticks, f.adc)
        if state == "periodic":
            print(f.rx_ms, monitor.result["br_bpm"])
```

`open_radar` はコンテキストを抜けると停止処理を行います。`load=True` は RAM 起動、既定の `False` は起動済みの CSK1 ストリームへの接続です。`f.packet` は受信バイト列、`f.adc` は長さ512の NumPy 配列です。`Monitor.update` は推定更新時に状態名、更新のないフレームで `None` を返します。`monitor.result["wave"]` は直近の変位推定（mm）です。連続する更新の波形は重なります。

ほかの仮想環境からはリポジトリのルートで `python -m pip install -e .` を実行します。計測モジュールだけなら NumPy と pyserial が依存パッケージです。`load=True` では必要なファイルを自動で用意します。キャッシュの保存先は環境変数 `CSK_WORK` で変更できます。

## 計測仕様とトラブル対応

- 約12.49フレーム/秒。PCの受信時刻 `rx_ms` はUNIXミリ秒で、基板のバッファリングとUSB転送の遅れを含みます。基板カウンターは約43秒ごとに一周します。フレームを外部機器に同期する際は遅延を別途検証してください。
- 1パケットは782バイト。ASCIIの `CSK1`、連番とカウンター（各uint32リトルエンディアン）、512点の12ビット値（上位から2点ずつ3バイト）、CRC-16/CCITT-FALSE（リトルエンディアン）の順です。[デコーダー](csk_radar/core.py) と [取得コード](firmware/capture.c) を参照してください。
- `No KitProg3 found` は USB 端子とケーブル、ポートの占有を確認します。RAM 起動時の `Unexpected startup clock or UART configuration` は既存ファームの初期化条件が異なるためです。起動チェックを外さず、基板構成と起動処理を確認してください。
- 自動テストはセットアップ後に `.\.venv\Scripts\python.exe -m unittest discover -s tests` で実行できます。実機は不要です。

## 依存する開発ツール

初回実測時に [Infineon OpenOCD](https://github.com/Infineon/openocd/releases)（Apple Silicon と Windows は 5.20.0、Intel Mac は 5.12.0）と [Infineon の距離計測例](https://github.com/Infineon/mtb-example-ce241721-xensiv-60ghz-static-distance/tree/116652ddad8aee1f2e5e890ccaa216dde7065583) を取得します。各配布元の利用条件が適用されます。基板なしで準備を確認する場合は `python build.py` を実行します。保存先は Mac が `~/Library/Application Support/BGT60 Breathing/`、Windows が `%LOCALAPPDATA%\BGT60 Breathing\` 以下です。

[取得コード](firmware/capture.c) をコンパイルした `capture.img` を同梱し、レーダー設定を利用者の PC 上で追加します。再ビルドする場合は Arm GNU Toolchain 14.3.Rel1 を PATH に追加して `python build.py --recompile` を実行します。元の基板のフラッシュ内容、実測記録は含めていません。

配布 ZIP は対象 OS で `python -m pip install -e ".[app]" "pyinstaller>=6.13,<7"` の後に `python package_app.py` で作成できます。検証にはインターネット接続と GUI が必要です。
