"""The row order is also used for PET:try and PET:read on CoreS3."""
GESTURES = (
    ("ひと押し", "短く触れて離す"),
    ("ダブルタップ", "続けて2回触れる"),
    ("前へなでる", "後ろから前へ"),
    ("後ろへなでる", "前から後ろへ"),
    ("長押し", "約1秒触れて離す"),
)
# Spoken line, basic expression, relative neck animation, label.
CUES = (
    ("なあに？",                  "startled", "Peek", "ひょこっ"),
    ("はーい、呼んだ？",          "oneeye",   "Nod", "お返事"),
    ("こっちだよ！",              "stare",    "Look", "きょろきょろ"),
    ("わーい、うれしいな",        "jolly",    "Dance", "大よろこび"),
    ("二回も！　やったあ！",      "gleam",    "Bounce", "わくわく"),
    ("次は、ぼくの番！",          "mischief", "Look", "いたずら"),
    ("なでなで、ありがとう！",    "grin",     "Nod", "ありがとう"),
    ("照れちゃうなあ。",          "blush",    "Shy", "照れ隠し"),
    ("だいすき！",                "flutter",  "Bounce", "きゅん"),
    ("えへへ、くすぐったいよ",    "fluster",  "Shake", "くすぐったい"),
    ("もっとなでて！",            "gleam",    "Peek", "おねだり"),
    ("そこそこ、上手だね！",      "content",  "Sway", "ごきげん"),
    ("きもちいい〜",              "content",  "Sway", "うっとり"),
    ("ふわあ、眠くなっちゃった。","doze",     "Sleep", "うとうと"),
    ("もうちょっと、このまま。",  "blush",    "Shy", "甘えんぼ"),
)
MOTIONS = {
    "Peek": "上を向く", "Nod": "うなずく", "Look": "左右を見る", "Dance": "左右に弾む",
    "Bounce": "2回うなずく", "Shy": "少し横を向く", "Shake": "小さく首を振る",
    "Sway": "ゆっくり左右へ", "Sleep": "ゆっくりうなずく",
}
