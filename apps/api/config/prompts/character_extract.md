從以下小說內容抽取主要角色。輸出 JSON 陣列，每個元素為一個物件，欄位：

- "name"：角色名稱（字串）
- "aliases"：別名（字串陣列，可為空陣列）
- "description"：角色簡介（字串）
- "appearance"：外貌特徵（字串，供生圖參考）

輸出範例：
[{"name":"林動","aliases":["林公子"],"description":"故事主角，性格堅毅。","appearance":"黑髮少年，身著青衫。"}]

{rules}

小說內容：
{text}
