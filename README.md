# 公众号配图与排版 Skills

把一篇写在飞书里的文章，变成可以直接粘贴进微信公众号编辑器的成品：先配图，再按固定样式排版，并在文末加上话题标签。

我在做社群内容运营时，把每篇文章的配图、排版等流程整理成了这两个 Skill。每篇的处理时间从约 2–3 小时缩短到约 30 分钟（本人估算，不是计时实验）。

## 两个 Skill

| Skill | 做什么 |
|---|---|
| [`feishu-article-images`](feishu-article-images/SKILL.md) | 读飞书文章，找出需要配图的位置；每处给 3 张有实质差异的候选（网络素材或 AI 生成）；用户选定后写回飞书，再交给下一个 Skill 排版。 |
| [`feishu-wechat-html`](feishu-wechat-html/SKILL.md) | 把飞书文章转成公众号可复制的 HTML，使用统一的暖金色样式；文末加 3–5 个话题标签；附带校验脚本，检查原文和粗体是否完整保留。 |

## 边界

- 只生成本地 HTML，不上传公众号、不创建草稿、不发布。
- 不改写原文；排版只作用于本地输出。
- 飞书读写依赖 `lark-doc`，AI 生图依赖 `imagegen`，需要另外安装。

## In English

Two agent skills for turning a Feishu (Lark) article into a paste-ready WeChat Official Account post: pick images (three candidates per spot), then render house-style HTML with tail hashtags and a validation script. Local output only; nothing is published automatically.
