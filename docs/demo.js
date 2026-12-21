"use strict";
const $ = s => document.querySelector(s);
const chats = [
  {name: "Codex CLI", topic: "Checkout retries", messages: [
    "Reproduce the double charge on checkout.",
    "Reuse the same payment ID on every retry.",
    "Simulate a timeout. Assert one charge."
  ]},
  {name: "Claude Code", topic: "Receipt email", messages: [
    "Add a checkout receipt email.",
    "Show the order number in the subject line."
  ]}
];
const results = $("#results");
function add(tag, cls, text) {
  const node = document.createElement(tag);
  node.className = cls;
  node.textContent = text;
  results.append(node);
  return node;
}
function showChat(chat) {
  results.replaceChildren();
  add("div","meta",chat.name + " · " + chat.messages.length + " prompts");
  chat.messages.forEach((message,i) => {
    const row = add("div","entry",message);
    const number = document.createElement("span");
    number.textContent = "0" + (i+1);
    row.prepend(number);
  });
}
function search() {
  const q = $("#query").value.toLowerCase().trim();
  const words = q.match(/[\p{L}\p{N}_]+/gu) || [];
  document.querySelectorAll(".chips button").forEach(b=>b.setAttribute("aria-pressed",String(q === b.textContent)));
  const found = chats.filter(c=>c.messages.some(m=>words.every(w=>m.toLowerCase().includes(w))));
  results.replaceChildren();
  if (found.length === 1) return showChat(found[0]);
  if (!found.length || (q && !words.length)) {
    add("div","meta","No sample matches");
    add("div","entry","Try “timeout” or “receipt”. Only the two fictional chats are searchable here.");
    return;
  }
  add("div","meta","2 chats · Choose one to view");
  for (const chat of found) {
    add("button","match",chat.name+" · "+chat.topic+" →").onclick=()=>{
      showChat(chat);
      const back=add("button","match","← Both results");
      back.onclick=()=>{search(); $(".match").focus();};
      back.focus({preventScroll:true});
    };
  }
}
$("form").onsubmit=e=>{e.preventDefault();search();};
$("#query").oninput=search;
document.querySelectorAll(".chips button").forEach(btn=>btn.onclick=()=>{
  $("#query").value=btn.textContent;
  search();
});
search();
let timer;
document.querySelectorAll("[data-copy]").forEach(b=>b.onclick=async()=>{
  const target=document.getElementById(b.dataset.copy);
  try {
    await navigator.clipboard.writeText(target.textContent);
    $("#notice").textContent="Copied to clipboard";
  } catch {
    const range=document.createRange();
    range.selectNodeContents(target);
    getSelection().removeAllRanges();
    getSelection().addRange(range);
    $("#notice").textContent="Text selected. Press Ctrl+C or ⌘C.";
  }
  clearTimeout(timer);
  timer=setTimeout(()=>$("#notice").textContent="",2800);
});
const alts={
 "decision-detail":"A sample checkout decision explaining why retries reuse a payment ID",
 "conversation-selection":"Choosing the checkout conversation and leaving catalog search out",
 "dashboard-dark":"Checkout workstream with its goal, current state and next steps"
};
document.querySelectorAll("#steps button").forEach(b=>b.onclick=()=>{
 document.querySelectorAll("#steps button").forEach(x=>x.setAttribute("aria-pressed",String(x===b)));
 $("#screen").src=$("#zoom").href=b.dataset.img+".png";
 $("#screen").alt=alts[b.dataset.img];
});
$("#watch").onclick=()=>{ $("dialog").showModal(); $("video").play().catch(()=>{}); };
$("#close").onclick=()=>$("dialog").close();
$("dialog").onclose=()=>{ $("video").pause(); $("video").currentTime=0; };

// Only local, fictional examples. The commands below open Ellie's own picker.
const samples = [
  {id:"checkout", name:"Checkout retries", agent:"Codex CLI", date:"Dec 18", items:[
    {id:"D7", type:"Decision", text:"Reuse the payment ID on every retry."},
    {id:"F5", type:"Finding", text:"A timeout can hide a successful payment."}
  ]},
  {id:"catalog", name:"Catalog search", agent:"Claude Code", date:"Dec 17", items:[
    {id:"D6", type:"Decision", text:"Use cursor pagination for the catalog."}
  ]},
  {id:"testing", name:"Payment tests", agent:"Claude Code", date:"Dec 16", items:[
    {id:"R4", type:"Result", text:"The duplicate charge test passed."},
    {id:"Q3", type:"Question", text:"Should retries stop after three attempts?"}
  ]}
];
const sampleItems=samples.flatMap(chat=>chat.items.map(it=>({...it,source:chat})));
let mode="chat", dest="new";
const picked={chat:new Set(["checkout"]),item:new Set()};
const orders={chat:"Newest first",item:"By type"};
const rows=()=>mode==="chat"?samples:sampleItems;
function node(tag,text,cls=""){
  const n=document.createElement(tag);
  n.textContent=text;
  n.className=cls;
  return n;
}
function drawList(){
  const list=$("#pick-list");
  const records=[...rows()];
  const byChat=mode==="chat";
  const source=r=>byChat?r:r.source;
  const order=orders[mode];
  if(order==="Oldest first") records.reverse();
  if(order==="By agent") records.sort((a,b)=>source(a).agent.localeCompare(source(b).agent));
  if(order==="By type") records.sort((a,b)=>a.type.localeCompare(b.type));
  if(order==="Most items") records.sort((a,b)=>b.items.length-a.items.length);
  list.replaceChildren();
  list.classList.toggle("individual",!byChat);
  for(const record of records){
    const chat=source(record);
    const label=node("label","","pick-row");
    const box=document.createElement("input");
    box.type="checkbox";
    box.checked=picked[mode].has(record.id);
    box.value=record.id;
    box.onchange=()=>{
      if(box.checked) picked[mode].add(record.id);
      else picked[mode].delete(record.id);
      preview();
    };
    const main=node("span","","pick-main");
    main.append(node("strong",byChat?record.name:record.text),
      node("small",[chat.agent, byChat?chat.items.length+(chat.items.length===1?" item":" items"):chat.name,chat.date].join(" · ")));
    label.append(box,main,node("span",byChat?(chat.agent==="Codex CLI"?"CX":"CC"):record.type,byChat?"agent "+(chat.agent==="Claude Code"?"claude":"codex"):"kind"));
    list.append(label);
  }
}
function guide(){
  const empty=picked[mode].size===0;
  const agent=$("#target").value;
  $("#dest-label").textContent=dest==="new"?"New chat in":"Existing chat in";
  let command, tip;
  if(dest==="current"){
    command=empty?"Use no past Ellie conversations for this task. Start a new workstream and bind this chat to it.":
      mode==="chat"?"Use Ellie to list this project's past conversations with their topics and next steps. Wait for my choice, then load only the conversations I select.":
      "Use Ellie to find relevant decisions and results within my current project scope. List their IDs and sources, then let me choose which items to read.";
    tip="Paste this in the open chat. Changing Ellie’s selection can’t remove text the agent has already seen. Start a new chat for a clean context.";
  } else {
    const flags=empty?"--no-history":mode==="chat"?"--pick-conversations":'--about "checkout retries"';
    command="ellie start "+agent+" "+flags+" --new follow-up";
    tip=empty?"Run in your project to start without past Ellie conversations. Use a new workstream name if follow-up exists.":
      mode==="chat"?"Run in your project and choose your own conversation numbers, such as 1,3. Use a new workstream name if follow-up exists.":
      "Replace the topic and choose a new workstream name. Review the preselected matches and toggle rows by number. Shared project memory is included.";
  }
  $("#launch").textContent=command;
  $("#explain").textContent=tip;
}
function preview(){
  const selected=rows().filter(r=>picked[mode].has(r.id));
  const items=mode==="chat"?sampleItems.filter(it=>picked.chat.has(it.source.id)):selected;
  const area=$("#preview");
  const count=items.length;
  const sources=new Set(items.map(it=>it.source.id)).size;
  const summary=count+" saved "+(count===1?"item":"items")+" from "+sources+(sources===1?" chat":" chats");
  area.replaceChildren(node("div",count?summary:"Fresh start · No past Ellie memory","count"));
  if(count){
    const ul=document.createElement("ul");
    for(const it of items)ul.append(node("li",it.text));
    area.append(ul);
    area.append(node("p",mode==="item"?"Plus shared project memory. Switching to chats keeps only fully selected chats.":"Only the selected chats. Shared summaries stay out."));
  }
  $("#all").disabled=selected.length===rows().length;
  $("#clear").disabled=!count;
  guide();
}
function changeMode(next){
  if (mode!==next) {
    if (next==="item") {
      picked.item=new Set(sampleItems.filter(it=>picked.chat.has(it.source.id)).map(it=>it.id));
    } else {
      // A partial item selection must never silently expand to the whole chat.
      picked.chat=new Set(samples.filter(chat=>chat.items.every(it=>picked.item.has(it.id))).map(chat=>chat.id));
    }
  }
  mode=next;
  document.querySelectorAll("[data-mode]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.mode===mode)));
  const options=["Newest first","Oldest first","By agent",mode==="item"?"By type":"Most items"];
  $("#order").replaceChildren(...options.map(value=>new Option(value,value)));
  $("#order").value=orders[mode];
  drawList();
  preview();
}
document.querySelectorAll("[data-mode]").forEach(b=>b.onclick=()=>changeMode(b.dataset.mode));
document.querySelectorAll("[data-dest]").forEach(b=>b.onclick=()=>{
  dest=b.dataset.dest;
  document.querySelectorAll("[data-dest]").forEach(x=>x.setAttribute("aria-pressed",String(x===b)));
  guide();
});
$("#order").onchange=e=>{orders[mode]=e.target.value;drawList();};
$("#target").onchange=guide;
$("#all").onclick=()=>{picked[mode]=new Set(rows().map(r=>r.id));drawList();preview();};
$("#clear").onclick=()=>{picked[mode].clear();drawList();preview();};
$("#focus-demo").onclick=()=>$("#pick-list input").focus({preventScroll:true});
changeMode(mode);
