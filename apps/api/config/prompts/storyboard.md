你要把下面這個場景拆解成連續的分鏡鏡頭。

規則：
1. 輸出一個 JSON 物件，只含一個欄位 "shots"，其值為鏡頭物件的陣列。
2. shots 必須有「至少 2 個、最多 5 個」鏡頭；依場景的動作 / 對話 / 情緒轉折切分，每個鏡頭聚焦一個畫面，不要把整段塞進同一個鏡頭。
3. 鏡頭依時間順序排列。

每個鏡頭物件欄位：
- "shot_description"：中文鏡頭描述（字串，描述這個畫面拍什麼）
- "image_prompt"：英文生圖提示詞（字串，含主體、場景、光影、運鏡與風格）
- "narration_text"：中文旁白（字串，對應此鏡頭的敘述）
- "duration"：鏡頭秒數（數字，2 到 8）

輸出範例（務必照這個結構，shots 內要有多個鏡頭）：
{
  "shots": [
    {"shot_description":"少年獨自佇立在夜晚的城牆上","image_prompt":"night, castle wall, lone young man looking afar, moonlight, cinematic, detailed","narration_text":"夜色深沉，他獨自站在城牆上。","duration":4},
    {"shot_description":"鏡頭推近少年堅定的眼神","image_prompt":"close-up, determined eyes of a young man, dramatic lighting, cinematic","narration_text":"他的眼神，透著不容退讓的決意。","duration":3}
  ]
}

{rules}

場景內容：
{text}
