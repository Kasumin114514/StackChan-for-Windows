# ｽﾀｯｸﾁｬﾝ調査ノート

2026年11月13日調査。主な対象はM5Stackの組み立て済み製品K151／K151-R。メーカー資料、開発者の公開コードと回答、制作者の展示記録、研究報告を参照した。実機での追試は行っていない。

ｽﾀｯｸﾁｬﾝで作品を考えるとき、面白いのは「どこを見ているか」を人に伝えられるところだ。原作者のししかわさんは、振り向くときに目を先に動かし、首をあとから追わせたと話している。まばたきも、目を開ける動作に少し長い時間を使う。市販機には、こうしたしぐさを描く画面と首に加えて、頭を撫でたことを感じるセンサーや、現物のカードを読むNFCまで収まっている。[原作者インタビュー](https://otakuma.net/archives/2022011104.html)／[M5Stack製品資料](https://docs.m5stack.com/ja/StackChan/)

## 1. 原作者のプロジェクトから市販機まで

| 系統 | 何を指すか | 作例を読むときの目印 |
| --- | --- | --- |
| 原作・コミュニティ版 | 石川真也（ししかわ）さんが2021年に公開。コミュニティが誕生日としているのは7月2日。ケース、回路図、ファームウェア、現在はブラウザ開発ツールも公開している。 | 原作者側のプロジェクト名は `stack-chan/stack-chan`。現在はM5Stack製K151を標準機として開発している。[初期の作品記録](https://protopedia.net/prototype/2345)／[コミュニティの誕生日会](https://stack-chan.connpass.com/event/394846/)／[日本語README](https://github.com/stack-chan/stack-chan/blob/main/README_ja.md) |
| タカオ版 | タカオさんが頒布する自作用ケース・基板の系統。SG90系用とFeetech SCS0009用があり、使うCoreや底板を選べる。 | 記事のサーボ型番を見る。SG90系はPWMで動かす。市販K151のシリアルサーボとは配線も駆動方法も異なる。[作者の部品・構成解説](https://raspberrypi.mongonta.com/about-products-stackchan-m5gobottom-version/) |
| アールティ版 | 2024年5月30日発売。CoreS3とROBOTISのDYNAMIXEL XL330-M288-Tを2個搭載。組立キットと完成品がある。 | micro-ROSやROS 2の教材を探すときの候補。量産開発・製造はM5Stack社が担当しているので、サーボ型番・製品名で識別すると確実。[アールティ製品ページ](https://rt-net.jp/products/rt-stackchan/) |
| M5Stack製K151／K151-R | メーカーとコミュニティが共同開発した完成機。2026年1～2月のKickstarterで4,142人が支援し、5月8日にスイッチサイエンスが国内販売を発表した。 | `m5stack/StackChan` がメーカー側。K151-Rは同じロボットにStickC-PlusとHat Mini JoyCからなるリモコンを同梱。[Kickstarter結果](https://www.kickstarter.com/projects/m5stack/stackchan-the-first-co-created-open-source-ai-desktop-robot?lang=ja)／[国内販売発表](https://prtimes.jp/main/html/rd/p/000000244.000064534.html)／[メーカーのコード](https://github.com/m5stack/StackChan) |

国内参考価格は調査日のスイッチサイエンス掲載で、K151が**18,590円**、K151-Rが**22,990円**（いずれも税込）。本体だけで音声対話やスマホによる動作編集を試せる。専用リモコンが役に立つのは、手元のジョイスティックや傾きで首を直接操る場面。[K151](https://www.switch-science.com/products/11129)／[K151-R](https://www.switch-science.com/products/11131)

## 2. K151の身体でできること

| 部位 | 仕様 | 作品にするときの意味 |
| --- | --- | --- |
| 首・台座 | 位置を読み取れるSCS0009サーボ2基。水平は連続回転、垂直の機械的な可動域は90°。メーカーが推奨する垂直指令範囲は5～85°。標準機は卓上据え置き。 | 「振り向く」「うなずく」「物を見上げる」ができる。机の上を走らせるには駆動台を追加する。[製品・可動域](https://docs.m5stack.com/ja/StackChan/)／[サーボの制御例](https://docs.m5stack.com/ja/arduino/stackchan/servo) |
| 顔・耳・声 | 2インチのタッチ液晶は320×240。カメラはGC0308、最大640×480。マイク2個、スピーカー1 W。 | 顔の向きとカメラの向きが一緒に変わる。発話・口パク・目線を組み合わせられる。撮影対象の細かさはVGAで見える範囲から決める。[コア仕様](https://docs.m5stack.com/ja/core/StackChan_Core)／[カメラ例](https://docs.m5stack.com/ja/arduino/stackchan/camera) |
| 接触・姿勢・明かり | 頭頂部に3区画のタッチセンサー。前面に近接・環境光センサー、内部に9軸IMU。左右に計12個のRGB LED。 | 「頭を撫でた」「目の前に何かが来た」「本体が傾いた」を別の入力にできる。近接センサーの値ひとつから相手の左右方向までは分からない。[頭頂タッチ例](https://docs.m5stack.com/ja/arduino/stackchan/touchsensor)／[製品仕様](https://shop.m5stack.com/products/stackchan-kawaii-co-created-open-source-ai-desktop-robot) |
| カード・家電・増設 | NFC（ST25R3916）、赤外線送受信、Grove端子3個、microSD、LEGO互換の取付穴。 | NFCカードの識別に加え、本体をタグとして振る舞わせ、スマホにURLを渡す公式例がある。赤外線は既存のリモコン、Groveは追加センサーへの入口。[NFC読み取りとタグエミュレーション](https://docs.m5stack.com/ja/arduino/stackchan/nfc)／[周辺機器別の公式サンプル](https://github.com/m5stack/StackChan-BSP/tree/main/examples) |
| 演算・通信・電源 | CoreS3系のESP32-S3、240 MHzデュアルコア、Flash 16 MB、PSRAM 8 MB。2.4 GHz Wi-Fi、Bluetooth LE、USB-C。電池550 mAh、約54.0×70.5×61.5 mm、約187 g。 | 顔・首・センサーの即時反応を本体に置き、会話モデルや重い画像処理を別の計算機に置ける。卓上で給電しながら動かす場合、メーカーは回転にケーブルを巻き込みにくい台座側USB-Cを推奨する。[メーカー仕様と給電](https://docs.m5stack.com/ja/StackChan/)／[PCと組み合わせた実装](https://github.com/karaage0703/xangi-stackchan) |

機構を作り替えたい場合は、台座、外装、サーボアーム、LED導光部などのSTLが入手できる。配線を変える場合は、本体・電源・タッチ等の回路図とピンマップも公開されている。例えばK151のサーボはTXがGPIO6、RXがGPIO7。古い自作機の記事からピン番号を移植するより、K151の図面を起点にできる。[K151の構造ファイル](https://github.com/m5stack/M5_Hardware/tree/master/Products/K151_StackChan/Structures)／[回路図・ピンマップ](https://docs.m5stack.com/ja/StackChan/)

## 3. 出荷時ソフトで遊ぶ

初回は平面に置いてサーボテストを実行し、iOS／Androidアプリ **StackChan World** でM5Stackアカウントにログインする。BLEで該当する機体を選び、2.4 GHz Wi-FiとAIの設定を登録する。会話の言語には日本語を選べる。呼びかけは標準で「Hi, StackChan」で、画面タップでも会話を始められる。日本のiOSストアでアプリの表示言語は英語と記載されている。[初期設定手順](https://docs.m5stack.com/ja/StackChan/)／[日本語を選択した実機セットアップ記録](https://blog.rpine.net/posts/stackchan-setup)／[日本のApp Store](https://apps.apple.com/jp/app/stackchan-world/id6756086326)

| 本体のモード | できること |
| --- | --- |
| AI Agent | XiaoZhi経由の音声対話。目の前の物について尋ねる、首の向きやライトを変える、リマインダーを設定するといった操作がある。待機中はまばたきや首振り、頭を撫でると喜び、揺らすと目を回す。公開コードでも首角度の取得・設定、LED、リマインダーのツール登録を確認できる。[操作ガイド](https://docs.m5stack.com/ja/StackChan/)／[ツール実装](https://github.com/m5stack/StackChan/blob/main/firmware/main/hal/hal_mcp.cpp) |
| Avatar | スマホ前の人の顔や頭の動きの模倣、本体カメラの遠隔表示、スマホからの首・表情操作。顔を演じる人が遠隔にいてもよい。メーカーのガイドでは、このモードでの双方向音声通話は未対応。[Avatar利用ガイド](https://docs.m5stack.com/en/StackChan/) |
| Dance | スマホで音楽、首の動き、照明を組み合わせて振り付ける。Bluetooth操作時は本体のDance、ネットワーク操作時は本体のAvatarを開く。[ダンス操作](https://docs.m5stack.com/ja/StackChan/)／[Bluetooth受信部分](https://github.com/m5stack/StackChan/blob/main/firmware/main/apps/app_dance/app_dance.cpp) |
| ESP-NOW Remote | 専用リモコンやもう1台のｽﾀｯｸﾁｬﾝから首を操る近距離無線。送信役の首を手で動かし、受信役にその姿勢をまねさせる機能もある。同じ無線チャンネル上で宛先IDを選び、宛先0なら一斉、同じ受信IDならグループで動かせる。[メーカーの操作説明](https://docs.m5stack.com/en/StackChan/)／[リモコンの公開コード](https://github.com/m5stack/StackChan/tree/main/remote) |
| App Center | 赤外線学習リモコン、IMUを使うスタビライザー、ゲームが公式の配信例。本体のメニューからオンラインで追加する。[配信機能の説明](https://docs.m5stack.com/ja/StackChan/) |

「顔を追う」という表現は作例ごとに確認したい。純正Avatarの入力は**スマホ前の操作者**。原作者側のMediaPipeツールでは**ブラウザ側のカメラ**で顔や手を検出して、動きをBLEで送る。**ロボット自身のカメラ**で机の前の人を追う作品には、画像から相手の位置を求め、首角度に変換する処理が要る。[Avatarの入力](https://docs.m5stack.com/en/StackChan/)／[コミュニティ版のWebツール説明](https://github.com/stack-chan/stack-chan/blob/main/README_ja.md)

## 4. オープンソースの範囲と、AIが動く場所

**メーカー側で公開されているもの。** `firmware` はESP-IDFベースの本体、`remote` はリモコン、`app` はFlutterのスマホアプリ、`server` はGoのバックエンド。バックエンドは機体とアプリの紐付けやWebSocket中継を扱い、ユーザー認証やXiaoZhiの機能には外部サービスも利用する。純正の会話はネット経由で音声認識・言語モデル・音声合成を使う構成。顔の描画やサーボの制御は本体側で行う。[メーカーのリポジトリ](https://github.com/m5stack/StackChan)／[サーバーの構成](https://github.com/m5stack/StackChan/blob/main/server/README.MD)／[会話経路の実装解説](https://github.com/rebelthor/warble)

データの扱いも機能によって変わる。iOSのAvatarが使うTrueDepth顔データは、メーカーのポリシー上、端末内でリアルタイム処理して破棄する。AI Agentの会話については、アプリに履歴の管理機能がある。同じWi-Fiで機体とスマホを直接つなぐ機能も、アプリの更新履歴に載っている。[TrueDepthについてのメーカー説明](https://policies.m5stack.com/stack-chan-privacy-policy)／[会話履歴とアカウント解除](https://docs.m5stack.com/ja/StackChan/)／[iOS版の更新履歴](https://apps.apple.com/jp/app/stackchan-world/id6756086326)

**自分でビルドする際の重要な制約。** 11月4日にメーカー側で取り込まれた本体ソースv1.6.2はESP-IDF 6.1を使用する。11月12日、同版をマージした開発者が、公式サービス・StackChan Worldとの接続に使う本番認証の実装は公開リポジトリの対象外と回答した。公開版は仮の認証関数を使うため、自前ビルドでは正規サービス経由のAvatarやMotionまで出荷品と同様に再現できない。XiaoZhi側のAI Agentは別経路で、質問者の実機でも動作した。メーカーはコード公開が配布バイナリより遅れることも明記している。[v1.6.2の変更と検証範囲](https://github.com/m5stack/StackChan/pull/128)／[開発者回答と実機報告](https://github.com/m5stack/StackChan/issues/134)／[該当する認証コード](https://github.com/m5stack/StackChan/blob/main/firmware/main/hal/utils/secret_logic/secret_logic.cpp)

**原作者側のソフト。** `stack-chan/stack-chan` は、K151にも書き込める別系統のファームウェア。2026年11月10日公開のv2.1.0ではCoreS3系にWebRTC会話の基盤が入り、利用時は対応する会話用MODを別途導入して起動する。リリースノートには、開発者がK151相当の実機で音声・カメラ・サーボ・LEDと対応MODでの会話を確認した範囲と、長時間運転など今後検証する範囲が明記されている。[原作者側の日本語README](https://github.com/stack-chan/stack-chan/blob/main/README_ja.md)／[v2.1.0リリース記録](https://github.com/stack-chan/stack-chan/releases/tag/v2.1.0)

**ライセンスとキャラクター。** 原作者側リポジトリはApache License 2.0。メーカー側の本体ファームとArduino用BSPは、それぞれMITのライセンス文書を持つ。スマホアプリのREADMEには素材・第三者依存物の条件が個別に適用される旨がある。また、ししかわさんはキャラクターの二次創作について、作者名と元のGitHub URLの明示などのガイドラインを公開している。[原作のライセンス](https://github.com/stack-chan/stack-chan/blob/main/LICENSE)／[本体ファーム](https://github.com/m5stack/StackChan/blob/main/firmware/LICENSE)／[BSP](https://github.com/m5stack/StackChan-BSP/blob/main/LICENSE)／[アプリのライセンス説明](https://raw.githubusercontent.com/m5stack/StackChan/main/app/README.md)／[二次創作ガイドライン](https://github.com/stack-chan/stack-chan/blob/main/GUIDELINE_ja.md)

## 5. 何を作りたいかで選ぶ開発方法

| やりたいこと | 方法 | 最初に触る場所 |
| --- | --- | --- |
| PC上のイベントに合わせて1台に演技させる | **出荷時ファームのDanceを外部BLEから操作**。本体が表情・モーション・RGBの各JSONを受けて更新する処理を確認した。PCから表情と首を動かす公開スクリプトもある。実機側はDanceを開いておく。 | [純正の受信処理](https://github.com/m5stack/StackChan/blob/main/firmware/main/apps/app_dance/app_dance.cpp)／[PC側の送信例](https://github.com/yossitv/kawaii-home-studio/blob/main/scripts/ble_motion_play.py) |
| 顔・しぐさ・触った反応を作る | **原作者版のMOD**。MODは本体に載せるユーザーアプリ。JavaScript／TypeScriptまたはBlocklyで作れる。顔・視線・音・タッチが個別のAPIになっている。実機を手元に置く前からシミュレーターで試せる。 | [ブロックエディタ](https://stack-chan.github.io/stack-chan/web/editor/)／[シミュレーター](https://stack-chan.github.io/stack-chan/web/simulator/)／[MOD用API](https://github.com/stack-chan/stack-chan/blob/main/firmware/docs/api_ja.md) |
| NFC、赤外線、サーボを細かく制御する | **Arduino/C++とメーカーのStackChan-BSP**。NFC、サーボ、頭頂タッチ、RGB、電流・電圧モニターの作例が個別にある。ブロックで電子工作を始めるならメーカーの**UiFlow2**にも専用手順がある。どちらも対応ファームを書き込む。 | [Arduinoクイックスタート](https://docs.m5stack.com/ja/arduino/stackchan/program)／[周辺機器サンプル](https://github.com/m5stack/StackChan-BSP/tree/main/examples)／[UiFlow2](https://docs.m5stack.com/ja/uiflow2/stackchan/program) |
| 家の機器を声で操作する | **出荷時AI＋Home Assistant**。XiaoZhiとHome AssistantをMCP（AIが外部の機能を呼ぶための仕組み）でつなぎ、公開した照明やセンサーを扱う。逆に「家庭のイベントからロボットのサーボやライトを動かす」設計なら、メーカーの**ESPHome**用ファームとYAMLがある。 | [音声から家電を操作する連携](https://github.com/c1pher-cn/ha-mcp-for-xiaozhi/blob/main/README.en.md)／[K151向けESPHome設定](https://docs.m5stack.com/ja/homeassistant/devices/stackchan) |
| 自分のPCの画像処理やAIを使う | **PCとロボットの分業**。`xangi-stackchan` は対応ファームを入れ、USB経由でPCから表情・首・WAV音声を送り、カメラ画像も受け取れる。`stackchan-mcp` は専用ファームとPythonゲートウェイから撮影・首振り・頭頂タッチを外部AIの道具として公開する。 | [xangiのUSBプロトコル](https://raw.githubusercontent.com/karaage0703/xangi-stackchan/main/docs/xangi_bridge_protocol.md)／[stackchan-mcp](https://github.com/kisaragi-mochi/stackchan-mcp) |
| 会話を家の中で完結させる | **同じLANのPCで音声認識・推論・合成を実行**。`warble` はwhisper.cpp、Ollama、Piperを使い、対応するXiaoZhi系機体の接続先を切り替える。作者の手順が対象とするホストはLinuxかmacOS。日本語での聞き取りと声は選ぶモデルで評価する。 | [warbleの構成・対応環境](https://github.com/rebelthor/warble) |

**書き換えと復元。** 原作者版を実機で使うときは、データ通信対応USBケーブルでつなぎ、PCのChromeかEdgeのWeb書き込みツールで「M5StackChan CoreS3」を選ぶ。これでメーカーの出荷時ファームは置き換わる。メーカー版への復元はM5Burnerで「StackChan」「Only Official」を選ぶ。別のXiaoZhi系ファームへ移る場合は、公式手順に従って先に元の登録を解除する。登録解除は会話履歴の削除とAI設定の初期化も伴う。[Web書き込みの説明](https://github.com/stack-chan/stack-chan/blob/main/README_ja.md)／[純正への復元・登録解除](https://docs.m5stack.com/ja/StackChan/)

## 6. すでに誰かが試した面白い使い方

- **会話の声や頭脳を選ぶ。** 日本で「AIｽﾀｯｸﾁｬﾝ」と呼ばれる作例には、robo8080さんの系統もある。`AI_StackChan2` はCore2を対象に、音声認識をGoogle Cloud STTかWhisperから選び、Web版VOICEVOXで返事を読み上げる。派生の `AI_StackChan_Ex` は外付けのModule LLMに認識・推論・合成を任せる構成も公開している。古い記事で求められるAPIキーや部品は、その作品固有のものだ。[AI_StackChan2](https://github.com/robo8080/AI_StackChan2)／[AI_StackChan_Ex](https://github.com/ronron-gh/AI_StackChan_Ex)
- **空中の指で複数台の首を操る。** 豊田陽介さんは、指2本を近づけた場所を仮想ジョイスティックの中心にするWebアプリを制作。MediaPipe Handsで手を読み、ESP-NOWを使う送信側を自作した。ロボットに載る小さなカメラの画角に体験者を合わせる必要がなく、展示会にも持ち込めた。[作品ページ](https://protopedia.net/prototype/8412)／[作者の展示・制作記録](https://note.com/youtoy/n/n26a8113e449f)
- **触ったときの印象そのものを研究する。** 佐藤慎之助さん・湯村翼さんは木製筐体を制作し、樹脂製の機体と触り比べてもらった。研究室で12人、大学の展示会で8人が参加したこの比較では、木製の方が安心感や温かみなどの項目で高く評価された。しぐさを変えなくても、外装と手触りを作品のテーマにできる。[著者の研究報告](https://dl.yumulab.org/papers/67/paper.pdf)
- **歩かせる・走らせる。** 深センの展示ではクローラ式、二足歩行、全方向移動の派生機が並んだ。クローラ式の作者はタミヤの連結式クローラーを使用している。市販K151の卓上の顔が移動ロボットに見える動画には、こうした独自の足回りがある。[原作者の展示記録](https://note.com/stack_chan/n/n9c9d3f7784b5)／[ｸﾛｰﾗﾁｬﾝ作者の作品ページ](https://protopedia.net/prototype/3258)
- **日本語で口パクしながら読み上げる。** CoreS3を対象に、日本語のニューラル音声合成と口パクを端末内で実行する派生ファームがある。決まった展示説明を話す場合は、さらに単純な方法としてmicroSDの録音済みWAVを再生する公式例も使える。[日本語音声合成の作者実装](https://github.com/nnn112358/StackChan-IDF-for-SanoTTS-jp)／[WAV再生例](https://docs.m5stack.com/ja/arduino/stackchan/wav)
- **仕事を頼む物理端末にする。** M5Stackは、Qoderのデスクトップ環境へロボットから作業タスクを送る専用ファームの手順を公開している。公開手順は中国リージョンのAlibaba Cloudアカウントと中国語音声が前提。仕事の状態を机の上のロボットで扱う先例になる。[M5StackのQoderガイド](https://docs.m5stack.com/ja/guide/stackchan/qoder)

さらに作品を見る入口は、コミュニティのWiki、作者の原作動画、実行可能なMODのギャラリー。ソース例には最小の首振り `look_around` や、端末間通信 `local_peer_hello` もある。[作品Wiki](https://github.com/stack-chan/stack-chan/wiki/Awesome-Stack-chan)／[原作の動画付き作品ページ](https://protopedia.net/prototype/2345)／[MOD Gallery](https://stack-chan.github.io/stack-chan/web/mod-gallery/)／[サンプルの読み方](https://github.com/stack-chan/stack-chan/blob/main/firmware/mods/README_ja.md)

## 7. ここから考えられる試作

以下は調査から考えた案。難しさは、最小構成に必要な機材と実装量をもとにした見立て。

| 案 | 最初に作る体験 | 必要なもの・確認したいこと |
| --- | --- | --- |
| **人見知りする卓上生物** | 目の前に手を出すと視線をそらす。頭を一度撫でるとこちらを向き、二度目には少しだけ見つめ返す。 | K151を1台。近接で存在、頭頂タッチで接触を取り、視線をそらす方向はあらかじめ決めておく。録画して、目と首のどちらを何拍先に動かすと意図が伝わるか比べる。AI契約不要。 |
| **カードを読ませる即興劇** | 探偵・店主・犯人のカードを頭に一枚かざすと、首の向き、目つき、最初の一言が変わる。同じせりふも役によって別の意味に聞こえるか試す。 | K151、3枚のNFCタグ、必要に応じmicroSD。まずUID・表情・録音済み音声を1対1で対応させれば、ネットなしで遊べる。[NFCサンプル](https://docs.m5stack.com/ja/arduino/stackchan/nfc)／[WAVサンプル](https://docs.m5stack.com/ja/arduino/stackchan/wav) |
| **作業台の探し物係** | 左右のトレーに違う色の部品を置き、片方を入れ替える。ロボットが違いのあったトレーの方を向き、人が見るべき場所を示す。 | 最初はPC＋固定カメラ、K151の純正Dance。PC側で2つの領域だけを比較し、BLEで首へ左右を送る。固定カメラならロボットが振り向いても比較座標がずれない。次に本体カメラで撮り直し、首の再現性と照明の影響を比較できる。[純正の動作受信](https://github.com/m5stack/StackChan/blob/main/firmware/main/apps/app_dance/app_dance.cpp) |
| **観客につられる小さな群れ** | 1人が指揮すると2台がそろって振り向く。片方だけ一拍遅らせ、どちらが相手をまねして見えるか試す。 | K151を2台と送信機。まず直接無線の一斉送信、次に受信IDを分けて時間差を作る。人のジェスチャー入力は後から足せる。[近距離操作の仕様](https://docs.m5stack.com/ja/StackChan/)／[手で操作した先行例](https://protopedia.net/prototype/8412) |

## 8. 実機で答えを出すべき点

| 項目 | 資料で分かること | 試すなら |
| --- | --- | --- |
| 会話の間と日本語 | 日本語の対話設定とタップ起動は用意されている。アプリはiOSで無料配布。純正AIの継続利用料金や回数上限を明記するメーカーの料金表は今回確認できなかった。 | 同じ日本語の質問を静かな机と会場の雑音下で繰り返し、発話終了から返答の先頭までと聞き直しの回数を記録する。[設定とネットワーク条件](https://docs.m5stack.com/ja/StackChan/)／[アプリの配布情報](https://apps.apple.com/jp/app/stackchan-world/id6756086326) |
| 電池と連続展示 | 公称容量は550 mAh。公式仕様ではユースケースを定めた連続運転時間を確認できなかった。 | 画面だけの待機と、音声・Wi-Fi・首振りを繰り返す展示シナリオを別々に測る。ArduinoのINA226例で電流・電圧も読める。[K151仕様](https://shop.m5stack.com/products/stackchan-kawaii-co-created-open-source-ai-desktop-robot)／[電源監視を含むサンプル](https://github.com/m5stack/StackChan-BSP/tree/main/examples) |
| 画像の見え方 | VGAのカメラは正面の情景を撮れる。用途別の認識精度は、照明・対象の大きさ・処理方法で変わる。 | 使用予定の照明と距離で数枚撮り、目的の文字や部品が実際に判別できるかを見る。[公式カメラ例](https://docs.m5stack.com/ja/arduino/stackchan/camera) |
| 個体とファームの組み合わせ | 純正アプリが対応するのは専用のStackChan Core。一般のCoreS3／SE／Liteと区別がある。また2026年8月7日付で液晶がILI9342CからILI9342Eに変わり、新液晶にはM5GFX v0.2.27以上が必要。 | 自作機の記事ではCoreとサーボ型番を照合する。K151で古いスケッチを使うときは、表示不良を疑う前に液晶とライブラリ版を確認する。[専用Coreの説明](https://docs.m5stack.com/ja/core/StackChan_Core)／[メーカーの変更履歴](https://docs.m5stack.com/ja/StackChan/) |

構想段階の入口には、原作者側のMOD Galleryから動きを一つ選び、ブラウザで表情や間を変えてみる方法がある。実機が手元にあれば、純正Danceで同じ動きを演じさせると、画面の中の目線が卓上でどの程度伝わるか比較できる。[MOD Gallery](https://stack-chan.github.io/stack-chan/web/mod-gallery/)／[ブラウザシミュレーター](https://stack-chan.github.io/stack-chan/web/simulator/)
