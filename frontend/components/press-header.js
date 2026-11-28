import {esc} from "../ui.js";
import {chooseRoll} from "../press-state.js";

export function heading(title, text, roll, rolls) {
  return `<header class="press-heading"><div><h1>${title}</h1><p>${text}</p></div>
    <label>号卷<select data-roll>${rolls.map(item => `<option value="${esc(item.code)}"
    ${item.code === roll.code ? "selected" : ""}>${esc(item.label)}</option>`).join("")}</select></label></header>`;
}

export function wireRoll(root, refresh) {
  root.querySelector("[data-roll]").addEventListener("change", event => {
    chooseRoll(event.target.value);
    refresh(root);
  });
}

export const feedback = '<p class="press-feedback" data-feedback role="status"></p>';
