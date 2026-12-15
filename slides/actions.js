(() => {
"use strict";
const byId = id => document.getElementById(id);
const all = selector => [...document.querySelectorAll(selector)];
const scene = document.querySelector(".scene");
const lead = scene.querySelector(".lead");
const intro = lead.textContent;
const live = typeof window.runFoundry === "function";
const samples = {{records}};
const buttons = all("[data-run]");
const mode = scene.querySelector(".tag.mode");
let active = buttons[0].dataset.run;
let data = live ? null : samples[active];
let busy = false;
const names = {card:"ID cards",claim:"Claims",review:"Staff review"};
const pct = n => (100*n).toFixed(2)+"%";
const element = (name,value,cls) => {
  const node = document.createElement(name);
  if (value !== undefined) node.textContent = value;
  if (cls) node.className = cls;
  return node;
};
function badge(text,style="") { return element("span",text,"tag "+style); }
function reply(id,text,prompt) {
  const box = byId(id);
  box.classList.toggle("pending",!text);
  if (!text) {
    box.textContent = busy ? "Waiting for Azure..." : prompt;
    return;
  }
  box.replaceChildren(...text.replace(/\n{2,}/g,"\n").split(/(\[[AB]\])/g).map(part =>
    /^\[[AB]\]$/.test(part) ? element("em",part) : document.createTextNode(part)));
  box.scrollTop = 0;
}
function choose(key,value) {
  all(`[data-${key}]`).forEach(b => b.setAttribute("aria-pressed",String(b.dataset[key]===String(value))));
}
function select(key,onSelect) {
  all(`[data-${key}]`).forEach(b => b.addEventListener("click",()=>{
    onSelect(b.dataset[key]);
    draw();
  }));
}
function meters(id,values,threshold) {
  const total=values && Object.values(values).reduce((sum,n)=>sum+n,0);
  const rows = Object.keys(names).map(key => {
    const node = element("div",undefined,"meter");
    const title = element("div",undefined,"row");
    title.append(element("span",names[key]),element("strong",!values?"\u2014":threshold?pct(values[key]):`${values[key]} / ${total}`));
    const track = element("div",undefined,"track");
    const bar = element("div");
    const width = !values ? 0 : threshold ? values[key] : values[key]/total;
    bar.style.width = 100*width+"%";
    track.append(bar);
    if (threshold) {
      const tick = element("i");
      tick.style.left = threshold+"%";
      track.append(tick);
    }
    node.append(title,track);
    return node;
  });
  byId(id).replaceChildren(...rows);
}
function outcome(id,label,sub,style="") {
  const box=byId(id);
  box.className="outcome "+style;
  box.replaceChildren(label,element("span",sub));
}
function route(row,cut) {
  return row.choice!=="review" && row.probabilities[row.choice]>=cut/100 ? row.choice : "review";
}
function selectStage(stages,index) {
  choose("step",index);
  const [label,tag,style,note]=stages[index];
  byId("stage").textContent=label;
  byId("availability").className="tag "+style;
  byId("availability").textContent=tag;
  byId("stageNote").textContent=note;
}
function reportError(message) {
  lead.classList.add("error");
  lead.textContent=message;
}
// -- clarify
let cut=95;
select("cut",s=>cut=Number(s));
function render() {
  choose("cut",cut);
  const row=data?.decision;
  byId("destination").textContent=row?names[route(row,cut)]:"Next step";
  meters("scores",row?.probabilities,cut);
  if (row) {
    const chosen=route(row,cut);
    const detail=row.choice==="review"?"The model selected staff review.":`${names[row.choice]} scored ${pct(row.probabilities[row.choice])}. The rule requires ${cut}%.`;
    outcome("routeOutcome",chosen==="review"?"Ask for clarification":"Route to "+names[chosen],detail,chosen==="review"?"defer":"direct");
  } else {
    outcome("routeOutcome","Which team should read this?","Compare the top score with the selected minimum.");
  }
  reply("question",data?.draft.answer,"Ask one question to distinguish a claim from another form. Avoid personal details.");
}
// -- router
function render() {
  for (const i of [0,1]) {
    const result=data?.[i];
    byId("model"+i).textContent=result?.model || (busy?"Selecting a model...":"Foundry chooses a model");
    reply("answer"+i,result?.answer,i?"Look for when the seven business days start.":"Look for a title staff could use in the inbox.");
    const metrics=byId("metrics"+i);
    if (!result) {
      metrics.textContent="Compare token use and elapsed time.";
    } else {
      metrics.replaceChildren(element("strong",result.tokens),element("span","total tokens"),
        element("strong",(Math.round(result.ms/10)/100).toFixed(2)+" s"),element("span","elapsed"));
    }
  }
  const choice=!data?"Auto can pick the same model twice.":data[0].model===data[1].model?
    "Auto chose the same model twice.":"Auto chose two different models.";
  byId("routerNote").textContent=choice+" Use a named router deployment to restrict which models can answer.";
}
// -- audio
const player=document.querySelector("audio");
const play=byId("play");
const bars=all(".wave span");
function paintPlayer() {
  const progress=player.currentTime/(player.duration || 6.37);
  bars.forEach((bar,i)=>bar.classList.toggle("played",progress>i/bars.length));
  byId("clock").textContent="0:0"+Math.floor(player.currentTime)+" / 0:06";
  const label=player.paused?"Play call":"Pause call";
  play.setAttribute("aria-label",label);
  play.textContent=(player.paused?"\u25B6  ":"\u275A\u275A  ")+label;
}
for (const name of ["play","timeupdate","pause","ended"]) player.addEventListener(name,paintPlayer);
play.addEventListener("click",async()=>{
  if (!player.paused) { player.pause(); return; }
  try { await player.play(); }
  catch { reportError("Audio playback is unavailable here. Use the browser presenter or read the transcript."); }
});
function render() {
  reply("transcript",data?.text,"Play the fictional call, then transcribe it. The same recording is used every time.");
  const checks=[["Move",/mov(?:ed|ing)/i],["Digital card",/digital/i],["Delivery",/arriv|deliver|replacement/i]];
  byId("heard").replaceChildren(...checks.map(([label,pattern])=>
    badge(label,!data?"":pattern.test(data.text)?"ga":"alert")));
}
// -- knowledge
let focus="A";
select("source",s=>focus=s);
function render() {
  choose("source",focus);
  byId("retrieved").textContent=data?`${data.docs.length} sources \u00B7 ${data.ms} ms`:"Knowledge base";
  for (const letter of ["A","B"]) {
    const doc=data?.docs.find(d=>d.id===letter);
    const box=byId("doc"+letter);
    box.classList.toggle("selected",letter===focus);
    box.querySelector("small").textContent=`[${letter}] `+(doc?.title || (letter==="A"?"Address changes":"Card access and delivery"));
    reply("excerpt"+letter,doc?.text,letter==="A"?"Look for a prerequisite after a move.":"Look for separate instructions for today and for delivery.");
  }
}
// -- agent
function render() {
  const supplied=active==="agent";
  const answer=supplied?data?.draft:data;
  choose("run",active);
  byId("asked").textContent=data?.question || samples.agent.question;
  byId("voiceStep").querySelector("h3").textContent=supplied?"MAI-Transcribe-2":"Same question as text";
  byId("voiceStep").classList.toggle("selected",!!data && supplied);
  byId("iqStep").classList.toggle("skipped",!supplied);
  byId("iqStep").classList.toggle("selected",!!data && supplied);
  byId("agentStep").classList.toggle("selected",!!answer);
  byId("handOff").textContent=!supplied?"Skipped. The agent receives no policy excerpts.":
    data?data.docs.map(d=>"["+d.id+"] "+d.title).join("  \u00B7  "):"Find the two fictional policies.";
  byId("agentName").textContent=answer?`Version ${answer.version} \u00B7 ${answer.model}`:"Version 2";
  byId("sourcesUsed").textContent=!data?"No result yet":supplied?"Two sources supplied":"No sources supplied";
  byId("replyLabel").textContent=supplied?"With policies":"Without policies";
  reply("draft",answer?.text,"Start with the policies. Then remove them and check whether the agent still gives a delivery time.");
  byId("staffNote").textContent=supplied?"At Ignite, voice agents, external agent registration and outbound network controls for hosted agents became generally available.":
    "Check whether the agent asks staff to verify the missing details instead of guessing a delivery date.";
}
// -- improve
function render() {
  for (const n of [1,2]) {
    const text=data?.find(d=>d.version===String(n)).text;
    reply("version"+n,text,n===1?"Check whether a one-sentence answer makes the source of each step clear.":"Look for the address check, digital access, delivery timing and both sources.");
    const count=byId("count"+n);
    const markers=text?["[A]","[B]"].filter(s=>text.includes(s)).length:0;
    count.className="tag "+(!text?"":markers===2?"ga":"alert");
    count.textContent=text?`${markers} of 2 sources`:"Not run";
    const wording=[
      ["Address",/address/i.test(text) && /confirm|verif|check/i.test(text)],
      ["Digital today",/digital/i.test(text) && /today|now|immediate/i.test(text)],
      ["7 business days after mailing",/\b(?:7|seven)\s+business\s+days\b/i.test(text) && /(?:after|from|once)[^.!?]{0,45}(?:mail|ship)/i.test(text)],
      ["[A] + [B]",markers===2]
    ];
    byId("checks"+n).replaceChildren(...wording.map(([name,ok])=>
      badge((!text?"":ok?"\u2713 ":"\u00D7 ")+name,!text?"":ok?"ga":"alert")));
  }
}
// -- evidence
const stages=[
  ["Insights","Generally available","ga","Review the steps behind a failed reply. Adding notes to those steps is a preview feature."],
  ["Multi-turn evaluation","Generally available","ga","Check the whole conversation, not just the last reply. The audio score here covers one recorded call."],
  ["Agent Optimizer","Generally available","ga","Compare proposed fixes before release. Starting an optimization directly from Insights is in preview."]
];
let stage=1;
select("step",s=>stage=Number(s));
function render() {
  selectStage(stages,stage);
  for (const n of [1,2]) {
    const tests=data?.markers[n];
    const count=tests?.filter(Boolean).length;
    byId("report"+n).replaceChildren(element("strong","Version "+n),
      ...["[A]","[B]"].map((name,i)=>badge(name+(!tests?"":tests[i]?" present":" missing"),!tests?"":tests[i]?"ga":"alert")),
      element("span",!tests?"\u2014":count+" / 2",!tests?"":count===2?"good":"warning"));
  }
  const result=byId("callResult");
  result.textContent=!data?"Not loaded":data.callPassed?"Passed":"Did not pass";
  result.className=!data?"":data.callPassed?"good":"warning";
  byId("judge").textContent=data?"Judge: "+data.judge:"Audio evaluation";
}
// -- tuning
const stages=[
  ["Try a rule first","No training","history","For a missing citation, ask for the source in the instructions. Compare the revised draft with the original."],
  ["Train on examples","File check only","history","Pair a message with the expected label. For example, \u201cMy card broke. Please send a replacement.\u201d maps to ID cards."],
  ["License model weights","Coming soon","preview","An agreement would let eligible teams customize selected MAI models in Azure. No weights were licensed or deployed here."]
];
let stage=1;
select("step",s=>stage=Number(s));
function render() {
  selectStage(stages,stage);
  byId("filename").textContent=data?.name || "Supervised fine-tuning";
  byId("totalExamples").textContent=data?Object.values(data.counts).reduce((sum,n)=>sum+n,0)+" examples":"Fictional messages";
  byId("processed").className="tag "+(data?"ga":"");
  byId("processed").textContent=data?data.status:"Not checked";
  meters("counts",data?.counts);
}
// -- pilot
let cut=80;
select("cut",s=>cut=Number(s));
function render() {
  choose("cut",cut);
  const examples={card:"Lost ID card",claim:"Claim status",paper:"Paperwork",letter:"Vague letter"};
  const rows=data || samples.pilot;
  byId("at").textContent="At "+cut+"%";
  byId("cases").replaceChildren(...rows.map(r=>{
    const dest=data?route(r,cut):null;
    const tr=element("tr");
    tr.title=r.message;
    if (data && dest!=="review" && dest!==r.expected) tr.className="changed";
    else if (data && dest==="review" && r.choice!=="review") tr.className="reviewed";
    const prediction=element("td",data?names[r.choice]:"\u2014");
    if (data) prediction.append(element("small",pct(r.probabilities[r.choice])));
    tr.append(element("td",examples[r.case]),element("td",names[r.expected]),prediction,element("td",dest?names[dest]:"\u2014"));
    return tr;
  }));
  const counts={};
  for (const threshold of [80,95]) {
    byId("rule"+threshold).classList.toggle("selected",cut===threshold);
    const wrong=rows.filter(r=>route(r,threshold)!=="review" && route(r,threshold)!==r.expected).length;
    const reviews=rows.filter(r=>route(r,threshold)==="review").length;
    counts[threshold]={wrong,reviews};
    byId("summary"+threshold).replaceChildren(
      element("strong",data?wrong:"\u2014",!data?"":wrong?"warning":"good"),
      element("p",data&&wrong===1?"wrong transfer":"wrong transfers"),
      element("strong",data?reviews:"\u2014"),element("p",data&&reviews===1?"staff review":"staff reviews"));
  }
  if (!data) {
    outcome("trade","What would you accept?","Compare the two rules on the same messages.");
  } else {
    const fewer=counts[80].wrong-counts[95].wrong;
    const extra=counts[95].reviews-counts[80].reviews;
    const result=fewer?fewer+" fewer wrong transfer"+(fewer===1?"":"s"):"No change in wrong transfers";
    const load=extra?extra+" extra staff review"+(extra===1?"":"s"):"no extra reviews";
    outcome("trade",`${result}, ${load} at 95%.`,"These four examples do not predict performance on real messages.",fewer?"direct":"");
  }
}
// -- choices
(() => {
"use strict";
{{fit}}
const buttons = document.querySelectorAll("[data-pick]");
const scene = document.querySelector(".scene");
function show(button) {
  const choice = button.dataset.pick;
  buttons.forEach(b => b.setAttribute("aria-pressed",String(b === button)));
  scene.querySelectorAll("[data-view]").forEach(el => el.hidden = el.dataset.view !== choice);
  scene.querySelectorAll("[data-hot]").forEach(el => el.classList.toggle("selected",el.dataset.hot === choice));
  scene.querySelectorAll("[data-stage]").forEach(el => el.classList.toggle("new",el.dataset.stage === choice));
  const label = scene.querySelector("[data-label]");
  if (label) label.textContent = button.querySelector("h3").textContent;
  scene.classList.remove("motion");
  void scene.offsetWidth;
  scene.classList.add("motion");
}
buttons.forEach(button => button.addEventListener("click",() => show(button)));
show(scene.querySelector('[data-pick][aria-pressed="true"]'));
})();
// -- shared
function draw() {
  scene.classList.remove("motion");
  render();
  const fitReplies=all(".reply:not(.pending)");
  for (const box of fitReplies) {
    box.style.removeProperty("font-size");
    let size=parseFloat(getComputedStyle(box).fontSize);
    while (size>14 && box.scrollHeight>box.clientHeight+2) {
      size-=.5;
      box.style.fontSize=size+"px";
    }
  }
  void scene.offsetWidth;
  if (!busy) scene.classList.add("motion");
}
function status(text,style) {
  mode.textContent=text;
  mode.className="tag mode "+style;
}
async function execute(action) {
  if (busy) return;
  active=action;
  lead.classList.remove("error");
  lead.textContent=intro;
  if (!live) {
    data=samples[active];
    draw();
    return;
  }
  busy=true;
  data=null;
  buttons.forEach(b=>b.disabled=true);
  scene.classList.add("busy");
  status("Contacting Azure...","history");
  draw();
  try {
    data=await window.runFoundry(active);
    status(active==="evidence"?"Read from Foundry":"Live result","ga");
  } catch (error) {
    status("No live result","alert");
    reportError(error.message);
  } finally {
    busy=false;
    buttons.forEach(b=>b.disabled=false);
    scene.classList.remove("busy");
    draw();
  }
}
buttons.forEach(b=>{
  if (!live) b.textContent=b.dataset.replay;
  b.addEventListener("click",()=>execute(b.dataset.run));
});
status(live?"Live mode":"Recorded example",live?"history":"ga");
{{fit}}
draw();
})();
