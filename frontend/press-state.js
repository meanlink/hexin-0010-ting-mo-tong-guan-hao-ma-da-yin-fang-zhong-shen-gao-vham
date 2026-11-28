let currentRoll;
let selectedNumber;
export const activeRoll = rolls => rolls.find(roll => roll.code === currentRoll) ?? rolls[0];
export function chooseRoll(code) {
  currentRoll = code;
  selectedNumber = undefined;
}
export const rememberNumber = number => { selectedNumber = number; };
export const activeNumber = () => selectedNumber;
