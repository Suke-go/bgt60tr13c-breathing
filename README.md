# BGT60TR13C Breathing

Infineon の 60 GHz レーダーで、座っている人の胸の動きを非接触で記録する研究用ツールです。Windows 用の簡易計測アプリと、別の実験プログラムから使える Python モジュールを収録しています。shinkokyu-radar や 79 GHz レーダー、クラウドのアカウントは不要です。

![模擬信号を表示した画面。上段に胸の変位、下段に距離ごとの反射](examples/demo.png)

上の図は毎分15回、距離約61 cmに設定した**模擬信号**です。実測では呼吸以外の動きも映ります。呼吸数は周期的な体動からの推定値です。医療用の測定精度は検証していません。

## 1. 基板なしで試す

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
- Windows の `python` と `curl.exe`。初回のビルドにはインターネット接続と約1 GBの空き容量を用意してください。

**起動プログラムに依存します。** 動作確認機は既存ファームが CPU クロック、SCB10 の UART（115200 bps）、ピンを初期化する構成です。購入直後の全キットで同じ動作をするかは未確認です。互換性の条件と起動手順は [firmware/load.tcl](firmware/load.tcl) にあります。起動ファームやバックアップは同梱していません。

`start.cmd` と `--load` は対象の基板をリセットして、実行中の処理を中断します。取得プログラムは RAM で実行し、フラッシュに書き込みません。KitProg3 の識別情報だけでは Wing の種類を判別できないため、対象の基板を確認してから実行してください。

### 操作

1. shinkokyu-radar やシリアルモニターを閉じ、対象の基板を KitProg3 側から PC に接続します。
2. BGT60TR13C のチップ面を胸の正面に向け、40〜70 cm 離して固定します。キーボードを使う場合は手や腕が間に入らない高さにします。
3. **`start.cmd`** をダブルクリックします。初回は [build.py](build.py) がコンパイラ、OpenOCD、レーダーの設定ファイルを取得し、ハッシュを照合してビルドします。2回目以降はビルド済みのファイルを再利用します。
4. 30秒ほど静かに座ります。上段が直近30秒の変位推定、オレンジが体動区間です。下段の薄緑は探索範囲、破線は信号の強さの目安、縦線は選択した距離です。自分の胸までの距離と比べて向きを調整します。
5. ウィンドウを閉じるか Ctrl+C で止めます。通常終了時はレーダーを停止し、PC の応答が途絶えた場合も約15秒で取得を停止します。USB を抜き差しすると元のプログラムが起動します。

### コマンドで時間やポートを指定する

```powershell
.\setup.cmd
.\.venv\Scripts\python.exe -m csk_radar --list
.\start.cmd --port COM12 --seconds 60
```

COM12 は例です。`--list` に表示されたポートに置き換えます。単一の KitProg3 なら `--port` を省けます。画面を開かずに計測する場合は、初回に `python build.py` を実行してから以下を使います。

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

データは実行ディレクトリの `recordings/live_日時/` に保存します。デモは `demo_日時/` に分かれます。計測データを外部に送信する処理はありません。

| ファイル | 内容 |
|---|---|
| frames.bin | 検査を通ったパケット。1受信、1フレーム512点。8チャープの平均後の12ビットADC値 |
| times.csv | フレーム連番、基板の32ビットカウンター、PC受信時刻、累積CRCエラー数 |
| estimates.csv | 約1秒ごとの判定、距離、変位幅、規則性、体動、呼吸数と周期。判定が不確かなときは呼吸数が空欄 |
| meta.json | 実機とデモの区別、フレーム周波数、データ形式 |
| signal.png | 時間指定などでグラフを開いたまま終了したときの最終画面 |

10秒以上の連続記録を CSV に展開する例です。次のコマンドは最新の実測フォルダを選びます。`--distance` は実際の胸までの距離（m）に合わせます。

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

ほかの仮想環境からはリポジトリのルートで `python -m pip install -e .` を実行します。計測モジュールだけなら NumPy と pyserial が依存パッケージです。通常インストールした場合は `open_radar(..., tools=ビルド済みの.workへのパス)` または環境変数 `CSK_WORK` でツールの場所を指定します。

## 計測仕様とトラブル対応

- 約12.49フレーム/秒。PCの受信時刻 `rx_ms` はUNIXミリ秒で、基板のバッファリングとUSB転送の遅れを含みます。基板カウンターは約43秒ごとに一周します。フレームを外部機器に同期する際は遅延を別途検証してください。
- 1パケットは782バイト。ASCIIの `CSK1`、連番とカウンター（各uint32リトルエンディアン）、512点の12ビット値（上位から2点ずつ3バイト）、CRC-16/CCITT-FALSE（リトルエンディアン）の順です。[デコーダー](csk_radar/core.py) と [取得コード](firmware/capture.c) を参照してください。
- `No KitProg3 found` は USB 端子とケーブル、ポートの占有を確認します。RAM 起動時の `Unexpected startup clock or UART configuration` は既存ファームの初期化条件が異なるためです。起動チェックを外さず、基板構成と起動処理を確認してください。
- 自動テストはセットアップ後に `.\.venv\Scripts\python.exe -m unittest discover -s tests` で実行できます。実機は不要です。

## 依存する開発ツール

[Arm GNU Toolchain](https://developer.arm.com/downloads/-/arm-gnu-toolchain-downloads) 14.3.Rel1、[Infineon OpenOCD](https://github.com/Infineon/openocd/releases/tag/release-v5.20.0) 5.20.0、[Infineonの距離計測例](https://github.com/Infineon/mtb-example-ce241721-xensiv-60ghz-static-distance/tree/116652ddad8aee1f2e5e890ccaa216dde7065583) の設定ヘッダーをビルド時に取得します。それぞれの配布元の利用条件が適用されます。ダウンロードしたファイル、ビルド済みバイナリ、元の基板のフラッシュ内容、実測記録はリポジトリに含めていません。
