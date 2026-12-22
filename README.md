# StackChan for Windows

机の上のｽﾀｯｸﾁｬﾝと目を合わせたり、好きなセリフを話してもらったり。M5Stack製のｽﾀｯｸﾁｬﾝ（K151-R）をWindowsから操作する、個人制作の非公式アプリです。

[操作画面を試す](#操作画面を試す) · [歩行モード](#歩行モードの開発元) · [開発について](#開発について) · [出典と参考資料](#出典と参考資料)

## ｽﾀｯｸﾁｬﾝとは

**ｽﾀｯｸﾁｬﾝの作者は、ししかわさん（Shinya Ishikawa / @meganetaaan）です。**
2021年に[ししかわさんが公開した作品](https://protopedia.net/prototype/2345)から始まった、手のひらに乗るコミュニケーションロボットです。[ししかわさんのインタビュー](https://otakuma.net/archives/2022011104.html)では、振り向くときに、まず視線を動かしてから首を向ける工夫が紹介されています。

原作のGitHub　<https://github.com/stack-chan/stack-chan>

設計やプログラムが公開され、作り手が自分のｽﾀｯｸﾁｬﾝに新しい表情や動きを加えてきました。[M5Stackとコミュニティが共同開発した製品版](https://github.com/m5stack/StackChan)も、その広がりの一つです。

## Windowsでできること

| モード | 操作できること |
| --- | --- |
| 通常モード | 基本表情とカスタム表情、なでたときの反応、セリフと音量、首の角度、5種類のダンス、内蔵カメラと顔追従 |
| 歩行モード | [歩行台の仕組みと開発元](#歩行モードの開発元)、[3D表示とWi-Fi操作](docs/walking.html)、[P2S向け印刷ガイド](Strider/印刷ガイド.html) |
| Module LLM 会話モード | **実機連携は未実装**。会話画面、LAN通信とセットアップの準備コードを収録。模擬応答でテストし、LLM630実機による音声会話は未確認 |

![ｽﾀｯｸﾁｬﾝの基本表情](docs/basic-faces.png)

## 歩行モードの開発元

四脚の歩行台 **[Stackchan Strider](https://github.com/Yeq6X/stackchan-strider)** を設計し、歩行用ファームウェアとブラウザ版の3Dビューアを公開したのは、[Yeq6Xさん](https://github.com/Yeq6X)です。

Striderの面白さは、首を左右に振るサーボ1個で四本の脚を動かすところです。歩行台のパッドで頭の左右の動きを押さえると、サーボの力で本体の土台が回ります。その回転が歯車とクランクを通り、テオ・ヤンセンのリンク機構を応用した脚に伝わります。

Windows版では、Yeq6Xさんの[3Dビューア](https://yeq6x.github.io/stackchan-strider/viewer.html)から部品の形と動きのデータを取り込みました。PC上で一歩ずつ動きを確認でき、実機にはWi-Fi経由で進行方向と速度を指示できます。実機の歩行には、Yeq6Xさんの[専用ファームウェア](https://github.com/Yeq6X/stackchan-strider/blob/main/firmware/README.md)が必要です。

<p align="center">
  <a href="https://yeq6x.github.io/stackchan-strider/viewer.html"><img src="docs/walking.png" alt="Windows版の歩行プレビュー。四脚の歩行台と左右の足先の軌跡" width="500"></a>
</p>

[作者の組み立てガイド](https://yeq6x.github.io/stackchan-strider/) · [使用した設計データ](https://github.com/Yeq6X/stackchan-strider/tree/d434dcb0acd8c33072bb4bd9cef2b98621ebd26f) · [Windows版の印刷データと操作手順](Strider/README.md)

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

## 開発について

このWindows版の開発には [OpenAI Codex](https://openai.com/ja-JP/codex/) を使用しています。アプリとファームウェアの実装・修正、テストの作成と実行、ドキュメントの整備に活用しました。

Windowsの画面は [Tkinter](https://docs.python.org/ja/3/library/tkinter.html)、画像の表示は [Pillow](https://github.com/python-pillow/Pillow)、USBシリアル通信は [pySerial](https://github.com/pyserial/pyserial) を使っています。Windowsの読み上げには [SpeechSynthesizer](https://learn.microsoft.com/ja-jp/uwp/api/windows.media.speechsynthesis.speechsynthesizer)、本体ファームのビルドには [PlatformIO](https://github.com/platformio/platformio-core) を利用しています。

## 出典と参考資料

ししかわさん、ｽﾀｯｸﾁｬﾝのコミュニティの皆さん、M5Stackの皆さん、そして設計やコードを公開してくださった開発者の皆さんに感謝します。

### 実装に利用したプロジェクトとデータ

| 機能 | 開発元・配布元 | このプロジェクトでの使い方 |
| --- | --- | --- |
| 表情 | ししかわさんの [M5Stack-Avatar](https://github.com/stack-chan/m5stack-avatar) | 目や口の描画と顔の組み合わせをPCのプレビュー向けに移植し、表情を追加 |
| 本体制御 | からあげさんの [xangi-stackchan](https://github.com/karaage0703/xangi-stackchan) | CoreS3用ファームとUSB通信を基に、なでたときの反応やダンスを追加 |
| 本体のセンサーと画面 | M5Stackの [StackChan](https://github.com/m5stack/StackChan)、[M5Unified](https://github.com/m5stack/M5Unified)、[M5CoreS3](https://github.com/m5stack/M5CoreS3) | 頭のタッチセンサー、画面、カメラの制御 |
| 四脚歩行 | Yeq6Xさんの [Stackchan Strider](https://github.com/Yeq6X/stackchan-strider)、[M5Stackの筐体データ](https://github.com/m5stack/M5_Hardware) | 歩行台の印刷データをP2S向けに配置し、本体と脚を3D表示。歩行用ファームの通信仕様に合わせてPCから操作 |
| 顔追従 | [OpenCV 4.5.5](https://github.com/opencv/opencv/tree/4.5.5) と Rainer Lienhartさんの[正面顔検出用の分類器](https://github.com/opencv/opencv/blob/4.5.5/data/haarcascades/haarcascade_frontalface_default.xml) | カメラ画像から顔を検出し、画面の中心とのずれから首の向きを計算 |
| なでたときの声 | ようさんの [Piper Plus](https://github.com/ayutaz/piper-plus) と[つくよみちゃんモデル](https://huggingface.co/ayousanz/piper-plus-tsukuyomi-chan)、夢前黎さんの[つくよみちゃんコーパス](https://tyc.rei-yumesaki.net/material/corpus/) | 本体で再生する固定セリフと、PCで文章を読み上げる声に使用 |
| 選べる声 | [VOICEVOX CORE](https://github.com/VOICEVOX/voicevox_core)、[音声モデル](https://github.com/VOICEVOX/voicevox_vvm)、[ONNX Runtime](https://github.com/VOICEVOX/onnxruntime-builder) | 話者とスタイルを選んでセリフを合成。利用時は[各話者の規約](docs/voices.md)を参照 |

### 設計や説明の参考にした資料

- **原作としぐさ**　[ししかわさんの作品記録（ProtoPedia）](https://protopedia.net/prototype/2345)と[深水英一郎さんによるインタビュー（おたくま経済新聞）](https://otakuma.net/archives/2022011104.html)を基に、ｽﾀｯｸﾁｬﾝの誕生と、目と首を動かすタイミングを紹介しました。
- **画面構成**　Abhinav Jhaさんの [Jellykit](https://jellykit.site/) を参考に、左側で機能を分類し、ホームから各操作に移れるようにしました。
- **歩行の仕組み**　[HuRoCのStrider紹介記事](https://media.huroc.org/articles/stackchan-strider-single-servo-jansen-walker/)が歩行モードを作るきっかけです。組み立てと制御はYeq6Xさんの[原作と説明書](https://github.com/Yeq6X/stackchan-strider#readme)を参照しました。
- **印刷と配色**　[Bambu Studio 2.9.2.65](https://github.com/bambulab/BambuStudio/releases/tag/v02.09.02.65) でプレートを確認し、[PRINSFILの伝統和色の色見本](https://prinsfil.myshopify.com/products/prinsfil-pla-japanese-traditional-colors)を参考に、山吹と瑠璃の表示色を設定しました。
- **音声の設定**　xangi-stackchanの[なで声の生成処理](https://github.com/karaage0703/xangi-stackchan/blob/main/scripts/gen_nade_voices.py)と[音声合成設定](https://github.com/karaage0703/xangi-stackchan/blob/main/src/xangi_stackchan/tts.py)を参照し、本体の声とPCの読み上げの話速を合わせました。
- **Module LLMの準備**　M5Stackの [LLM630 Compute Kit](https://docs.m5stack.com/ja/core/LLM630_Compute_Kit) と [StackFlowのAPI仕様](https://docs.m5stack.com/ja/stackflow/openai_api/intro) を参照しました。[Whisper](https://github.com/openai/whisper) と [Qwen2.5](https://huggingface.co/Qwen/Qwen2.5-0.5B) の機器向けパッケージを想定しており、実機連携は未実装です。

<details>
<summary>ファームウェアの機種別サンプルと通信機能の参考元</summary>

- [M5Stackの製品資料](https://docs.m5stack.com/ja/StackChan/)と[StackChan-BSP](https://github.com/m5stack/StackChan-BSP) で本体の構成と周辺機器の使用例を確認しました。
- 同梱のファームでは、サーボの通信仕様に [FTServo_Arduino](https://github.com/ftservo/FTServo_Arduino)、Basic版の配線にrobo8080さんの [AI_StackChan2_RT](https://github.com/robo8080/AI_StackChan2_RT)、AtomS3R版の初期化にからあげさんの [stackchan-atama](https://github.com/karaage0703/stackchan-atama) を参照しています。
- 通信オプションのパッチはCameron Maloneさんの [MicroLink](https://github.com/CamM2325/microlink/tree/216da3300f0493b0860247d43f7af5ce29df63a5) 向けです。

</details>

製品の仕様やコミュニティの作例を調べたときの資料は、[ｽﾀｯｸﾁｬﾝ調査ノート](docs/stackchan-research-2026-11-13.md)の各項目からたどれます。

## ライセンスと音声の利用

原作の[二次創作ガイドライン](https://github.com/stack-chan/stack-chan/blob/main/GUIDELINE_ja.md)と、[本リポジトリの配布物ごとのライセンス・著作権表示](THIRD_PARTY_NOTICES.md)をご確認ください。このリポジトリの独自部分については、現時点で一括の利用許諾を設定していません。

なでたときの音声は **Piper Plus:つくよみちゃん**（[つくよみちゃんコーパス](https://tyc.rei-yumesaki.net/material/corpus/)、CV.夢前黎、© Rei Yumesaki）です。動画などで音声を公開する方は、[つくよみちゃんの利用条件](docs/nade-voice.md)と[VOICEVOXの話者別クレジット](docs/voices.md)をご確認ください。
