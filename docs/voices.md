# 「セリフ」の声を選ぶ

「声」で話者を選び、「話し方」でスタイルを選びます。スタイルが1つの声では、話し方の欄は固定です。初期設定はつくよみちゃんです。最後に選んだ声と話し方はPCのユーザーごとに保存されます。文章は設定に保存しません。

1. USBをつなぐ前に「PCで試聴」を押すと、空欄ならサンプル、入力済みならその文章をPCから再生します。試聴中は同じボタンで止められます。
2. 本体をCOMポートで接続し、「発言する」か Ctrl + Enter を使います。音量は「表情・音量」で調整します。「基本」の顔なら発声に合わせて口が動きます。
3. ずんだもんで明るさを聴き比べるなら「おはよう。今日も一緒に遊ぶのだ！」と入力し、ノーマルとあまあまを順に試してください。

この設定は「セリフ」専用です。頭をなでたときの反応と Module LLM の読み上げは従来の声を使います。

## メスガキ風

「声」の2番目にある「メスガキ風」を選んで、「話し方」を切り替えてください。セリフを空欄にして「PCで試聴」を押すと、3通りを同じ例文で聴き比べられます。文章を入力したときは、例文や語尾の言葉を追加せず、入力した文章だけを読みます。

| 話し方 | 仕上がり | 元のスタイル |
| --- | --- | --- |
| からかい | 語尾を少し長めに伸ばして持ち上げる | ツンツン |
| 強気 | テンポを上げ、短く言い切る | ツンツン |
| 得意げ | 高めの声で間を取り、ゆったり話す | ノーマル |

四国めたんの話速・高さ・抑揚をアプリ内で調整した独自設定です。3通りともクレジットは「VOICEVOX:四国めたん」です。

## 話者とクレジット

音声を動画や配信などで公開する場合は、実際に使った声のクレジットを表示して、各リンク先の条件を確認してください。音声の利用を他の人に許諾するときは、その人にも各音声ライブラリの規約と同じ引き継ぎ条件を守ってもらう必要があります。

| 話者と利用規約 | 話し方 | クレジット |
| --- | --- | --- |
| [つくよみちゃん](nade-voice.md) | なでたときの声 | Piper Plus:つくよみちゃん |
| [ずんだもん](https://zunko.jp/con_ongen_kiyaku.html) | ノーマル、あまあま、ツンツン、セクシー、ささやき、ヒソヒソ、ヘロヘロ、なみだめ | VOICEVOX:ずんだもん |
| [四国めたん](https://zunko.jp/con_ongen_kiyaku.html) | ノーマル、あまあま、ツンツン、セクシー、ささやき、ヒソヒソ | VOICEVOX:四国めたん |
| [春日部つむぎ](https://tsumugi-official.studio.site/rule) | ノーマル | VOICEVOX:春日部つむぎ |
| [雨晴はう](https://amehau.com/rules/amehare-hau-rule) | ノーマル | VOICEVOX:雨晴はう |
| [冥鳴ひまり](https://meimeihimari.wixsite.com/himari/terms-of-use) | ノーマル | VOICEVOX:冥鳴ひまり |
| [青山龍星](https://www.virvoxproject.com/voicevox%E3%81%AE%E5%88%A9%E7%94%A8%E8%A6%8F%E7%B4%84) | ノーマル、熱血、不機嫌、喜び、しっとり、かなしみ、囁き | VOICEVOX:青山龍星 |
| [九州そら](https://zunko.jp/con_ongen_kiyaku.html) | ささやき | VOICEVOX:九州そら |
| [小夜/SAYO](https://316soramegu.wixsite.com/sayo-official/guideline) | ノーマル | VOICEVOX:小夜/SAYO |
| [もち子さん](https://vtubermochio.wixsite.com/mochizora/%E5%88%A9%E7%94%A8%E8%A6%8F%E7%B4%84) | ノーマル、セクシー／あん子、泣き、怒り、喜び、のんびり | VOICEVOX:もち子(cv 明日葉よもぎ) |

企業の関与する青山龍星ともち子さんの利用には事前確認が必要です。もち子さんを音声作品、素材、ゲームなどに使う場合には、個別の規約も確認してください。

## アプリに組み込んだ音声合成

- [VOICEVOX CORE 0.17.1](https://github.com/VOICEVOX/voicevox_core/releases/tag/0.17.1)、[VOICEVOX ONNX Runtime 1.17.3](https://github.com/VOICEVOX/onnxruntime-builder/releases/tag/voicevox_onnxruntime-1.17.3)、[VOICEVOX 音声モデル 0.17.1](https://github.com/VOICEVOX/voicevox_vvm/releases/tag/0.17.1) の 0、1、5、15 のトーク用スタイルを利用します。ダウンロードしたライブラリ・モデルはアプリ用です。各ファイルの条件は [モデルの利用規約](../tools/voicevox/TERMS.txt)、[ランタイム利用規約](../tools/voicevox/ONNX-TERMS.txt)、[コアのライセンス](../tools/voicevox/CORE-LICENSE.txt)、[第三者ライセンス](../tools/voicevox/third-party-notices.html)にあります。
- [Piper Plus つくよみちゃん](nade-voice.md) の条件と表示は従来どおりです。どちらの合成にも同梱の Open JTalk 辞書を使います。
- すべてローカル処理です。APIキーや外部サーバーは不要です。設定の保存先は %LOCALAPPDATA%\StackChan\speech-voice.json です。
