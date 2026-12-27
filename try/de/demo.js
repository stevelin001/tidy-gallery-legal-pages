"use strict";
const byId = id => document.getElementById(id);
const cards = [byId("ticket"), byId("route")];
const names = ["Fahrkarte", "Wanderroute"];
const choices = [];
const actions = byId("actions"), undo = byId("undo"), mark = byId("mark"), keep = byId("keep");
const result = byId("result");
let busy = false;
function show() {
  const index = choices.length;
  const review = index === cards.length;
  const done = index > cards.length;
  const marked = names.filter((_, i) => choices[i]);
  cards.forEach((card, i) => {
    card.hidden = i < index;
    card.classList.toggle("front", i === index);
    card.setAttribute("aria-hidden", String(i !== index));
  });
  byId("step").textContent = done ? "Fertig" : review ? "Auswahl prüfen" : (index + 1) + " von 2";
  result.hidden = !review && !done;
  undo.disabled = !index || done;
  mark.hidden = done;
  mark.textContent = review ? "Neu starten" : "Markieren";
  keep.textContent = done ? "Noch einmal" : review ? "Bestätigen" : "Behalten";
  if (review || done) {
    const heading = document.createElement("strong");
    heading.textContent = done ? "Auswahl bestätigt" : marked.length ? "Zum Löschen markiert" : "Beide behalten";
    const label = document.createElement("span");
    label.textContent = done ? (2 - marked.length) + " behalten · " + marked.length + " aussortiert" :
      marked.length ? marked.join(" und ") : "Kein Bild markiert.";
    result.replaceChildren(heading, label);
    if (done) {
      const link = document.querySelector(".install").cloneNode(true);
      link.removeAttribute("class");
      result.append(link);
    }
  }
  byId("hint").textContent = done ? "Nur eine Demo. Es wurde nichts gelöscht." :
    review ? "Mit ↶ kannst du deine letzte Wahl ändern." :
    names[index] + " · Beispielbild. Kein Zugriff auf deine Fotos.";
}
async function choose(flag) {
  if (busy) return;
  const index = choices.length;
  if (index > 2 || (index === 2 && flag)) {
    choices.length = 0;
    show();
    return;
  }
  busy = true;
  const target = index === 2 ? result : cards[index];
  if (target.animate && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
    const transform = index === 2 ? "translateY(-30%) scale(.5,.08)" :
      flag ? "translateX(-25%) rotate(-10deg)" : "translateY(-23%) rotate(4deg)";
    const animation = target.animate([{}, {transform, opacity:0}], {duration:240,easing:"ease-in"});
    await animation.finished.catch(() => {});
  }
  choices.push(flag);
  show();
  busy = false;
}
mark.onclick = () => choose(true);
keep.onclick = () => choose(false);
undo.onclick = () => {
  if (busy || !choices.length) return;
  choices.pop();
  show();
  if (undo.disabled) mark.focus({preventScroll:true});
};
actions.hidden = false;
show();
