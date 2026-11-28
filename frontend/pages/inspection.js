import {can, esc} from "../ui.js";
import * as data from "../press-api.js";
import {activeNumber, activeRoll} from "../press-state.js";
import {features, machines, markStates} from "../press-codes.js";
import {action, formValues, percent} from "../press-utils.js";
import {heading, feedback, wireRoll} from "../components/press-header.js";
import {pressLane} from "../components/lot-controls.js";

function scanForm() {
  return `<details class="clerk-widget"><summary>登记扫样</summary><form data-scan class="scan-form">
    <label>样签编号<input name="mark_code" placeholder="MP-305" minlength="3" maxlength="24" required></label>
    <label>管件号码<input name="ordinal_num" type="number" min="1" max="99999" value="${activeNumber() ?? ""}" required></label>
    <label>打印工位${pressLane()}</label>
    <label>管件别名<input name="pipe_alias" maxlength="30" minlength="2" required></label>
    <label>反光 %<input name="glare_pct" type="number" min="0" max="100" step=".01" required></label>
    <label>扫读置信度<input name="confidence" type="number" min="0" max="1" step=".001" required></label>
    <label>偏边 mm<input name="offset_mm" type="number" min="0" max="10" step=".01" required></label>
    <label>缺笔数<input name="missing_ticks" type="number" min="0" max="12" required></label>
    <label>对比度<input name="contrast" type="number" min="0" max="1" step=".001" required></label>
    <button type="submit">锁定印记待审</button></form>${feedback}</details>`;
}

function sample(mark, risk, writable) {
  const priority = risk === undefined ? "待计算" : percent(risk);
  const detail = mark.review_note ? `<p>${esc(mark.review_note)} · ${esc(mark.reviewed_by)}</p>` : "";
  const frozen = mark.excluded;
  return `<article class="ink-sample" data-mark="${esc(mark.mark_code)}"><div class="mark-imprint"><strong>${mark.ordinal_num}</strong>
    <small>${esc(mark.mark_code)}</small><span>${markStates[mark.mark_state]}</span></div>
    <div class="sample-detail"><h2>${esc(mark.pipe_alias)} / ${machines[mark.machine]}</h2>
    <dl>${Object.entries(features).map(([key, label]) => `<div><dt>${label}</dt><dd>${mark[key]}</dd></div>`).join("")}</dl>
    ${detail}${frozen ? '<p class="sample-risk">领错卷封废 · 不再用于训练或留验</p>' : ""}
    ${!frozen && mark.mark_state === "pending" ? `<p class="sample-risk ${risk >= .7 ? "urgent" : ""}">模型风险 ${priority}
      ${risk >= .7 ? " · 主值核准" : ""}</p>` : ""}
    ${writable && !frozen && mark.mark_state === "pending" ? `<form data-verdict>
      <label>现场判读<select name="decision"><option value="accepted">合格留号</option><option value="scrapped">作废隔离</option></select></label>
      <label>人工依据<input name="note" minlength="8" maxlength="240" required></label>
      <button type="submit">写入判读</button></form>${feedback}` : ""}</div></article>`;
}

export async function inspection(root) {
  const rolls = await data.rolls();
  const roll = activeRoll(rolls);
  if (!roll) {
    root.innerHTML = "<h1>印记核验</h1><p>请先准备号卷。</p>";
    return;
  }
  const [marks, model] = await Promise.all([data.marks(roll.code), data.latestModel(roll.code)]);
  const risks = new Map((model?.pending ?? []).map(item => [item.mark_code, item.risk]));
  const writable = can("operator", "admin");
  root.innerHTML = `${heading("印记核验", "比较扫样读数，人工留号或隔离作废。", roll, rolls)}
  <div class="inspection-work"><div>${writable ? scanForm() : ""}<p class="sample-index">
    ${marks.length} 张样签 · ${marks.filter(mark => mark.mark_state === "pending").length} 张待复核</p></div>
    <div class="ink-register">${marks.map(mark => sample(mark, risks.get(mark.mark_code), writable)).join("") ||
    '<p class="empty">本卷暂无扫样。发放编号后可补录第一张。</p>'}</div></div>`;
  const scan = root.querySelector("[data-scan]");
  if (scan) action(scan, () => data.submitMark(roll.code, formValues(scan, ["ordinal_num", ...Object.keys(features)])),
    scan.parentElement.querySelector("[data-feedback]"), () => inspection(root));
  root.querySelectorAll("[data-verdict]").forEach(form => action(
    form, () => data.reviewMark(form.closest("[data-mark]").dataset.mark, formValues(form)),
    form.parentElement.querySelector("[data-feedback]"), () => inspection(root)
  ));
  wireRoll(root, inspection);
}
