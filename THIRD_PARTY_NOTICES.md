# 出典とライセンス

**ｽﾀｯｸﾁｬﾝの作者は、ししかわさん（Shinya Ishikawa）です。** 原作は <https://github.com/stack-chan/stack-chan> で公開されています。StackChan for Windows は独立した非公式プロジェクトです。

[原作のデータ](https://github.com/stack-chan/stack-chan/blob/main/LICENSE)には Apache License 2.0、キャラクターを使う作品には[二次創作ガイドライン](https://github.com/stack-chan/stack-chan/blob/main/GUIDELINE_ja.md)があります。派生作品や製品版の素材にはそれぞれの作者の条件があります。

各配布物には以下の著作権表示と利用条件があります。独自に追加した部分には、個々のファイルで明記した場合を除き、包括的なライセンスを設定していません。GitHubでの閲覧・フォークについては[GitHubの案内](https://docs.github.com/ja/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository)を参照してください。

## ソースとデータの出典

MITの対象部分を複製・再配布するときは、対応する著作権表示と許諾文を残してください。リンク先の同梱文書に免責条項を含む原文があります。

| 対象 | 作者・配布元と、このプロジェクトでの使い方 | 適用文書 |
| --- | --- | --- |
| 本体用ファームとUSB通信仕様 | karaage / karaage0703 さんの [xangi-stackchan](https://github.com/karaage0703/xangi-stackchan) がベース。CoreS3版に表情、なで動作、LED制御などを追加 | [MIT](firmware/LICENSE.upstream) |
| 頭のタッチセンサー | [M5Stack Technology CO LTD](https://github.com/m5stack/StackChan/tree/main/firmware) のドライバーを karaage0703 さんがArduino用に移植した Si12T | [M5StackのMIT](firmware/licenses/M5Stack-StackChan.txt)・[移植元のMIT](firmware/LICENSE.upstream) |
| 表情の描画とプレビュー | Shinya Ishikawa さんの [M5Stack-Avatar](https://github.com/stack-chan/m5stack-avatar) の目・口・顔の定義などをPC向けに移植・拡張 | [MIT](tools/M5Stack-Avatar-LICENSE.txt) |
| 四脚歩行台、STL・3MF、歩行ビューア | Yeq6X さんの [Stackchan Strider](https://github.com/Yeq6X/stackchan-strider/tree/d434dcb0acd8c33072bb4bd9cef2b98621ebd26f) をP2S向けに配置。ビューアの形状と関節の座標を変換し、配色を変更 | [設計のMIT](Strider/LICENSE.txt)・[ビューア同梱のMIT](tools/walk_assets/LICENSE-Strider.txt) |
| ビューアの本体形状 | [M5Stackの構造データ](https://github.com/m5stack/M5_Hardware) をStrider経由で利用 | [MIT](tools/walk_assets/LICENSE-M5-Hardware.txt) |
| 正面顔の検出器 | Rainer Lienhart さんによる [OpenCV 4.5.5の学習済み分類器](https://github.com/opencv/opencv/blob/4.5.5/data/haarcascades/haarcascade_frontalface_default.xml)。分類器を変更せず同梱 | [XML冒頭のIntelの使用条件・免責条項](tools/models/haarcascade_frontalface_default.xml) |

実機で使う[歩行用ファームウェア](https://github.com/Yeq6X/stackchan-strider/blob/main/firmware/README.md)は Yeq6X さんが配布しています。このリポジトリには、同ファームウェアとWi-Fiで通信するWindows側の操作機能を収録しています。

## 任意の機能とビルド時の依存先

- 本体のビルドで利用する [M5Unified](https://github.com/m5stack/M5Unified) と [M5CoreS3](https://github.com/m5stack/M5CoreS3) は、それぞれ [M5UnifiedのMIT](firmware/licenses/M5Unified.txt)、[M5CoreS3のMIT](firmware/licenses/M5CoreS3.txt) に従います。
- 通信オプションの差分ファイルは [Cameron Malone さんのMicroLink](https://github.com/CamM2325/microlink/tree/216da3300f0493b0860247d43f7af5ce29df63a5) 向けです。[MicroLinkのMITと第三者表示](firmware/licenses/MicroLink.txt)、[Daniel Hope さんのwireguard-lwIPの再配布条件](firmware/licenses/wireguard-lwip.txt) を同梱しています。本体ライブラリはセットアップ時に取得します。
- Python、Pillow、pySerial、OpenCV、音声合成エンジン、モデルなどを別途入手し、実行ファイルにして配布する場合は、実際に同梱する版のライセンスと第三者表示も確認してください。

## 音声

**Piper Plus:つくよみちゃん**

なでたときの固定セリフと、セリフ画面で「つくよみちゃん」を選んだときの声に [Piper Plus つくよみちゃん](https://huggingface.co/ayousanz/piper-plus-tsukuyomi-chan) を使用しています。フリー素材キャラクター「つくよみちゃん」（© Rei Yumesaki）の[つくよみちゃんコーパス（CV.夢前黎）](https://tyc.rei-yumesaki.net/material/corpus/)を基に、ようさんが制作した音声モデルです。

- ファーム内の `nade_voices.h` と `pet_cues.h` に収めた音声は、本体の反応として再生するための固定セリフです。音声を取り出して素材として再配布・販売したり、他者に声質の二次利用を許したりすることはできません。
- 動画などで公開する場合には上記のクレジットを表示し、[音声の利用条件](docs/nade-voice.md)と[モデルカード](tools/nade_voice/MODEL-CARD.md)を確認してください。

**VOICEVOX**

声ごとに利用条件が異なります。[話者別の表示例と規約](docs/voices.md)、[VOICEVOXの利用規約](https://voicevox.hiroshiba.jp/term/)、[コア](tools/voicevox/CORE-LICENSE.txt)、[音声モデル](tools/voicevox/TERMS.txt)、[ONNX Runtime](tools/voicevox/ONNX-TERMS.txt)の各文書を参照してください。例えば「メスガキ風」には四国めたんの声を使用しており、表示は「VOICEVOX:四国めたん」です。
