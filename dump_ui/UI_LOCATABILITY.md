# 大江新闻 UI 控件可定位性分析（uiautomator2）

> 结论先行：**可以，替换成本很低。** 除「大江号」tab 是 WebView 外，几乎所有原生控件都带稳定的
> `com.jxnews.jxttn:id/*` resource-id，关键按钮还带 text / content-desc，u2 能精确、稳定定位，
> 无需依赖硬编码坐标或 OpenCV 模板匹配。

数据来源：`dump_ui/*.locatable`（UTF-8 明文），由 `dump_ui.py` / `nav_dump.py` 生成。
设备 `cupid` 900x1600，包 `com.jxnews.jxttn`。

## 各 tab 概览

| 页面 | 节点总数 | 可定位数(有 id/text/desc) | 纯坐标依赖 | 说明 |
|---|---|---|---|---|
| 新闻(首页) | 171 | 132 | 39 | 顶部 tab、新闻列表、底部听新闻条均可定位 |
| 视频 | 92 | 74 | 18 | 直播/热点/拍客/精选子 tab + 直播卡片齐全 |
| 我的 | 150 | 109 | 41 | 昵称/积分/任务入口/底部导航全部命中 |
| 活动 | 106 | 79 | 27 | 纯图片 banner，标题多为空 text，价值低 |
| 大江号 | 61 | 49 | 12 | **WebView**（`bwv_news_tab`），内部内容 u2 看不到 |

> 「纯坐标依赖」节点绝大多数是容器类布局（LinearLayout/FrameLayout/ViewGroup），本身无需定位；
> 真正需要点击的控件几乎 100% 可定位。

## 关键控件 → u2 定位方式对照

### 底部导航栏（全局，5 个 tab）
容器 `id=news_main_bottom_tab_id`，每个 tab 有 `rtv_TabText`：
`text='新闻' / '大江号' / '视频' / '活动' / '我的'`。注意这些 TextView `clickable=false`，
但 u2 `.click()` 按 bounds 中心点击，仍生效；「我的」额外有 `id=main_tab_mine` 且 `clickable=true`。

### 新闻页 tab（看新闻 / 听新闻）
- 顶部子 tab `id=tv_tab`：`text` 依次为 推荐 / 24小时 / 时政 / 赣超 / 江西 / 问政 / 党建 / 时评
- 新闻列表项：`id=tv_title`（标题）、`rtv_source`（来源）、`rtv_time`（时间）、`civ_pic_with_tag`（配图）
- 轮播：`id=img_banner`、`tv_bannerTitle`
- 底部听新闻播放条：`id=listen_title`（标题）、`listener`（播放图标）、`listener_close`（关闭）、`bg`（整栏 clickable=true）

### 视频页 tab（看视频 / 看直播）
- 顶部子 tab `id=tv_tab`：`text='直播' / '热点' / '拍客' / '精选'`
- 直播卡片：`id=tv_title`（标题）、`rtv_LiveTimenews`（时间）、`civ_playButton`（播放按钮）、
  `newstagtext`（`直播预告` / `直播回顾` 角标）、`fl_video`

### 我的页（登录 / 积分 / 任务入口）
- 头部：`rtv_nickName`（昵称）、`score`（积分）、`follow`（关注）、`fans`（粉丝）、`person_detail`
- 任务宫格 `id=task_recycler` → 子项 `id=name`：`text='听新闻' / '看新闻' / '看视频' / '发作品'`
- 上部宫格 `recycler_view` → `rtv_ContentName`：发布 / 消息 / 收藏 / 区县漫游 / 评论 / 志愿服务 / 问政江西 / 报料 / 邀请好友 / 本月积分

## 现有硬编码坐标 → u2 等价写法

| 现有代码位置 | 硬编码坐标 | 建议 u2 写法 |
|---|---|---|
| `task_watch_video` 切视频 tab | (450,1550) | `d(text="视频").click()` |
| `task_listen_news`/`task_watch_news` 切新闻 tab | (90,1550) | `d(text="新闻").click()` |
| `task_watch_video`「热点」 | (400,85) | `d(resourceId="com.jxnews.jxttn:id/tv_tab", text="热点").click()` |
| `task_watch_living_video`「直播」 | (310,85) | `d(resourceId="...:id/tv_tab", text="直播").click()` |
| `task_watch_news`「看热榜」 | (380,175) | 需确认「热榜」对应哪个 `tv_tab`；`x=380` 落在 `时政`(258-322) 与 `赣超`(352-416) 之间，推测是 `赣超`，需人工核对 |
| `task_watch_news` 新闻列表项 | y=509+i*99 | `d(resourceId="...:id/tv_title")` 按下标 |
| `task_listen_news`「听新闻」入口 | (70,1440) | `d(resourceId="...:id/name", text="听新闻")`（我的页）或 `d(resourceId="...:id/listener")`（新闻页底部条） |
| 直播按钮匹配 | OpenCV 模板 `LIVING/`LIVE_VIDEO_BTN_PATH` | `d(resourceId="...:id/civ_playButton")` 或 `d(resourceId="...:id/newstagtext", text="直播")` |

## 需要注意的坑

1. **WebView 盲区**：「大江号」tab 内容是 WebView，u2 只能看到 `bwv_news_tab` 一个节点，内部无法定位。
   若未来任务涉及它，仍需坐标/模板，或开启 WebView 远程调试。当前四个任务不涉及。
2. **clickable=false 的按钮**：底部 tab、`tv_tab`、`name` 宫格项等 `clickable=false`。
   u2 `.click()` 会自动取 bounds 中心点 tap，通常仍生效；但极个别控件中心点可能被遮挡，必要时用 `bounds` 手算坐标。
3. **纯图片区域**：「活动」页 banner、我的页宫格 icon 无文字，仅靠 `img_banner`/`icon` id，区分具体项要靠下标。
4. **列表滚动加载**：新闻/视频列表是 RecyclerView + ViewPager，未加载的 item 不在 hierarchy 里，
   定位前需先 `d.swipe` 滚动到目标可见，再 `d(resourceId=...)` 定位（与现有模板匹配的滑动流程一致）。

---

# 补充：视频播放相关（实测，含对上面推测的更正）

## 更正

先前根据 `(380,175)看热榜` 对不上就推断"原代码坐标已失效"，**这个判断是错的**，特此更正。
原 `task_watch_video` 的坐标其实对应的是**全屏竖屏播放器**，并非热点列表：

| 原代码坐标 | 实际控件 | 位置 |
|---|---|---|
| `(850,1450)` 分享按钮 | `civ_share`（右侧操作栏） | `[800,1414][900,1504]` 中心 (850,1459) |
| `(100,1380)` 复制链接 | `rtv_itemLayout_title` text=`复制链接` | `[20,1344][190,1463]` 中心 (105,1403) |

## 两种播放形态

1. **内嵌播放**：在「视频 → 热点」列表里点卡片，视频在卡片内用 ExoPlayer 播放。
   容器 `ll_videoLayout` → `cv_videoContent` → `pv_playerView` → `playerView`。
2. **全屏竖屏播放器**：`fl_VerticalContent` → `vvp_video`(竖向 ViewPager) → 全屏 `playerView`。
   右侧操作栏 `ll_zanPingLunShare`：`itl_bottom_zan`(点赞) / `itl_comment`(评论) / `civ_share`(分享)，
   左上角 `img_back`(返回)。**分享面板**（`topRecyclerView` + `bottomRecyclerView`）里有
   `复制链接`、`举报` 两项，另有 `tv_cancel`。

> 实测路径：点列表卡片 → 内嵌播放；**再点一次内嵌播放器（`pv_playerView`）→ 进全屏**。
> 全屏页里上滑切下一个视频（竖向 ViewPager），左上角 `img_back` 退出。
> 注意：全屏翻页需要**大滑动**（约 900px，如 1200→300）；300px 的短滑翻不了页。

## 播放进度（可用信号）

`exo_bottom_progress` 的 **content-desc 就是当前播放位置**，实测与真实时间同步推进：

```
t=0.0s desc='00:33'   t=7.5s desc='00:40'   t=15.0s desc='00:48'   t=19.5s desc='00:53'
```

整个页面**只有一个** `exo_bottom_progress` 节点（只有一个活跃播放器）。

## 实测踩到的坑

1. **卡片时长不可信**：卡片内的 `rtv_video_time` 由 RecyclerView 复用，滚动后不刷新。
   实测同一视频出现两个节点，一个 `h=687` 报 `02:42`（正确），另一个被回收的 `h=503`
   报 `00:18`（是上一个视频的值）。**不要用列表里的时长做判据。**
2. **裁切残条**：滚动后顶部会残留高度很小的重复节点（实测 `h=91`），其子控件文本会串位，
   按高度过滤可剔除。
3. **卡片点击是播放/暂停开关**：若点击时已有视频在播，这一下可能是「暂停」，进度会冻住。
4. **切换视频后进度不清零**：进度控件会短暂保留上一个视频的结束值，直接判"停滞"会提前结束。

## 仍未解决

**「视频播完」的可靠判据没找到。** 试过两种都不可靠：

- `ll_complete` 浮层：实测播完后**不出现**（三轮等待全部超时），它不是完成信号。
- 进度停滞：受坑 3、4 影响，实测出现过 `00:06`、`00:23` 这类明显提前的误判。

最终方案：放弃判完播，**每个视频固定观看 30~40 秒**（与原实现一致），
走全屏播放器 + 分享复制链接的原路径。若将来要精确判完播，
可从进度 desc 推进结合全屏页的时长显示继续试探。

## 最终实现（task_watch_video，全屏路径）

```
视频tab → 热点子tab → 点卡片(内嵌播放) → 点内嵌播放器(进全屏)
循环 N 次：
    civ_share(分享) → 复制链接 → 读剪贴板 → open_url → back
    观看 30~40 秒
    大幅上滑(1200→300) 切下一个视频（用 tv_title 变化可校验切换成功）
img_back 退出全屏
```

---

# 补充 2：听新闻 / 直播 / 新闻详情页控件（实测）

## 听新闻播放页（新闻页底部条点开，是 dialog_root 弹层）

| 控件 | id | 说明 |
|---|---|---|
| 分钟数 | `playtime` | **TextView，text='已听 407 分钟'** —— 百度 OCR 可整体去掉 |
| 播放/暂停 | `stop` | 大圆钮，状态文字在 `stop_txt`（'播放'=暂停态 / '暂停'=播放中） |
| 上/下一条 | `left` / `right` | |
| 关闭 | `close` | 左上角 [29,329]（注意直播页关闭键也是 `close` 这个 id） |
| 其他 | `speed`/`speed_txt`、`timing`/`countdown`(定时)、`detail`(查看原文)、`share` | |
| 节目单 | `tab_name`(大江-要闻(专题)/听新闻快讯) + `recycler` 内 `title`/`source_txt`，播放中的条目有 `wave` 动画 | |

新闻页底部「听新闻」条：`bg`（整条，clickable）、`listen_title`、`listener`（右侧播放图标）、`listener_close`、`hour`。
原代码的 `(70,1440)` 就是点这个条。

## 直播播放页（视频页「直播」子 tab 点卡片进入）

| 控件 | id | 说明 |
|---|---|---|
| 关闭 | `close` | 右上角 [842,87]（即原坐标 (857,98) 对应的按钮） |
| 标题 | `liveTitle` | 另有 `tvWatchNum`(观看86万)、`tvCommentNum` |
| 播放器 | `videoPlayer` / `playerView` / `exo_bottom_progress` | 回顾类有进度（desc 为当前位置） |
| 评论入口 | `sendMsg` / `tv_text_hint`(发表评论) | |

直播列表卡片：容器 `sigleliveroot`，角标 `newstagtext`（**直播预告**=未开播/**直播回顾**=可看；
若在播会有「正在直播」），播放钮 `civ_playButton`（与角标同序）。
原模板 LIVING/LIVE_VIDEO_BTN 对应的就是这两类角标。

## 新闻详情页

| 控件 | id | 说明 |
|---|---|---|
| 标题 | `tv_title` | 另有 `tv_timeAndReadCount`、`tv_newsSources` |
| 正文 | `bwv_news_detail` | **WebView，u2 读不到内容**，生成评论仍需截图 OCR |
| 返回 | `imb_left_one` | |
| 发表评论 | `rtv_bottom_comment` | 底栏（原坐标 (100,1560)） |
| 评论输入框 | `et_content` | EditText；中文输入走无障碍 set_text（AdbKeyboard 装不上、adb input text 发不了中文） |
| 发送 | `rtv_submit` | text='发送'（原坐标 (820,1490)） |

## 子 tab 条目 id 差异（坑）

- 「推荐」子 tab：条目标题是 `tv_title`
- 「24小时」子 tab：时间线页，条目标题是 `title`，且日期列（'18日'…）也用 `title`，按内容过滤

## 公共坑（三个任务迁移中实测）

1. **残留页面恢复**：上轮残留的弹层/输入法/详情页会叠多层返回栈，
   找不到底部导航时要逐层按返回（实测最多 3 层），再不行重启 App。
2. **`close` id 冲突**：听新闻弹层和直播页的关闭键都叫 `close`，但分别在不同页面上下文使用，不冲突。
3. **中文输入**：`adb shell input text` 发不了中文，u2 的 `send_keys` 依赖的 AdbKeyboard
   在本环境装不上；用无障碍 `ACTION_SET_TEXT`（u2 的 `set_text`）绕过，实测可用。
---

# 补充 3：积分任务与积分明细（实测）

## 每日任务要求（实测）`n`n- 听新闻：累计 60 分钟，获得 20 积分。`n- 看视频：观看 10 个视频，获得 10 积分。`n- 去分享：分享 12 个稿件，获得 12 积分；当前脚本在看视频流程中完成。`n`n## 我的页入口
- 积分数字：`id=score`，可进入原生「积分明细」页。
- 积分任务卡片：位于 `id=task_recycler` 下方，任务名称使用 `id=name`：
  `听新闻 / 看新闻 / 看视频 / 发作品`。
- 页面视觉上的「积分任务」标题没有独立 text 节点；任务卡片本身和「积分明细」入口可以正常操作。
- 积分任务页是 WebView（`id=bwv_news_tab` / WebView），任务进度和状态仍可通过无障碍文本读取，例如：
  - `听新闻 20/20分 已完成`
  - `看视频 0/10分 未完成`
  - `去分享 2/12分 未完成`

## 原生积分明细页
顶部积分数字 `id=score` 打开的是原生列表，控件如下：

| 页面元素 | resource-id | 说明 |
|---|---|---|
| 返回 | `imb_left_one` | 返回我的页 |
| 列表 | `recyclerView` | 积分记录列表 |
| 记录名称 | `title` | 如听新闻 / 看视频 / 去分享 / 签到 |
| 记录时间 | `time` | 如今天 22:52 |
| 记录分值 | `point` | 如 +1 / +6 / +10 |

任务执行结果最终以“我的 → 积分任务”页面为准。该页面是 WebView，
可读取任务名称、`当前/上限分` 和 `已完成/未完成`。
`积分明细` 仅保留为人工排查入口，不再作为自动任务判定依据。
入口控件为 `id=top_thumb`，WebView 容器为 `id=bwv_news_tab`。

证据文件：
- `dump_ui/points_home_screen.png`
- `dump_ui/points_task_manual.png`
- `dump_ui/points_task_manual_scroll_1.png`
- `dump_ui/points_task_manual.xml`
- `dump_ui/points_task_manual_scroll_1.xml`


## 当前版本视频实测补充

- 全屏入口：列表内点击视频卡片后，点击播放器左下相对区域进入全屏；播放器中心可能被 Qzone 分享浮层覆盖。
- 全屏页可能不暴露 `exo_bottom_progress`，无法可靠判断播放完成。
- 当前策略：每个视频在全屏页停留 30 秒。
- 切换视频：优先上滑并校验 `tv_title` 变化，失败后再尝试下滑；上下滑都无效时重新进入全屏。
- 去分享：当前分享面板只提供「复制链接/举报」，是否计分最终以“积分任务”页面的 `去分享 x/12` 为准。
