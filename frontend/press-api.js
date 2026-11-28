import {api} from "./ui.js";

const path = roll => `/rolls/${encodeURIComponent(roll)}`;
const send = (route, body, method = "POST") => api(route, {method, body});
export const rolls = () => api("/rolls");
export const cells = roll => api(path(roll) + "/cells");
export const marks = roll => api(path(roll) + "/marks");
export const issue = (roll, field) => send(path(roll) + "/issue", field);
export const submitMark = (roll, field) => send(path(roll) + "/marks", field);
export const reviewMark = (mark, field) => send(`/marks/${encodeURIComponent(mark)}/verdict`, field, "PUT");
export const latestModel = roll => api(path(roll) + "/model");
export const fitModel = roll => send(path(roll) + "/model");
export const sealouts = roll => api(path(roll) + "/sealouts");
export const registerSeal = (roll, field) => send(path(roll) + "/sealouts", field);
