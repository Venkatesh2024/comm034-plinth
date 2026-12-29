"use strict";
const $=selector=>document.querySelector(selector);
function el(tag,text,cls){
  const node=document.createElement(tag);
  if(text!==undefined) node.textContent=text;
  if(cls) node.className=cls;
  return node;
}
const inform=text=>$("#notice").textContent=text;
async function api(url,options={}){
  const r=await fetch(url,options);
  const body=await r.json();
  if(!r.ok)throw Error(body.error||"Please try again.");
  return body;
}
const documentsInOrder=[];
let saved, active;
const titles={lengths:"Sentence lengths",terms:"Frequent words",openings:"Sentence openings"};
function refresh(){
  $("#queue").replaceChildren(...documentsInOrder.map((f,index)=>{
    const li=el("li"),button=el("button","Remove");
    button.setAttribute("aria-label","Remove "+f.name);
    button.onclick=()=>{documentsInOrder.splice(index,1);refresh()};
    li.append(el("span",f.name),button);
    return li;
  }));
}
function appendFiles(files){
  inform("");
  if(!files.length)return;
  if(files.length+documentsInOrder.length>6)return inform("Remove a label first. Six fit in one comparison.");
  for(const f of files){
    if(!/\.txt$/i.test(f.name)||f.size>98304||!f.size)return inform("Choose non-empty .txt files up to 96 KiB.");
  }
  documentsInOrder.push(...files);
  refresh();
}
function overview(){
  const value=Number($("#slider").value);
  $("#limit").textContent=value;
  const head=["Label","Words","Sentences","Wall allowance","Reading"];
  if(saved.labels[0].views.lengths)head.push("Longest sentence");
  const scroll=el("div",undefined,"scroll"),table=el("table"),tr=table.createTHead().insertRow();
  head.forEach(t=>tr.append(el("th",t)));
  const list=table.createTBody();
  for(const row of saved.labels){
    const gap=value-row.words, r=list.insertRow();
    const cols=[row.name,row.words,row.sentences,gap<0?(-gap)+" over":gap===0?"Exact fit":gap+" spare",
      {new:"New",cached:"Cache hit","same batch":"Same batch"}[row.source]];
    if(row.views.lengths)cols.push(row.views.lengths.longest+" words");
    cols.forEach((v,i)=>{
      const cell=el("td",v,i===3?(gap<0?"over":"good"):"");
      cell.dataset.title=head[i];
      r.append(cell);
    });
  }
  scroll.append(table);
  $("#overview").replaceChildren(scroll);
}
function bar(name,n,max){
  const line=el("div",undefined,"stat"),meter=el("meter");
  meter.max=max;meter.value=n;meter.setAttribute("aria-label",name);
  line.append(el("b",name),meter,el("span",n));
  return line;
}
function detail(which){
  active=which;
  for(const b of document.querySelectorAll(".controls button"))b.setAttribute("aria-pressed",String(b.dataset.view===which));
  const rows=saved.labels.map(r=>r.views[which]);
  const lengths=which==="lengths";
  const max=Math.max(1,...rows.flatMap(r=>lengths?r.histogram.map(t=>t.sentences):r.map(t=>t.count)));
  $("#detail").replaceChildren(...rows.map((data,i)=>{
    const block=el("section");
    block.append(el("h2",saved.labels[i].name));
    if(lengths){
      block.append(el("p","Mean "+data.mean.toFixed(2)+" · Median "+data.median+" · SD "+data.sd.toFixed(2)));
      block.append(el("small","Sentence count by length"));
      for(const row of data.histogram)block.append(bar(row.words+" word"+(row.words===1?"":"s"),row.sentences,max));
    }else{
      block.append(el("small",which==="terms"?"Up to 50 terms, excluding common words":"Up to 30 openings, including common words"));
      for(const row of data)block.append(bar(row.term,row.count,max));
      if(!data.length)block.append(el("p","No words left after filtering."));
    }
    return block;
  }));
}
function display(){
  $("#editor").hidden=true;
  $("#result").hidden=false;
  $("#summary").textContent=saved.labels.length+" selected, "+saved.distinct+" distinct. Adjust the word allowance to test the space on the wall.";
  overview();
  const keys=Object.keys(titles).filter(k=>k in saved.labels[0].views);
  $(".controls").replaceChildren(...keys.map(key=>{
    const b=el("button",titles[key]);b.dataset.view=key;
    b.onclick=()=>detail(key);
    return b;
  }));
  detail(keys[0]);
  $("#headline").focus({preventScroll:true});window.scrollTo(0,0);
}
if($("#editor")){
  $("#files").onchange=e=>{appendFiles([...e.target.files]);e.target.value=""};
  const drop=$("#drop");
  drop.ondragover=e=>{e.preventDefault();drop.classList.add("drag")};
  drop.ondragleave=()=>drop.classList.remove("drag");
  drop.ondrop=e=>{e.preventDefault();drop.classList.remove("drag");appendFiles([...e.dataTransfer.files])};
  $("#examples").onclick=async()=>{
    try{
      const dataset=await api("/examples");
      appendFiles(dataset.map(d=>new File([d.text],d.name,{type:"text/plain"})));
    }catch(e){inform(e.message)}
  };
  $("#slider").oninput=overview;
  $("#read").onclick=async()=>{
    const views=[...document.querySelectorAll("[name=view]:checked")];
    if(!documentsInOrder.length)return inform("Choose a file or load the three examples first.");
    if(!views.length)return inform("Select a reading first.");
    const data=new FormData();
    for(const f of documentsInOrder)data.append("label",f);
    for(const box of views)data.append("view",box.value);
    $("#read").disabled=true;inform("Reading the selected labels…");
    try{
      saved=await api("/api/compare",{method:"POST",body:data});
      inform("");display();
    }catch(e){inform(e.message)}
    finally{$("#read").disabled=false}
  };
  $("#back").onclick=()=>{$("#result").hidden=true;$("#editor").hidden=false;window.scrollTo(0,0)};
  $("#export").onclick=()=>{
    const url=URL.createObjectURL(new Blob([JSON.stringify(saved,null,2)],{type:"application/json"}));
    const link=el("a");link.href=url;link.download="plinth-comparison.json";link.click();
    setTimeout(()=>URL.revokeObjectURL(url),1500);
  };
}
if($("#sync"))$("#sync").onclick=async()=>{
  $("#sync").disabled=true;inform("Publishing pending labels…");
  try{
    await api("/api/publish",{method:"POST",headers:{"X-Plinth":"publish"}});
    location.reload();
  }catch(e){inform(e.message);$("#sync").disabled=false}
};
