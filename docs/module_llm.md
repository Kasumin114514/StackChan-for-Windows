# LLM630 Compute Kit（K143）でローカル会話

**Module LLM は未実装（LLM630 実機との連携）です。** 会話画面、LAN 通信クライアント、セットアップ用スクリプトを用意し、模擬応答でテストしています。実機の接続、音声認識、会話の一連の動作は未確認です。 以下は接続後に試すための手順です。

ｽﾀｯｸﾁｬﾝをWindows PCにUSBでつなぎ、K143を同じLANに接続します。K143のWhisper-tinyが音声を文字に変換し、Qwen2.5 0.5Bが返答を生成します。Windowsが返答の読み上げ音声を作り、ｽﾀｯｸﾁｬﾝのスピーカーから再生します。会話の文字と音声はアプリ内のメモリで扱います。会話にクラウドのアカウント、APIキー、API利用料は不要です。[StackFlowのローカルAPI](https://docs.m5stack.com/ja/stackflow/openai_api/intro)

## 届いた日に行うこと

1. **K143を起動します。** 付属のヒートシンクを取り付け、USB-Cから5 V / 2 Aで給電します。Ethernetケーブルで、Windows PCと同じ家庭内ルーターにつなぎます。初回はK143からM5Stackのパッケージ配布元にアクセスできる状態にします。[K143の同梱品・電源仕様](https://docs.m5stack.com/ja/core/LLM630_Compute_Kit)
2. **K143のIPv4アドレスを調べます。** ルーターの接続機器一覧に表示されたアドレスを使えます。不明ならK143の `UART` と書かれたUSB-C端子を、データ通信対応のUSBケーブルでPCにつなぎます。`Setup-LLM630.cmd` をダブルクリックし、最初の入力欄を空のままEnterで進めます。新しく表示されたCOM番号を入力し、Enterを押してログイン画面を表示します。公式ガイドのUARTログイン情報で入ったら `ifconfig` を実行し、Ethernet欄の `inet` のIPv4アドレスを控えます。コンソールは `Ctrl+]` で終了できます。[K143のEthernet・UART・SSH接続ガイド](https://docs.m5stack.com/en/compute/llm630_compute_kit/config)
3. **セットアップを実行します。** `Setup-LLM630.cmd` を開き、控えたIPv4アドレスを入力します。初回のSSH接続では対象のK143であることを確認してホスト鍵を登録し、公式ガイドのSSHログイン情報に従います。ボードにStackFlowと会話用モデルが入り、日本語のサンプルで文字起こし・返答・Windows読み上げを確認します。「セットアップ完了」が出ると、接続先のIPがこのアプリに保存されています。[K143のパッケージ更新ガイド](https://docs.m5stack.com/en/compute/llm630_compute_kit/software)

PCに事前取得したモデルやStackFlowのパッケージがある場合は、K143のAPTが選ぶパッケージと照合してLAN経由で転送します。配布版などでキャッシュがない場合や、公式配布の版が変わった場合は、K143が必要なものをパッケージ配布元から取得します。

## アプリで話す

1. `StackChan.exe` を開きます。声で会話するときは、通常版の **ｽﾀｯｸﾁｬﾝ本体** を上部の「USB接続」で接続します。文字会話にはPCとLLM630のLAN接続を使います。
2. 上部の **「モード切替」→「Module LLM 会話モード」** の順に進みます。起動先を選ぶチェック欄の操作や再起動は不要です。歩行 Wi-Fi に接続中の場合は歩行を停止し、先に切断してください。IP欄にアドレスがあれば自動で接続を確認します。IP欄が空の場合やIPが変わった場合は、K143のIPを入力して「接続確認」を押します。画面上部でLANとUSBの接続状態を別々に確認できます。
3. 「録音開始」を押し、「録音中」の表示が出たら話します。「録音終了」を押すか、8秒で録音が終わります。認識した文章と返答が「会話の内容」に表示され、返答を本体が読み上げます。
4. 文字で試すときは入力欄から「文字で送る」を押します。USB接続前でも、Module LLMから文字の返答を確認できます。
5. 「本体操作に戻る」で直前の画面に戻ります。左メニューで別の機能を開くこともできます。続いている録音や返答待ちは中止し、USB接続と内蔵カメラの状態を保ちます。

録音中は本体がマイクを使い、録音終了後にスピーカーへ戻ります。返答の再生が終わってから次の録音を始めてください。「中止」や別の画面への移動で録音や返答の処理を中止できます。アプリはLANのプライベートIPまたは同じPCのローカルアドレスへ直接接続します。

## 接続できないとき

- **UARTのCOMが増えない**場合は、端子の印字とデータ通信対応ケーブルを確認します。このPCでは `.cache\llm630\CH9102_VCP_SER_Windows.exe` にM5Stack配布のドライバーを用意しています。必要になったらインストールしてK143をつなぎ直します。[M5StackのUSBドライバー](https://docs.m5stack.com/en/download)
- **SSHに接続できない**場合は、K143とPCを同じLANに接続し、K143の現在のIPを再確認します。K143の起動直後は少し待ってから試します。
- **パッケージ導入が途中で終わる**場合は、K143からインターネットにつながることを確認し、同じIPでセットアップを再実行します。導入済みで会話だけを試す場合は、PowerShellでこのフォルダを開き、`.\Setup-LLM630.cmd --check 192.168.1.50` の例のIPを置き換えて実行します。
- **アプリで接続確認が通らない**場合は、同じLANのブラウザから `http://K143のIP:8000/v1/models` を開きます。IP部分は実際のIPv4アドレスに置き換えます。[StackFlowのモデル一覧](https://docs.m5stack.com/ja/stackflow/openai_api/models)

## Module LLM Kit（K144）を使う場合

LLM MateのEthernetをLANにつなぎ、公式ガイドでAX630C用APTリポジトリを設定します。K144の端末で以下を実行し、アプリの「モード切替」から「Module LLM 会話モード」を開き、K144のIPを入力します。[K144の接続ガイド](https://docs.m5stack.com/en/compute/module_llm/config) ／ [K144のパッケージ更新ガイド](https://docs.m5stack.com/en/compute/module_llm/software)

```sh
apt update
apt install lib-llm llm-sys llm-llm llm-whisper llm-openai-api \
    llm-model-qwen2.5-0.5b-p256-ax630c llm-model-whisper-tiny
systemctl restart llm-openai-api
```
