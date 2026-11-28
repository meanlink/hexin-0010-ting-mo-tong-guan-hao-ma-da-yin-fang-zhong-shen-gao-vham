import {machines, cellStates} from "../press-codes.js";
import {esc} from "../ui.js";

export function pressLane(name = "machine") {
  return `<select name="${esc(name)}">${Object.entries(machines).map(([key, label]) =>
    `<option value="${key}">${label}</option>`).join("")}</select>`;
}
export function serialSpan(number, roll) {
  return `<label>起始号<input name="first_num" type="number" min="${roll.from_num}" max="${roll.to_num}" value="${number ?? ""}" required></label>
    <label>结束号<input name="last_num" type="number" min="${roll.from_num}" max="${roll.to_num}" value="${number ?? ""}" required></label>`;
}
export function stateBadge(state) {
  return `<span class="ink-flag ${esc(state)}">${cellStates[state]}</span>`;
}
