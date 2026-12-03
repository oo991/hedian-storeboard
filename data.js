"use strict";
const channels = ["美团", "淘宝闪购", "京东"];
const completed = "已完成";
const dayMs = 86400000;
function offsetDay(day, offset) {
  return new Date(Date.parse(day + "T00:00:00Z") + offset * dayMs).toISOString().slice(0, 10);
}
function sampleOrders() {
  const stores = ["湖滨店", "城西店", "滨江店", "万象城店"];
  const end = new Date(Date.now() + 8 * 3600000).toISOString().slice(0, 10);
  const rows = [];
  for (let d = 0; d < 30; d++) {
    const date = offsetDay(end, d - 29);
    const count = 56 + (d * 13 % 31) + Math.round(12 * Math.sin(d));
    for (let i = 0; i < count; i++) {
      const amount = 1590 + ((i * 329 + d * 79) % 5700);
      const status = i % 31 === 0 ? "已取消" : d === 29 && i % 9 === 0 ? "进行中" : completed;
      rows.push({platform:channels[i%10<5?0:i%10<8?1:2],store:stores[(i+d)%4],id:"D"+date.replaceAll("-","")+String(i+1).padStart(4,"0"),date,status,paid:status==="已取消"?0:amount,refund:status===completed && (i+d)%23===0?500:0});
    }
  }
  return rows;
}
function stats(rows) {
  const out={paid:0,refund:0,count:rows.length,done:0,net:0};
  for(const r of rows){out.paid+=r.paid;out.refund+=r.refund;if(r.status===completed) out.done++;}
  out.net=out.paid-out.refund;
  return out;
}
function group(rows,key) {
  const groups=new Map();
  for(const r of rows) {if(!groups.has(r[key])) groups.set(r[key],[]);groups.get(r[key]).push(r);}
  return groups;
}
