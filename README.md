# StackChan for Windows

机の上のｽﾀｯｸﾁｬﾝと目を合わせたり、好きなセリフを話してもらったり。M5Stack製のｽﾀｯｸﾁｬﾝ（K151-R）をWindowsから操作する、個人制作の非公式アプリです。

## ｽﾀｯｸﾁｬﾝとは

**ｽﾀｯｸﾁｬﾝの作者は、ししかわさん（Shinya Ishikawa / @meganetaaan）です。**
2021年に[ししかわさんが公開した作品](https://protopedia.net/prototype/2345)から始まった、手のひらに乗るコミュニケーションロボットです。小さな画面の目がこちらを向き、少し遅れて首が動く。そのわずかな時間差が、目が合ったと感じさせてくれます。

原作のGitHub　<https://github.com/stack-chan/stack-chan>

設計やプログラムが公開され、作り手が自分のｽﾀｯｸﾁｬﾝに新しい表情や動きを加えてきました。[M5Stackとコミュニティが共同開発した製品版](https://github.com/m5stack/StackChan)も、その広がりの一つです。

このアプリでは、顔の動きに合わせて首を振ったり、頭のなで方で反応を変えたりできます。さらに、Yeq6Xさんの[StackChan Strider](https://github.com/Yeq6X/stackchan-strider)を取り付けると、首を回す力で四本の脚を動かせます。

## Windowsでできること

| モード | 操作できること |
| --- | --- |
| 通常モード | 基本表情とカスタム表情、なでたときの反応、セリフと音量、首の角度、5種類のダンス、内蔵カメラと顔追従 |
| 歩行モード | [Striderの3D表示とWi-Fi操作](docs/walking.html)、[Bambu Lab P2S向けの印刷ガイド](Strider/印刷ガイド.html) |
| Module LLM 会話モード | **実機連携は未実装**。会話画面、LAN通信とセットアップの準備コードを収録。模擬応答でテストし、LLM630実機による音声会話は未確認 |

![ｽﾀｯｸﾁｬﾝの基本表情](docs/basic-faces.png)

## 操作画面を試す

Windows x64と、Tkを含むPython 3.12を用意します。リポジトリのルートでPowerShellを開き、以下を実行します。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-ui.txt
.\.venv\Scripts\python.exe tools\stackchan_app.py
```

USB未接続でも画面を開けます。上部の「モード切替」で画面を選びます。通常版と歩行版の起動先は、登録済みの機体で別途切り替えます。画面を選んだだけで機体が再起動したり、歩行が始まったりすることはありません。歩行台の装着中は、通常版の首の操作とダンスを使わないでください。

## カメラ・音声と3D表示

Visual Studio 2022のC++ビルド環境、Windows SDK（C++/WinRTを含む）、OpenCV 4.5.5のWindows x64版を用意します。OpenCVの `include` と `lib\opencv_world455.lib` または `x64\vc15\lib\opencv_world455.lib` のあるフォルダを指定します。

```powershell
.\Build.ps1 -OpenCvRoot 'C:\opencv\build'
```

- `StackChanWorker.exe` が内蔵カメラの表示、顔検出、Windowsの読み上げを担当します。`opencv_world455.dll` をEXEと同じフォルダに置きます。
- `tools\walk_assets\strider_view.dll` が歩行モデルを描画します。形状データの出典と作成手順は [build_walk_assets.py](tools/build_walk_assets.py) にあります。
- `StackChan.exe` は専用の `tools\python\pythonw.exe` を起動する配布版ランチャーです。上記の仮想環境を使う場合は `tools\stackchan_app.py` を開きます。

## 追加機能と機器の準備

- 本体の操作は[操作ガイド](最初にお読みください.txt)、[なでなで](docs/petting.md)、[USB通信仕様](docs/xangi_bridge_protocol.md)を参照してください。
- セリフに使う[つくよみちゃん](docs/nade-voice.md)や[VOICEVOX](docs/voices.md)の音声モデル、辞書、実行ファイルは別途必要です。
- Module LLMは[接続手順案](docs/module_llm.md)、[会話画面](tools/conversation.py)、[通信処理](tools/module_llm.py)、[Windows用セットアップ](tools/setup_llm630.py)、[ボード用セットアップ](tools/setup_llm630.sh)、[パッケージ一覧](.cache/llm630/manifest.json)を収録しています。モデル本体やドライバーは含みません。
- 本体ファームウェアの[ソース](firmware/examples/cores3/main/main.cpp)と[PlatformIO設定](firmware/platformio.ini)を収録しています。ビルドには `pio run -d firmware -e cores3-main` を使います。公開ソースの通常版の識別子は `cores3-main-0.24-desktop.9` です。機体ごとの設定、書き込み用バイナリ、フラッシュのバックアップは含みません。
- [Setup.ps1](Setup.ps1)、[配布用ZIP作成](tools/package_app.py)や一部の手順書は、ランタイムと依存ファイルを配置したオフライン開発環境向けです。「同梱」の記載は配布用パッケージを指します。

## テスト

歩行描画用DLLをビルド後、以下を実行します。実機への指令は送りません。

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tools
```

## 制作にあたって

ししかわさん、日々いろいろなｽﾀｯｸﾁｬﾝを生み出してきたコミュニティの皆さん、そしてM5Stackの皆さんに感謝します。とくに、次の作品を土台にしています。

- **表情**　ししかわさんの [M5Stack-Avatar](https://github.com/stack-chan/m5stack-avatar) を参考に、目・眉・口を組み合わせるプレビューを作りました。
- **本体との通信**　からあげさんの [xangi-stackchan](https://github.com/karaage0703/xangi-stackchan) のファームウェアを基に、なでたときの反応やダンスなどを加えました。
- **四脚歩行**　Yeq6Xさんの [StackChan Strider](https://github.com/Yeq6X/stackchan-strider) の設計と動作データ、[M5Stackの筐体データ](https://github.com/m5stack/M5_Hardware) を使って、Windows上で脚の動きを確認できるようにしました。

## ライセンスと音声の利用

原作の[二次創作ガイドライン](https://github.com/stack-chan/stack-chan/blob/main/GUIDELINE_ja.md)と、[本リポジトリの配布物ごとのライセンス・著作権表示](THIRD_PARTY_NOTICES.md)をご確認ください。このリポジトリの独自部分については、現時点で一括の利用許諾を設定していません。

なでたときの音声は **Piper Plus:つくよみちゃん**（[つくよみちゃんコーパス](https://tyc.rei-yumesaki.net/material/corpus/)、CV.夢前黎、© Rei Yumesaki）です。動画などで音声を公開する方は、[つくよみちゃんの利用条件](docs/nade-voice.md)と[VOICEVOXの話者別クレジット](docs/voices.md)をご確認ください。
