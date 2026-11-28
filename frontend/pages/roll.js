import {can, esc} from "../ui.js";
import * as data from "../press-api.js";
import {cellStates, machines} from "../press-codes.js";
import {activeNumber, activeRoll, rememberNumber} from "../press-state.js";
import {action, formValues} from "../press-utils.js";
import {feedback, heading, wireRoll} from "../components/press-header.js";
import {pressLane, serialSpan, stateBadge} from "../components/lot-controls.js";

export async function strip(root) {
  const rolls = await data.rolls();
  const roll = activeRoll(rolls);
  if (!roll) {
    root.innerHTML = "<h1>号段格</h1><p>暂无已登记号卷。</p>";
    return;
  }
  const cells = await data.cells(roll.code);
  const selected = activeNumber();
  const available = cells.filter(cell => cell.cell_state === "available").length;
  root.innerHTML = `${heading("号段格", "从编号条带选取顺序号码，发给实际打印工位。", roll, rolls)}
    <div class="press-columns">
    <section class="film-board"><div class="press-line"><b>${esc(roll.code)}</b><span>${roll.from_num}—${roll.to_num}</span><span>可发 ${available} 枚</span></div>
      <div class="serial-grid">${cells.map(cell => `<button class="serial ${esc(cell.cell_state)}" type="button" data-number="${cell.ordinal_num}"
        data-cell-state="${esc(cell.cell_state)}" aria-pressed="${cell.ordinal_num === selected}">
        <strong>${cell.ordinal_num}</strong>${stateBadge(cell.cell_state)}<small>${machines[cell.machine] ?? "待领用"}</small>
      </button>`).join("")}</div>
      <p class="sheet-key">${Object.keys(cellStates).map(stateBadge).join("")}</p>
    </section>
    <aside class="clerk-widget"><h2>工位领用</h2>
      ${can("operator", "admin") ? `<form data-issue>${serialSpan(selected, roll)}
        <label>领用工位${pressLane()}</label><button type="submit">发放号段</button></form>` : "<p>只读权限可核对领用状态。</p>"}
      <div class="cell-info" data-cell-info>${selected ? `当前选择 ${selected}` : "选择一枚号码，查看领取状态。"}</div>
      ${feedback}</aside></div>`;
  const issue = root.querySelector("[data-issue]");
  root.querySelectorAll("[data-number]").forEach(button => {
    button.addEventListener("click", () => {
      const number = Number(button.dataset.number);
      rememberNumber(number);
      root.querySelectorAll("[data-number]").forEach(cell => cell.setAttribute("aria-pressed", String(cell === button)));
      if (issue) {
        issue.elements.first_num.value = number;
        issue.elements.last_num.value = number;
      }
      const row = cells.find(cell => cell.ordinal_num === number);
      root.querySelector("[data-cell-info]").textContent = `${number} · ${cellStates[row.cell_state]} · ${machines[row.machine] ?? "未指派"}`;
    });
  });
  if (issue) action(issue, () => data.issue(roll.code, formValues(issue, ["first_num", "last_num"])),
    root.querySelector("[data-feedback]"), () => strip(root));
  wireRoll(root, strip);
}
