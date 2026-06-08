# HW4 反思報告

## 1. 我如何判斷「記憶有效」？這個指標為何不可被作弊？
我是透過作業提供的 benchmark 工具來判斷。這個指標不可被作弊，因為 `corpus.jsonl` 與 `queries.jsonl` 的內容與標準答案（Document ID）是固定的。不論模型多會「瞎掰」，檢索系統（Retrieve）必須確確實實地將正確的 ID 排在陣列前 K 名，程式才會給分。這將「主觀覺得 AI 有沒有變聰明」轉化為絕對客觀的數據檢驗。

## 2. 我的 benchmark 分數
### **純 BM25 基準：** 
    
- Small benchmark: Recall@5 = 0.810, MRR = 0.810, nDCG@5 = 0.802
- Large benchmark: Recall@5 = 0.838, MRR = 0.826, nDCG@5 = 0.795

### **改進後（Hybrid Retrieval - BM25 + Embedding）：** 
- Small benchmark: **Recall@5 = 0.905, MRR = 0.881, nDCG@5 = 0.880**
- Large benchmark: **Recall@5 = 0.863, MRR = 0.875, nDCG@5 = 0.833**

### **哪幾題純 BM25 接不到？為什麼？**
#### Small benchmark:
1. how big can an uploaded picture be?
2. when is the team sync meeting each week?
3. 我要怎麼把新功能慢慢開放給部分使用者？
4. 怎麼確認我的程式碼風格符合規範？
#### Large benchmark:
1. what package manager should I use?
2. how big can an uploaded picture be?
3. what payment provider do we use?
        
#### 原因：
**BM25 的字面落差天花板：**
     
純 BM25 依賴字面精準匹配，當查詢使用抽象概念（如 `what package manager should I use?`），而記憶記錄具體工具（如 `pnpm`）時，因詞彙無交集而完全漏接。


## 3. 系統哪些部分是確定性的、哪些是機率性的？為什麼這樣切？

### **確定性（Deterministic）：** 
Capture 的去重機制（SHA-256）、Store 的 JSON 讀寫，以及 Retrieve 的 BM25 計算公式。
### **機率性（Probabilistic）：** 
Agent 決定是否呼叫 `remember` 工具、生成回覆，以及 Hybrid 中 Embedding 模型的向量映射。
### **這樣切的原因：** 
我們必須用確定性的外殼來包住機率性的核心。記憶的存儲與檢索需要保證 100% 的穩定性與可重現性，如果檢索也交給 LLM 自由發揮，會面臨嚴重的幻覺與效能延遲。

## 4. 注入的 token 預算我設多少？太多 / 太少各有什麼代價？
我預設將預算設定為 2000 tokens。
- **太多：** 會排擠到模型處理當前任務與理解系統 prompt 的 Context Window，並且在本地端運行時，會顯著增加運算延遲與 VRAM 的負擔。
- **太少：** 若遇到需要多筆記憶拼湊的複雜情境，可能會因為截斷而漏掉關鍵的專案慣例或參數設定，導致 Agent 犯下已經被糾正過的錯誤。

## 5. 我的記憶外掛和 `/compact` 是互補還是競爭？
兩者是**互補**的關係，各自負責不同維度的記憶管理。
`/compact` 是針對「單一 Session 內」的短期工作區清理，用以避免當次對話過長導致 token 溢位；而我的記憶外掛負責的是「跨 Session」的長期知識保存，在 Agent 啟動前注入先備知識。兩者結合能讓模型在擁有歷史脈絡的同時，維持輕快的對話效能。

## 6. 我的自動記憶系統 vs 人工手寫 `PROGRESS.md`，各有何優缺點？何時寧可手寫？
### **自動記憶系統：** 
優點是零摩擦力，開發者在日常對話中順口提點，系統就會在背景默默記下，適合記錄零碎的專案慣例（例如：測試指令、偏好的變數命名風格）。缺點是若缺乏良好的矛盾偵測，容易累積雜訊。
### **何時寧可手寫 `PROGRESS.md`：** 
在開發明確架構的專案時，若遇到重大架構變更（例如資料儲存機制從 JSON 遷移至 SQLite），此時系統的 Spec 狀態、API 藍圖和待辦清單，更適合由開發者親自手寫 `PROGRESS.md` 來維持結構的嚴謹性與唯一真理源。

## 7. 環境記錄
- **後端 / 模型：** Ollama / Mistral
- **Python 版本：** 3.12.2
- **硬體與 VRAM：** MacBook Pro (Apple M3 晶片)
- **Context Size：** 8192
### 任務二實作說明與設計架構
為了解決純 BM25 的檢索極限並確保記憶系統的穩健性，我實作了以下三項進階功能：

#### 1. Hybrid Retrieval (混合檢索)
- **設計思想：** 為了結合 Lexical (字面匹配) 與 Dense (語義理解) 檢索的優勢，我將 BM25 分數與本地 `sentence-transformers` 模型 (`MiniLM-L12-v2`) 的向量相似度進行加權融合。
- **演算法細節：** 由於 Cosine 相似度的範圍介於 `[-1, 1]`，為了能與正規化後的 BM25 分數公平疊加，我透過 `(cosine + 1.0) / 2.0` 將其平移至 `[0, 1]` 區間。最終透過實驗，採用 `0.65 (BM25) + 0.35 (Embedding)` 的權重配比，成功在 Small Benchmark 上將 Recall@5 從 0.810 大幅提升至 0.905。

#### 2. 隱私過濾 (Privacy Filtering)
- **設計思想：** 在 Agent 捕捉記憶並寫入硬碟持久層 (`Capture` 階段) 之前，主動攔截並覆寫敏感資訊，確保開發過程中的機密不被意外留存。
- **實作細節：** 於 `core.py` 實作 `redact_secrets` 函式，利用多組 Regex 攔截 OpenAI Key (`sk-...`)、GitHub Token (`ghp_...`)，以及捕捉 `password=...` 或 `api_key=...` 等敏感鍵值對，統一替換為 `[REDACTED]` 標籤。

#### 3. 矛盾偵測 (Contradiction Detection)
- **設計思想：** 當專案架構變更（如 JSON 遷移至 SQLite）時，系統必須確立最新觀察為唯一真理源，實作「新記憶覆蓋舊記憶」邏輯以防 Agent 產生幻覺。
- **實作細節：** 在 `JsonStore.add()` 新增記憶時，我透過自訂的 `_conflict_keys` 函式偵測帶有 `config:`、`preference:` 或 `policy:` 前綴的群組標籤。當擷取到具備相同前綴的新記憶時，系統會透過 `intersection` 集合運算找出發生衝突的舊記憶，並在存檔前將舊記憶從陣列中剔除。
