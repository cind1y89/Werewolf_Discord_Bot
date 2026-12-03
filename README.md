# 🐺 Discord 狼人殺機器人（Werewolf Bot）

這是一個可以在 Discord 伺服器中自動主持狼人殺的機器人，支援自動發牌、夜晚行動、白天討論、警長選舉、投票及勝利判定。

> 所有機器人訊息皆使用**繁體中文**。

---

## 一、準備工作

開始之前，請先準備：

- **Python 3.9 或更新版本**：https://www.python.org/downloads/
- **Discord 帳號及伺服器**
- **Discord Bot Token**：https://discord.com/developers/applications

---

## 二、建立 Discord Bot

1. 開啟 [Discord Developer Portal](https://discord.com/developers/applications)。
2. 點擊 **New Application**，建立機器人。
3. 進入左側 **Bot** 頁面。
4. 開啟 **Server Members Intent**。
5. 複製 **Bot Token**，稍後會使用。
6. 進入 **OAuth2 → URL Generator**。
   - 勾選以下 Scopes：
     - `bot`
     - `applications.commands`
7. 設定機器人所需權限，產生邀請網址。
8. 開啟邀請網址，將機器人加入 Discord 伺服器。

---

## 三、Discord 權限設定

### 玩家權限
- 建議一般玩家不要擁有「管理者（Administrator）」權限，以免看到其他玩家的私人身分頻道。

### Bot 權限
請開啟以下權限：

**一般權限**
- 檢視頻道
- 管理頻道
- 管理身分組
- 管理暱稱
- 禁言成員

**文字頻道權限**
- 傳送訊息和建立貼文
- 嵌入連結
- 讀取歷史訊息

**語音頻道權限**
- 連接
- 說話
- 使用音效版
- 使用語音活動
- 將成員靜音
- 將成員拒聽
- 移動成員
- 設定語音頻道

> 另外，請確認 Bot 的身分組順位及頻道權限設定正確。

---

## 四、安裝及設定

### 🪟 Windows

#### 1. 下載專案
將專案下載並解壓縮，在專案資料夾內開啟 **PowerShell** 或 **命令提示字元（CMD）**。

#### 2. 建立虛擬環境
```powershell
python -m venv .venv
```

#### 3. 啟動虛擬環境
- **Windows PowerShell：**
  ```powershell
  .venv\Scripts\Activate.ps1
  ```
- **Windows 命令提示字元（CMD）：**
  ```cmd
  .venv\Scripts\activate.bat
  ```

#### 4. 安裝必要套件
```powershell
pip install -r requirements.txt
```

#### 5. 設定 Bot Token
在專案根目錄建立 `.env` 檔案，輸入：
```env
DISCORD_TOKEN=你的Discord機器人Token
```
儲存即可。

---

### 🍎 macOS

#### 1. 下載專案
將專案下載並解壓縮，使用終端機（Terminal）進入專案資料夾。

#### 2. 建立虛擬環境
```bash
python3 -m venv .venv
```

#### 3. 啟動虛擬環境
```bash
source .venv/bin/activate
```

#### 4. 安裝必要套件
```bash
pip install -r requirements.txt
```

#### 5. 設定 Bot Token
在專案根目錄建立 `.env` 檔案，輸入：
```env
DISCORD_TOKEN=你的Discord機器人Token
```
儲存即可。

> ⚠️ **請勿公開或分享自己的 Token。**

---

## 五、啟動機器人

在專案資料夾的終端機輸入：
```bash
python bot.py
```

成功啟動後，會顯示：
```text
Bot 已上線：機器人名稱
```
請保持終端機開啟，關閉程式後機器人就會離線。

### Python 更新後無法啟動？
如果更新 Python 後虛擬環境失效：

1. 刪除專案中的 `.venv` 資料夾。
2. 重新建立虛擬環境並安裝套件：

- **Windows（PowerShell）：**
  ```powershell
  python -m venv .venv
  .venv\Scripts\Activate.ps1
  pip install -r requirements.txt
  python bot.py
  ```
  *(若使用 CMD，請將第二行改為 `.venv\Scripts\activate.bat`)*

- **macOS：**
  ```bash
  python3 -m venv .venv
  source .venv/bin/activate
  pip install -r requirements.txt
  python bot.py
  ```

---

## 六、遊戲操作

### 可用指令

| 指令 | 功能 |
| :--- | :--- |
| `/werewolf` | 建立新的狼人殺遊戲 |
| `/reset` | 強制結束並重置目前遊戲 |

### 遊戲流程
1. 在 Discord 輸入 `/werewolf`，建立遊戲大廳。
2. 玩家點擊 **加入遊戲**。
3. 點擊 **設定遊戲**，選擇角色配置、勝利模式、遊戲時間及規則。
4. 點擊 **開始發牌**。
5. 確認遊戲配置後，點擊 **確認開始**。
6. 每位玩家前往自己的 `seat-N` 私人頻道查看身分。
7. 所有玩家準備完成後，點擊 **天黑請閉眼**，正式開始遊戲。

### 測試功能
- **加假人**：加入虛擬玩家，用於測試。
- **全部身分**：顯示所有玩家的角色身分，用於測試。

> ⚠️ **正式遊戲請勿使用測試功能，以免影響遊戲公平性。**

---

## 七、新增或修改角色

角色資料存放於：
```text
data/roles/
```

依照陣營分類：
- `villager/`：好人陣營
- `werewolf/`：狼人陣營
- `third_party/`：第三方陣營

### 新增角色時：
1. 在對應陣營資料夾建立 JSON 檔案。
2. 參考現有角色的格式進行修改。
3. 角色類型請參考 `data/roles/roleType.md`。
4. 確認角色技能已經在遊戲程式中實作。

> ⚠️ **尚未實作的角色技能不會執行，但角色仍可能正常發牌。**

---

## 八、常見問題

**Q：機器人無法上線？**
- 檢查 `.env` 中的 Token 是否正確。
- 確認已安裝所有必要套件。
- 檢查終端機是否出現錯誤訊息。

**Q：找不到 `/werewolf` 指令？**
- 確認機器人已成功上線。
- 確認邀請時有勾選 `applications.commands`。

**Q：機器人無法建立私人頻道？**
- 檢查是否有「管理頻道」權限。
- 確認 Bot 的身分組順位及頻道權限。

**Q：Python 更新後無法啟動？**
- 刪除 `.venv` 資料夾。
- 重新建立虛擬環境並安裝套件。

**Q：更多安裝問題？**
- AI 是你的好夥伴。

---

## 九、特別鳴謝 🙏

感謝所有協助測試、提供建議及回報問題的夥伴！  

### 🐺 魚之國測試人員
- 金魚
- 土魚
- 醃漬魚
- 傻盧魚
- 魚仔
- 水母魚
- ㄈ魚
- 白鯨
- 發發
- 蝶影
- （持續新增中）

🐺 **祝大家遊戲愉快！**