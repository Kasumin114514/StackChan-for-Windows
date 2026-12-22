# Stackchan Strider と歩行モード

[ししかわさんが開発したｽﾀｯｸﾁｬﾝ](https://github.com/stack-chan/stack-chan)を、首を振るサーボ1個で歩かせる四脚の台が **Stackchan Strider** です。[Yeq6Xさん](https://github.com/Yeq6X)が歩行台の設計、専用ファームウェア、組み立てガイド、ブラウザで動く3Dビューアを公開しています。

[原作のGitHub](https://github.com/Yeq6X/stackchan-strider) · [組み立てガイド](https://yeq6x.github.io/stackchan-strider/) · [3Dビューア](https://yeq6x.github.io/stackchan-strider/viewer.html) · [専用ファームの説明](https://github.com/Yeq6X/stackchan-strider/blob/main/firmware/README.md)

## このフォルダの使い方

[原作の設計データ](https://github.com/Yeq6X/stackchan-strider/tree/d434dcb0acd8c33072bb4bd9cef2b98621ebd26f)をもとに、Bambu Lab P2S用のプレート配置と、Windowsから歩行を操作するための資料を用意しました。

| 目的 | 参照先 |
| --- | --- |
| 部品を印刷する | [P2S向けの印刷ガイド](印刷ガイド.html)と[プレート別の3MF](03_BambuStudio/) |
| 自分で配置を調整する | [プレート別のSTL](01_Plates/)と[部品別のSTL](02_Parts/) |
| 脚の動きや実機操作を確認する | [Windows版の歩行ガイド](../docs/walking.html)。印刷・歩行ガイドのHTMLはリポジトリ全体を展開してからブラウザで開いてください。 |

Windows版の3D表示には、Yeq6Xさんのビューアから[変換した動作データ](../tools/build_walk_assets.py)と[M5Stackの筐体データ](https://github.com/m5stack/M5_Hardware)を使っています。実機の歩行用ファームウェアは[作者の配布ページ](https://github.com/Yeq6X/stackchan-strider/releases/tag/v1.1.0)から入手できます。

[Striderのライセンス](LICENSE.txt) · [M5Stackの筐体データのライセンス](../tools/walk_assets/LICENSE-M5-Hardware.txt) · [参考元の一覧](../README.md#出典と参考資料)
