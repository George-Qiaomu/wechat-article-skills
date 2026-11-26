# Warm-gold WeChat house style

These are George's confirmed defaults. A user's explicit request for the current article overrides them.

| Element | Default |
|---|---|
| Body | 16px sans serif, line-height 2.05, 22px paragraph gap |
| Main chapter title | 23px bold serif, warm gold `#A8813C` |
| Chapter number | 26px monospace, `01`, `02`, `03` format, its own line above the title |
| Subheading | 17px bold serif |
| Reference heading and items | 10px, line-height 1.8, black `#14120F` including list numbers |
| Ordinary list item gap | 10px |
| Reference list item gap | 6px |
| Image caption | 12px centered muted gray |
| Tail hashtags | 12px black `#14120F`, 18px top gap |
| Alignment | Left; never justified |
| Background | No background declaration inside the copied fragment |

## Section recognition

The default reference heading is `主要资料来源`. The heading itself and subsequent text/list blocks use the reference typography. Override it with `--sources-heading` when the document uses a different label.

Main chapter numbering is recognized only when a level-1 or level-2 source heading starts with a Chinese or Arabic number followed by `、`, `.`, or `．`. A heading without that prefix remains unnumbered. The reference heading is never numbered unless the source explicitly numbers it.

## Tags

Append three to five article-specific tags after the reference section. Favor tags a broad Chinese readership could plausibly search or follow, while retaining enough specificity to describe the article. Plain `#标签` text may survive rich-text paste but may not become a platform-native topic; verify it in the WeChat editor.

## Known failures from the original working artifact

- Pressing Enter between list items in the WeChat editor can create paragraph-sized gaps. The renderer therefore emits one compactly spaced paragraph per list item.
- Browser clipboard permission may reject the modern rich-text API. The preview retains a tested copy-event fallback and finally leaves the body selected for manual `⌘C`.
- A success message from `document.execCommand('copy')` is insufficient unless the copy event actually received both `text/html` and `text/plain`; the preview checks both conditions.
- WeChat may strip or reinterpret styles after saving. Local validation cannot replace save/reopen and phone-preview verification.
