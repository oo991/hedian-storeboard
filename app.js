"use strict";
const $ = id => document.getElementById(id);
const money = cents => (cents/100).toLocaleString("zh-CN",{minimumFractionDigits:2,maximumFractionDigits:2});
const safe = s => String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[c]);

const pageSize=25;
const names={overview:"经营总览",orders:"订单明细",reports:"经营日报"};
const subtitles={overview:"查看各门店的收款、订单与渠道表现。",orders:"按门店、平台和订单号核对每笔记录。",reports:"按订单日期汇总收款、退款与门店表现。"};
let demo=false, page=1, query="", rows=[], live=[], links=[], shops=[], service="未连接同步服务";
const sample=sampleOrders();
const publicPreview=location.hostname.endsWith(".github.io");
if(publicPreview){
  demo=true;
  rows=sample;
  service="公开预览 · 真实门店需在私有服务中授权";
}
const platforms=[
  ["美团外卖","非接单应用","申请订单查询权限，绑定餐饮门店并订阅非接单消息。","https://developer.waimai.meituan.com/home/guide/46"],
  ["淘宝闪购","餐饮商家应用","从服务商平台核实自研应用资质、订单权限和授权门店。","https://open.shop.ele.me/"],
  ["京东外卖","餐饮外卖对接","在京东开放平台选择餐饮外卖场景，确认新订单消息与售后权限。","https://open.jd.com/"]
];
function connections() {
  return '<div class="hero"><div><h2>已取得数据的平台</h2><div class="big">'+links.length+' <span>/ 3</span></div></div><div><h2>餐饮门店数据接入</h2><p>'+safe(service)+'。完成平台应用审核、门店授权及接口联调后，此处显示真实记录。</p></div></div><div class="connections">'+platforms.map(([name,kind,desc,url],i)=>{
    const item=links.find(x=>x.platform===channels[i]);
    return '<article class="panel"><small>'+kind+'</small><h2>'+name+'</h2><p>'+desc+'</p><p><b>'+(item?'最近同步 '+safe(item.synced):'待接入')+'</b></p><a href="'+url+'" target="_blank" rel="noopener">打开官方接入入口 ↗</a></article>';
  }).join("")+'</div>'+shopStatus();
}
function shopStatus() {
  if(!shops.length) return "";
  return '<article class="panel"><h2>门店同步记录</h2>'+shops.map(shop=>{
    const progress=shop.pendingSince?"待补查 "+safe(shop.pendingSince)+" 起的历史记录":"";
    return '<div class="report"><h3>'+safe(shop.store)+'</h3><p>'+safe(shop.platform)+' · '+safe(shop.error || (shop.synced?"已查询":"等待首次同步"))+'</p><small>最近读取 '+safe(shop.synced || "尚无成功记录")+' '+progress+'</small></div>';
  }).join("")+'</article>';
}
function summarizeLive(records) {
  const priced=records.filter(r=>Number.isSafeInteger(r.paid));
  const amount=priced.reduce((sum,r)=>sum+r.paid,0);
  const paid=priced.length?"¥"+money(amount):"待获取";
  const partial=priced.length!==records.length?'（'+priced.length+'/'+records.length+' 笔有金额）':'';
  return records.length+' 笔 · 实付 '+paid+partial+' · 已确认完成 '+records.filter(r=>r.status==="已完成").length+' 笔';
}
function setOptions(id,items,all) {
  $(id).replaceChildren(new Option(all,""),...items.map(x=>new Option(x,x)));
}
function setupFilters() {setOptions("store",[...group(rows,"store").keys()].sort(),"全部门店");setOptions("channel",channels,"全部平台");}
function selection() {
  const days=rows.map(r=>r.date).sort();
  const end=days.at(-1);
  const start=$("range").value==="all"?days[0]:offsetDay(end,1-Number($("range").value));
  const data=rows.filter(r=>r.date>=start && r.date<=end && (!$("store").value || r.store===$("store").value) && (!$("channel").value || r.platform===$("channel").value));
  return {data,start,end};
}
function render() {
  const hash=location.hash.slice(1);
  const section=Object.hasOwn(names,hash)?hash:"overview";
  $("title").textContent=$("crumb").textContent=names[section];
  $("subtitle").textContent=subtitles[section];
  document.querySelectorAll("nav a").forEach(a=>{const active=a.hash==="#"+section;a.classList.toggle("active",active);if(active)a.setAttribute("aria-current","page");else a.removeAttribute("aria-current");});
  $("mode").textContent=demo?(publicPreview?"查看平台接入":"返回门店工作台"):"预览示例看板";
  $("source").textContent=demo?"演示数据":links.length?"门店数据":"待接入";
  $("foot").textContent=demo?"虚构订单 · 仅供预览":service;
  document.querySelector(".filters").hidden=!rows.length;
  if(!rows.length){
    $("view").innerHTML=connections();
    $("subtitle").textContent="查看餐饮门店的授权与订单同步进度。";
    return;
  }
  const {data,start,end}=selection();
  $("period").textContent=start+" 至 "+end+" · 以最新订单日为准";
  if (!demo && section!=="orders") {
    const by=section==="reports"?"date":"store";
    const entries=[...group(data,by)].sort(([a],[b])=>a.localeCompare(b,"zh-CN"));
    $("view").innerHTML=(section==="overview"?connections():"")+'<article class="panel"><div class="panelhead"><h2>'+ (section==="overview"?"各店已同步订单":"每日经营摘要")+'</h2>'+(section==="reports"?'<button id="export">下载日报</button>':'')+'</div><p>'+summarizeLive(data)+'</p>'+entries.map(([k,v])=>'<div class="report"><b>'+safe(k)+'</b><p>'+summarizeLive(v)+'</p></div>').join("")+'</article>';
    if(section==="reports") $("export").onclick=()=>download("合店经营日报.txt",[start+" 至 "+end,$("store").selectedOptions[0].text+" · "+$("channel").selectedOptions[0].text,...entries.map(([k,v])=>k+"  "+summarizeLive(v))].join("\r\n"),"text/plain;charset=utf-8");
  } else if(section==="orders") showOrders(data);
  else if(section==="reports") showReports(data);
  else showOverview(data,start,end);
}
function chart(data,start,end) {
  const daily=group(data,"date");
  const length=1+Math.round((Date.parse(end)-Date.parse(start))/dayMs);
  const buckets=Array(Math.min(60,length)).fill(0);
  for(const [date,orders] of daily){
    const index=Math.floor((Date.parse(date)-Date.parse(start))/dayMs*buckets.length/length);
    buckets[index]+=stats(orders).net;
  }
  const max=Math.max(...buckets,1);
  const points=buckets.map((n,i)=>[buckets.length===1?300:2+i*596/(buckets.length-1),94-84*n/max]);
  const path=points.map(p=>p.join(",")).join(" ");
  const last=points.at(-1);
  return '<div class="charttitle">'+(length>60?"分段净收款趋势":"每日净收款趋势")+'</div><svg class="chart" viewBox="0 0 600 100" preserveAspectRatio="none" aria-label="所选期间净收款趋势" role="img"><defs><linearGradient id="fill" x2="0" y2="1" gradientUnits="objectBoundingBox"><stop stop-color="#93efd4" stop-opacity=".32"/><stop offset="1" stop-color="#93efd4" stop-opacity=".02"/></linearGradient></defs>'+[20,55,93].map(y=>'<path d="M0 '+y+'H600" stroke="#646b99" stroke-opacity=".36" stroke-dasharray="3 5"/>').join("")+'<polygon points="'+points[0][0]+',100 '+path+' '+last[0]+',100" fill="url(#fill)"/><polyline points="'+path+'" fill="none" stroke="#9be9d8" stroke-width="3" vector-effect="non-scaling-stroke"/><circle cx="'+last[0]+'" cy="'+last[1]+'" r="3" fill="#c8fff1"/></svg><div class="chartlabels"><span>'+start+'</span><span>'+end+'</span></div>';
}
function showOverview(data,start,end) {
  const s=stats(data);
  const ranked=[...group(data,"store")].map(([name,orders])=>({name,...stats(orders)})).sort((a,b)=>b.net-a.net);
  const cards=[["实付金额","¥"+money(s.paid)],["订单总数",s.count.toLocaleString()],["已完成订单",s.done.toLocaleString()],["退款金额","¥"+money(s.refund)]];
  const colors=["#dda538","#f47e4e","#d45272"];
  $("view").innerHTML='<div class="hero"><div><h2>订单净收款</h2><div class="big"><span>¥</span>'+money(s.net)+'</div><p>顾客实付减去累计退款，未扣平台费用</p></div><div>'+chart(data,start,end)+'</div></div><div class="stats">'+cards.map(([label,val])=>'<article class="card"><span>'+label+'</span><strong>'+val+'</strong></article>').join("")+'</div><div class="grid"><article class="panel"><div class="panelhead"><h2>门店排行</h2><small>按订单净收款</small></div><div class="scroll"><table><thead><tr><th>门店</th><th>订单数</th><th>退款额</th><th>净收款</th></tr></thead><tbody>'+ranked.map(r=>'<tr><td>'+safe(r.name)+'</td><td>'+r.count+'</td><td>¥'+money(r.refund)+'</td><td><b>¥'+money(r.net)+'</b></td></tr>').join("")+'</tbody></table></div>'+(!data.length?'<p class="empty">此范围内没有订单记录。</p>':'')+'</article><article class="panel"><div class="panelhead"><h2>平台贡献</h2><small>净收款占比</small></div>'+channels.map((c,i)=>{const net=stats(data.filter(r=>r.platform===c)).net;const pct=s.net?net*100/s.net:0;return '<div class="channelrow" style="--c:'+colors[i]+'"><div><i class="swatch"></i>'+c+'<small>'+pct.toFixed(1)+'%</small><strong>¥'+money(net)+'</strong></div><div class="track"><i style="width:'+pct+'%"></i></div></div>';}).join("")+'</article></div>';
}
function showOrders(data) {
  $("view").innerHTML='<article class="panel"><div class="panelhead"><h2>订单流水</h2><div class="orderbar"><input id="search" aria-label="订单号搜索" placeholder="搜索订单号"></div></div><div id="list"></div></article>';
  $("search").value=query;
  function updateList(){
    const result=data.filter(r=>r.id.includes(query)).sort((a,b)=>b.date.localeCompare(a.date)||b.id.localeCompare(a.id));
    const pages=Math.max(1,Math.ceil(result.length/pageSize));page=Math.min(page,pages);
    $("list").innerHTML='<div class="scroll"><table><thead><tr>'+["订单号","日期","门店","平台","状态","实付",demo?"退款金额":"退单状态"].map(h=>'<th>'+h+'</th>').join("")+'</tr></thead><tbody>'+result.slice((page-1)*pageSize,page*pageSize).map(r=>'<tr>'+[r.id,r.date,r.store,r.platform,r.status??"待获取",r.paid==null?"待获取":"¥"+money(r.paid),demo?"¥"+money(r.refund):(r.refundStatus??"待获取")].map(x=>'<td>'+safe(x)+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>'+(!result.length?'<p>没有符合条件的订单。</p>':'')+'<div class="pages">共 '+result.length+' 笔 · '+page+' / '+pages+' 页 <button id="prev">上一页</button><button id="next">下一页</button></div>';
    $("prev").disabled=page<=1;$("next").disabled=page>=pages;
    $("prev").onclick=()=>{page--;updateList();};$("next").onclick=()=>{page++;updateList();};
  }
  $("search").oninput=e=>{query=e.target.value.trim();page=1;updateList();};updateList();
}
function download(name,text,type) {
  const url=URL.createObjectURL(new Blob(["\uFEFF",text],{type}));
  const a=document.createElement("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function showReports(data) {
  const days=[...group(data,"date")].sort(([a],[b])=>b.localeCompare(a));
  const reports=days.map(([date,orders])=>{
    const s=stats(orders), ranked=[...group(orders,"store")].map(([name,r])=>[name,stats(r).net]).sort((a,b)=>b[1]-a[1]);
    return [date,"共 "+s.count+" 笔订单，已完成 "+s.done+" 笔。实付 ¥"+money(s.paid)+"，累计退款 ¥"+money(s.refund)+"，订单净收款 ¥"+money(s.net)+"。净收款最高的门店为"+ranked[0][0]+"（¥"+money(ranked[0][1])+"）。"];
  });
  $("view").innerHTML='<article class="panel"><div class="panelhead"><h2>每日经营摘要</h2><button id="export">导出日报</button></div>'+reports.map(([date,line])=>'<div class="report"><h3>'+date+'</h3><p>'+safe(line)+'</p></div>').join("")+(!days.length?'<p>此范围内没有可汇总的订单。</p>':'')+'</article>';
  $("export").disabled=!days.length;$("export").onclick=()=>download("合店经营日报.txt",[$("source").textContent,$("store").selectedOptions[0].text+" · "+$("channel").selectedOptions[0].text,...reports.map(r=>r.join("\r\n"))].join("\r\n\r\n"),"text/plain;charset=utf-8");
}
function toast(msg){$("notice").textContent=msg;setTimeout(()=>{$("notice").textContent="";},6000);}
for(const id of ["store","channel","range"]) $(id).onchange=()=>{page=1;render();};
window.addEventListener("hashchange",()=>{page=1;render();});
$("mode").onclick=()=>{demo=!demo;rows=demo?sample:live;page=1;query="";setupFilters();render();};
async function refresh() {
  try {
    if(publicPreview || location.protocol==="file:")return;
    const response=await fetch("./api/dashboard",{cache:"no-store",signal:AbortSignal.timeout(8000)});
    if(!response.ok || !response.headers.get("content-type")?.includes("application/json")) throw Error();
    const snapshot=await response.json();
    if(!Array.isArray(snapshot.orders)||!Array.isArray(snapshot.sources)) throw Error();
    const previous=JSON.stringify(live);
    live=snapshot.orders;links=snapshot.sources;shops=snapshot.shops||[];service=snapshot.error?"上次同步失败，请核对授权；显示已保存的记录":links.length?"最近检查同步服务 "+new Date().toLocaleTimeString("zh-CN"):"同步服务就绪，等待平台授权";
    if(!demo){
      rows=live;
      if(previous!==JSON.stringify(live)){const store=$("store").value,channel=$("channel").value;setupFilters();$("store").value=store;$("channel").value=channel;}
      if(document.activeElement?.id!=="search")render();
    }
  }catch{service="同步服务未连接";if(!demo)render();}
}
setupFilters();render();refresh();setInterval(refresh,60000);
