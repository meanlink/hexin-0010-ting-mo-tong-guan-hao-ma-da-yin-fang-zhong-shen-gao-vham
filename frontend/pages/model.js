import {can, esc, pollJob} from "../ui.js";
import * as data from "../press-api.js";
import {activeRoll} from "../press-state.js";
import {features, holdoutStates} from "../press-codes.js";
import {action, percent} from "../press-utils.js";
import {heading, feedback, wireRoll} from "../components/press-header.js";

function validation(model) {
  const [[tn, fp], [fn, tp]] = model.confusion;
  const state = model.holdout_state ?? "valid";
  const holdout = holdoutStates[state] ?? holdoutStates.valid;
  return `<section class="validation-sheet"><h2>验证样张</h2>
    <p class="holdout-state ${esc(state)}">${holdout}${
      state === "invalid" ? "：拟合用过的样签后被领错卷封废，留出指标不再作准，原值仍可查核。"
      : state === "unverified" ? "：旧模型未记录逐张训练样签，需人工核对是否用过封废样签。"
      : ""}</p>
    <div class="model-meter"><b>${model.auc.toFixed(3)}</b><span>ROC AUC</span></div>
    <p>留出 ${model.test_samples} 张 / 共 ${model.samples} 张</p>
    <table class="confusion"><caption>阈值 0.50</caption>
      <thead><tr><th></th><th scope="col">判合格</th><th scope="col">判缺陷</th></tr></thead>
      <tbody><tr><th scope="row">实际合格</th><td>${tn}</td><td>${fp}</td></tr>
        <tr><th scope="row">实际缺陷</th><td>${fn}</td><td>${tp}</td></tr></tbody>
    </table></section>`;
}

export async function classifier(root) {
  const rolls = await data.rolls();
  const roll = activeRoll(rolls);
  if (!roll) {
    root.innerHTML = "<h1>混淆样张</h1><p>请先准备号卷。</p>";
    return;
  }
  const model = await data.latestModel(roll.code);
  const scale = model ? Math.max(...model.features.map(item => item.score), .01) : 1;
  root.innerHTML = `${heading("混淆样张", "互信息选取三项读数，再由梯度提升树给待判样签排序。", roll, rolls)}
    <div class="evidence-top">${can("operator", "admin") ? '<button data-train>重新拟合</button>' : ""}${feedback}</div>
    ${model ? `<div class="model-layout">${validation(model)}
    <section class="feature-evidence"><h2>特征互信息</h2>
      ${[...model.features].sort((a, b) => b.score - a.score).map(item =>
        `<div class="mi-row"><span>${features[item.name]}${item.selected ? " · 入模" : ""}</span>
        <div class="mi-track"><b class="${item.selected ? "selected" : ""}" style="width:${item.score / scale * 100}%"></b></div>
        <strong>${item.score.toFixed(3)}</strong></div>`).join("")}
      <h2>拟合时的待判样签</h2>
      <ol class="ranked-samples">${[...model.pending].sort((a, b) => b.risk - a.risk).map(mark =>
        `<li><span>${esc(mark.mark_code)}</span><b>${percent(mark.risk)}</b></li>`).join("") || "<li>拟合时没有待判印记</li>"}</ol>
      <p class="model-hash">样张指纹 <code>${esc(model.signature.slice(0, 18))}</code></p></section></div>`
    : '<p class="empty">先对当前号卷的基准样张拟合，再回核验页判读。</p>'}`;
  const fit = root.querySelector("[data-train]");
  if (fit) action(fit, async () => {
    const {job_id: job} = await data.fitModel(roll.code);
    return pollJob(job);
  }, root.querySelector("[data-feedback]"), async () => {
    await classifier(root);
    const status = root.querySelector("[data-feedback]");
    status.dataset.tone = "success";
    status.textContent = "拟合完成，风险已登记。";
  });
  wireRoll(root, classifier);
}
