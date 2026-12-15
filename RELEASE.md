## BGT60 Breathing 単独計測アプリ

Python や shinkokyu-radar のインストールは不要です。下の Assets からご使用の PC に合う ZIP をダウンロードしてください。

| PC | ダウンロードするファイル |
|---|---|
| Mac（M1 以降） | BGT60-Breathing-macos-arm64.zip |
| Mac（Intel） | BGT60-Breathing-macos-x64.zip |
| Windows（x64） | BGT60-Breathing-windows-x64.zip |

1. ZIP をすべて展開し、Mac はアプリを「アプリケーション」へ移動します。Windows はフォルダ内の exe を起動します。隣の _internal フォルダも必要です。
2. 「デモ」で合成信号を表示できます。基板は不要です。
3. 実測では USB 接続した対象の KitProg3 を選び、「実測を開始」を押します。初回に Infineon からツールと設定を取得します。対象の基板をリセットし、RAM で取得プログラムを起動します。
4. 「停止」で終了します。記録は既定で書類（ドキュメント）の BGT60 Breathing に保存します。

**対応と制約**　BGT60TR13C Wing と CYSBSYSKIT-DEV-01 の確認済み起動ファームが必要です。別の起動ファームでは初期化条件が合わない場合があります。Mac 版は開発者証明書による署名と Apple の公証を行っていません。初回起動時に確認が必要な場合があります。Windows 版も未署名です。

各 OS 上で ZIP 展開後のアプリ、模擬計測、データ保存、OpenOCD の起動と設定の読み込みをテストしました。今回の配布版では全 OS で基板を接続した実測は未検証です。呼吸数は変位からの推定値で、医療用の精度は検証していません。

[操作方法と対応基板](https://github.com/Suke-go/bgt60tr13c-breathing#readme)
