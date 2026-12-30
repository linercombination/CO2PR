# data/

本目录只放本机数据，不提交 Git：
- `notebook.sqlite`：CO2PR Notebook 项目库（sources/artifacts/parse_versions/pages/chunks/sessions/claims/citations/receipts）。
- `sources/`：通过 Web/CLI 上传的 PDF 副本（按 SHA-256 内容寻址，`<sha>.pdf`）。
- Zotero 导入的 PDF 不复制到这里；数据库只记录 Zotero 原路径并在读取/核验时重算 SHA-256。
