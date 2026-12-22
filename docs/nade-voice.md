# つくよみちゃんを選んだとき

「セリフ」タブで「つくよみちゃん」を選んで文章を入力し、「発言する」または Ctrl + Enter で本体へ送ります。頭をなでたときの話者を使います。音量は「表情・音量」で調整できます。「基本」の顔では再生中に口が動きます。Module LLM の返答は従来の Windows 音声のままです。

## 声の利用について

**Piper Plus:つくよみちゃん**

[Piper Plus つくよみちゃん](https://huggingface.co/ayousanz/piper-plus-tsukuyomi-chan) は、フリー素材キャラクター「つくよみちゃん」（© Rei Yumesaki）が公開する[つくよみちゃんコーパス（CV.夢前黎）](https://tyc.rei-yumesaki.net/material/corpus/)を基に、ようさんが制作した非公式の音声モデルです。動画や配信などで声を使う場合は、視聴者が確認できる場所に上記のクレジットを表示してください。

次の使い方は禁止されています。

- 他者を批判したり攻撃したりすること。[定義](https://tyc.rei-yumesaki.net/about/terms/#condition3)
- 政治、宗教、思想について特定の立場への支持や反対を呼びかけること。
- 強い刺激を伴う表現を、対象者を区分せずに公開すること。
- 素材としての配布や販売、第三者向け音声モデルの作成など、声質の再利用を第三者に認める形で発表すること。

詳細は[モデルの利用条件](https://huggingface.co/ayousanz/piper-plus-tsukuyomi-chan)と[コーパスの規約](https://tyc.rei-yumesaki.net/material/corpus/#terms3)をご確認ください。配布時は画面の出典、注意事項と同梱文書を維持してください。

## 本体に組み込んだ音声について

本体でなでたときに再生する固定セリフも同じ声です。ファームのソースに含む二つのヘッダー（nade_voices.h、pet_cues.h）の音声を抜き出して再利用可能な素材として配布することはできません。動作の様子を動画などで公開するときは **Piper Plus:つくよみちゃん** と表示してください。

## ローカルでの処理

- [元のなで声生成処理](https://github.com/karaage0703/xangi-stackchan/blob/main/scripts/gen_nade_voices.py)と[話速などの設定](https://github.com/karaage0703/xangi-stackchan/blob/main/src/xangi_stackchan/tts.py)を参考にしています。本体側の録音やファームは変更しません。
- [Piper Plus v1.12.0](https://github.com/ayutaz/piper-plus/releases/tag/v1.12.0) の Windows x64 CLI と tsukuyomi-chan-6lang-fp16.onnx、専用の config.json、日本語辞書を使用します。GitHubのソースにはこれらの実行ファイル、モデル、設定、辞書は含みません。音声モデルと入力文章をPC内で処理します。初回だけPC向けの最適化ファイルの作成に数秒かかることがあります。合成に失敗した場合は画面にエラーを表示します。
- 言語 ja-en-zh-es-fr-pt、length-scale 1.5、noise-scale 0.667、noise-w 0.8。22,050 Hz の出力を本体のなで声と同じ11,025 Hzの16ビット・モノラルWAVに変換します。文章ごとに間や抑揚は変化します。
- firmware/examples/cores3/main/nade_voices.h を照合でき、入力が5つの反応のいずれかと完全一致するときは、そのWAVを直接使います。例は「なでなで、ありがとう！」です。ファームのソースがないZIP版では同じ話者で合成します。
- モデルの基盤部分は [Piper Plus Base](https://huggingface.co/ayousanz/piper-plus-base) の従来モデル（[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)）です。モデルファイル自体は変更していません。ライセンスと出典は tools/nade_voice の MODEL-CARD.md、LICENSE・NOTICE文書および日本語辞書の COPYING も参照してください。
