# 持续任务清单

用 `manifest.json` 保存选择与来源，使另一个会话能准确继续。下面是一个位置的示例；每个完成位置实际必须有三张候选。字段未知用 null，不编造。路径相对文章素材目录；source_url 是出处页面，不是搜索结果链接。

```json
{
  "article_url": "https://example.feishu.cn/docx/TOKEN",
  "article_title": "文章标题",
  "revision_id": null,
  "status": "awaiting_selection",
  "html_output": {
    "directory": "wechat-html",
    "source_revision_id": null,
    "validation_result": null,
    "preview_checked": false
  },
  "positions": [
    {
      "id": "01",
      "anchor_block_id": null,
      "anchor_quote": "对应段落的原句",
      "placement": "after",
      "visual_job": "帮助读者理解这一段的具体讯息",
      "candidates": [
        {
          "id": "1A",
          "kind": "archive",
          "title": "候选标题",
          "meaning": "图像表达什么",
          "choose_if": "适合何种表达重点",
          "local_path": "images/1A.png",
          "source_url": "https://example.com/source-page",
          "image_url": "https://example.com/image.png",
          "credit": "已核实的作者或机构",
          "license_status": "未核实",
          "proposed_caption": "图片来源：机构；摄影：作者。",
          "generation": null,
          "visually_checked": true
        }
      ],
      "selected_id": null,
      "written_image_block_id": null,
      "write_status": "not_written"
    }
  ]
}
```

`kind` 可取 photo、archive、promotional、ai_illustration、ai_simulated_photo。AI 候选的 generation 记录 `{ "date": "YYYY-MM-DD", "method": "built-in image_gen", "prompt": "实际最终提示词" }`；网络出处字段为 null。检索来源与作者不同则分开记录，不将转载网站当作摄影者。

文章快照另存本地源文件；可按需增加 history、旧图 token、已核实授权链接等字段。重做候选保留旧编号与历史，新文件不覆盖已选图片。
