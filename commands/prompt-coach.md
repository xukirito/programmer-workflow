---
description: 手动检查任意长度的话术，不自动改写、不保存原文
---

用户要求手动检查的话术：

$ARGUMENTS

将上述原文通过标准输入交给 `companion.py prompt-coach --host <当前宿主> --workspace . --manual`，不要写入临时文件。展示本地建议；若是非阻塞建议，不中断用户原任务。不得自动改写或保存原文，用户可自行修改或回复“按原文继续”。
