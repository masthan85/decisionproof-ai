import { useState } from "react";

const retailers = [
  ["Tesco", "https://www.tesco.com/groceries/en-GB/search?query="],
  ["Morrisons", "https://groceries.morrisons.com/search?q="],
  ["Ocado", "https://www.ocado.com/search?entry="],
];
const prices = [
  {store:0,brand:"Tesco British", size:12, p:250,url:"https://www.tesco.com/shop/en-GB/products/322325711"},
  {store:0,brand:"Evian",size:6,p:335,url:"https://www.tesco.com/shop/en-GB/products/254855526"},
  {store:1,brand:"Evian",size:6,p:335,url:"https://groceries.morrisons.com/products/evian-natural-bottled-mineral-still-water-multipack-6-x-500ml/100108334"},
  {store:2,brand:"Evian",size:6,p:375,url:"https://www.ocado.com/products/evian-natural-bottled-mineral-still-water-multipack/16168011"},
];
const money = (p:number) => "£"+(p/100).toFixed(2);
export default function Market({query,manual=false}:{query:string;manual?:boolean}) {
  const [other,setOther] = useState("");
  const [extras,setExtras] = useState<string[]>([]);
  const water = /\b(water|evian)\b/i.test(query) && !/\bwater\s+(?:bottle|bottles|pump|tank|heater|dispenser)\b/i.test(query.replace(/(?:mineral|still|drinking) water bottles?/ig,"")) && !Array.from(query.matchAll(/(\d+(?:\.\d+)?)\s*ml\b/ig)).some(x=>Number(x[1])!==500) && !/sparkling|filter|flavou?r|cooler|reusable|glass|steel|empty|distilled|[1-9]\s*l\b/i.test(query);
  const [qty,setQty] = useState(query.match(/\b(\d{1,4})\s*(?:x\s*500\s*ml\s*)?(?:bottles|of water|waters)\b/i)?.[1] || (water?"12":"1"));
  const [selected,setSelected] = useState([0,1,2]);
  const [evian,setEvian] = useState(/evian/i.test(query));
  const [inputs,setInputs] = useState<Record<string,string>>({});
  const [custom,setCustom] = useState(manual || !water);
  const stores = custom ? [...retailers,...extras.map(name=>[name,""])] : retailers;
  const [delivery,setDelivery] = useState(false);
  const n = Number(qty);
  const valid = Number.isInteger(n) && n>0 && n<=9999;
  function cost(key:string) {
    const str=inputs[key]?.trim();
    return str && /^\d{1,6}(\.\d{1,2})?$/.test(str) ? Math.round(Number(str)*100) : null;
  }
  function field(key:string,label:string) {
    return <label className="field" key={key}><span>{label}</span><input className="input" inputMode="decimal" placeholder="£" value={inputs[key]??""} onChange={e=>setInputs({...inputs,[key]:e.target.value})}/></label>;
  }
  const offers = custom ? stores.map(([brand],store)=>({brand,store,size:1,p:cost("unit"+store),url:""})) : prices.filter(x=>!evian||x.brand==="Evian");
  const ranked = offers.filter(x=>selected.includes(x.store)).map(x=>{
    const packs=Math.ceil(n/x.size);
    const fee=delivery ? cost("fee"+x.store) : 0;
    return {...x,packs,total: valid && x.p && fee!==null ? x.p*packs+fee : null};
  }).sort((a,b)=>(a.total??Infinity)-(b.total??Infinity));
  const best=ranked.length>1 && ranked.every(x=>x.total!==null) ? ranked[0].total : null;
  const winners=ranked.filter(x=>x.total===best);
  return <section className="market sheet pad stack" aria-label="Retail comparison">
    <h2 className="t-h2">{custom ? "Compare your own prices" : "Still mineral water · 500 ml bottles"}</h2>
    <p className="t-muted">You asked for “{query}”. {custom ? "Search each store, then enter prices for the same product and unit." : "This example compares whole packs. Check the size and quantity before using the result."}</p>
    <div className="row">
      <label className="field">{custom?"Units needed":"Bottles needed"}<input style={{maxWidth:130}} className="input" type="number" min="1" max="9999" value={qty} onChange={e=>setQty(e.target.value)}/></label>
      {!custom && <label><input type="checkbox" checked={evian} onChange={e=>setEvian(e.target.checked)}/> Evian only</label>}
      <label><input type="checkbox" checked={delivery} onChange={e=>setDelivery(e.target.checked)}/> Include delivery</label>
      {water && <button className="btn" onClick={()=>setCustom(!custom)}>{custom?"Show listed prices":"Enter my own prices"}</button>}
    </div>
    <div className="store-grid">{stores.map(([name,url],i)=><div key={name} className="store">
      <label><input type="checkbox" checked={selected.includes(i)} onChange={e=>setSelected(e.target.checked?[...selected,i]:selected.filter(v=>v!==i))}/> {name}</label>
      {url && <a href={url+encodeURIComponent(query)} target="_blank" rel="noreferrer">Search store ↗</a>}
      {selected.includes(i) && custom && field("unit"+i,name+" unit price")}
      {selected.includes(i) && delivery && field("fee"+i,name+" delivery")}
    </div>)}</div>
    {custom && <form className="row" onSubmit={e=>{
      e.preventDefault();
      if (!other.trim() || stores.some(([shop])=>shop.toLowerCase()===other.trim().toLowerCase())) return;
      setExtras([...extras,other.trim()]); setSelected([...selected,stores.length]); setOther("");
    }}>
      <input aria-label="Another supplier" className="input dp-search" placeholder="Another supplier or local shop" maxLength={60} value={other} onChange={e=>setOther(e.target.value)}/>
      <button className="btn" disabled={!other.trim() || stores.some(([shop])=>shop.toLowerCase()===other.trim().toLowerCase())}>Add to comparison</button>
    </form>}
    {!custom && <p className="t-small t-muted">UK retailer listings reviewed 16 December 2026. Saved prices may change. Check stock, minimum spend and checkout charges with each store.</p>}
    <div className="dp-demo" role="status">{!valid ? "Choose a whole number between 1 and 9,999." : best===null ?
      (ranked.length<2 ? "Select at least two offers to compare." : "Enter each selected price and any delivery fees. Enter 0 for free delivery.") :
      <strong>{winners.length>1?"Joint lowest":"Lowest"} {delivery?"including entered delivery":"before delivery"} · {winners.map(x=>stores[x.store][0]).join(" and ")} · {money(best)}</strong>}</div>
    {ranked.map(x=><div className="offer" key={x.store+x.brand}>
      <div><strong>{stores[x.store][0]}</strong>
        <p className="t-small t-muted">{custom ? "Your price" : x.brand+" · "+x.size+" × 500 ml"}{x.p?" · "+money(x.p)+(custom?" per unit":" per pack"):""}</p></div>
      <span>{valid ? x.packs+(custom?" units":" packs · "+(x.size*x.packs)+" bottles"):""}</span>
      <strong>{x.total===null?"Incomplete":money(x.total)}</strong>
      {x.url && <a target="_blank" rel="noreferrer" href={x.url}>Check listing ↗</a>}
    </div>)}
  </section>;
}
