export const cellStates = {
  available: "可发", issued: "已领", marked: "待判", retained: "留号", quarantine: "隔离", void: "封废",
};
export const markStates = {pending: "待复核", accepted: "合格", scrapped: "作废"};
export const dispositions = {release: "回收未用", void: "封废留痕"};
export const sealoutReasons = {regular: "常规封废", wrong_roll: "领错卷封废"};
export const holdoutStates = {valid: "留验有效", invalid: "留验失效", unverified: "留验待核"};
export const machines = {"M-A": "A 工位", "M-B": "B 工位"};
export const features = {
  glare_pct: "反光 %", confidence: "扫读置信度", offset_mm: "偏边 mm", missing_ticks: "缺笔数", contrast: "对比度",
};
