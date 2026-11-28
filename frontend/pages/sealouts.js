import {can, esc} from "../ui.js";
import * as data from "../press-api.js";
import {activeRoll, activeNumber} from "../press-state.js";
import {dispositions, machines, sealoutReasons} from "../press-codes.js";
import {action, formValues} from "../press-utils.js";
import {heading, feedback, wireRoll} from "../components/press-header.js";
import {pressLane, serialSpan} from "../components/lot-controls.js";

export async function closeouts(root) {
  const rolls = await data.rolls();
  const roll = activeRoll(rolls);
  if (!roll) {
    root.innerHTML = "<h1>封存交接</h1><p>请先准备号卷。</p>";
    return;
  }
  const ledger = await data.sealouts(roll.code);
  root.innerHTML = `${heading("封存交接", "未扫印记的已领号码可整段回收。已隔离的已用码只可封废；领错卷的号段注明后可整段封废。", roll, rolls)}
    <div class="press-columns closeout-layout">
    <section class="seal-ledger"><h2>已登记单据</h2>
      <ol>${ledger.map(entry => `<li><div><b>${esc(entry.code)}</b><strong>${entry.first_num}—${entry.last_num}</strong></div>
        <span>${dispositions[entry.disposition]} / ${machines[entry.machine]}${entry.reason === "wrong_roll" ? ` · ${sealoutReasons.wrong_roll}` : ""}</span><p>${esc(entry.note)}</p>
        <small>${esc(entry.clerk)} · ${esc(entry.closed_at.replace("T", " ").slice(0, 16))}</small></li>`).join("")
      || '<li class="empty">还没有交接记录。换班时登记回收或封废。</li>'}</ol>
    </section>
    <aside class="clerk-widget"><h2>新封存单</h2>
    ${can("operator", "admin") ? `<form data-closeout class="closeout-form">
      <label class="full">单据编号<input name="code" placeholder="CL-260801" minlength="3" maxlength="24" required></label>
      ${serialSpan(activeNumber(), roll)}
      <label>领用工位${pressLane()}</label>
      <label>处理方式<select name="disposition"><option value="release">${dispositions.release}</option>
        <option value="void">${dispositions.void}</option></select></label>
      ${can("admin") ? `<label>封废原因<select name="reason"><option value="regular">${sealoutReasons.regular}</option>
        <option value="wrong_roll">${sealoutReasons.wrong_roll}</option></select></label>` : ""}
      <label class="full">交接备注<textarea name="note" minlength="8" maxlength="240" required></textarea></label>
      <button type="submit">登记交接</button></form>` : "<p>只读权限可查交接记录。</p>"}
    ${feedback}</aside></div>`;
  const form = root.querySelector("[data-closeout]");
  if (form) action(form, () => data.registerSeal(roll.code, formValues(form, ["first_num", "last_num"])),
    root.querySelector("[data-feedback]"), () => closeouts(root));
  wireRoll(root, closeouts);
}
