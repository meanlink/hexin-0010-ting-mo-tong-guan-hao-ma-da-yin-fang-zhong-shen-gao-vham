export function formValues(form, numbers = []) {
  const values = Object.fromEntries(new FormData(form));
  for (const name of numbers) values[name] = Number(values[name]);
  return values;
}

export function action(control, effect, status, refresh) {
  const isForm = control instanceof HTMLFormElement;
  const button = isForm ? control.querySelector('button[type="submit"]') : control;
  control.addEventListener(isForm ? "submit" : "click", async event => {
    event.preventDefault();
    button.disabled = true;
    status.textContent = "处理中…";
    status.dataset.tone = "pending";
    try {
      const result = await effect();
      if (refresh) await refresh(result);
      status.textContent = "已保存";
      status.dataset.tone = "success";
    } catch (error) {
      status.textContent = error.message;
      status.dataset.tone = "error";
    } finally {
      button.disabled = false;
    }
  });
}

export const percent = value => (value * 100).toFixed(1) + "%";
