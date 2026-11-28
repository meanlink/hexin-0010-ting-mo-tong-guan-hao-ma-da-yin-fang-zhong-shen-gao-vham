import {strip} from "./pages/roll.js";
import {inspection} from "./pages/inspection.js";
import {classifier} from "./pages/model.js";
import {closeouts} from "./pages/sealouts.js";

export default {
  title: "停墨 · 铜管号码打印防重审稿",
  subtitle: "桥舟暖通配件厂 / 压印交接",
  pages: [
    {id: "strip", title: "号段格", render: strip},
    {id: "inspection", title: "印记核验", render: inspection},
    {id: "model", title: "混淆样张", render: classifier},
    {id: "closeouts", title: "封存交接", render: closeouts},
  ],
};
