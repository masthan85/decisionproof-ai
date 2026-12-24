"use client";
import { useEffect, useState } from "react";

const paths = [
  ["guide","I’m new to buying","Answer two questions to find the right starting point.","Guide me"],
  ["prices","I want to compare prices","Check pack sizes, quantities and delivery across shops.","Compare products"],
  ["quotes","I have supplier quotes","Find missing costs and check what would change the decision.","Compare quotes"]
];

function Drawing({index}:{index:number}) {
  return <svg viewBox="0 0 320 148" className="journey-art" aria-hidden="true" fill="none" stroke="#16354a" strokeWidth="2.2" strokeLinejoin="round" strokeLinecap="round">
    <path d="M20 120H300" opacity=".25"/>
    {index===0 ? <>
      <path d="M40 120Q54 72 90 86T160 88Q225 30 281 120" strokeDasharray="4 6"/>
      <circle cx="162" cy="76" r="54" fill="#fcfffa"/>
      <circle cx="162" cy="76" r="44" strokeDasharray="1 8"/>
      <path d="M185 44L172 85L139 107L152 67Z" fill="#64d5b0"/>
      <path d="M185 44L172 85L152 67Z" fill="#16354a"/>
      <circle cx="162" cy="76" r="5" fill="white"/>
      <path d="M74 33v20m-10-10h20m156-7v14m-7-7h14"/>
    </> : index===1 ? <>
      <path d="M76 51L133 24L198 47L142 76Z" fill="white"/>
      <path d="M76 51V99L142 126V76Z" fill="#aac5ff"/>
      <path d="M142 76V126L198 96V47Z" fill="#fafdff"/>
      <path d="M104 38L169 62V82L180 76V56L116 32Z" fill="#6787dd"/>
      <path d="M89 85L112 95M89 92L103 98"/>
      <circle cx="202" cy="67" r="34" fill="white"/>
      <circle cx="202" cy="67" r="27" fill="#dee9ff"/>
      <path d="M226 92L255 121" strokeWidth="11"/>
      <text x="192" y="78" fontSize="30" fontWeight="600" fill="#16354a" stroke="none">£</text>
    </> : <>
      <rect x="97" y="29" width="80" height="99" rx="5" transform="rotate(-12 97 29)" fill="#ffc995"/>
      <rect x="129" y="19" width="86" height="105" rx="6" fill="#fffdf8"/>
      <path d="M143 39H180M143 50H198M143 60H169M143 71H197M143 83H164M143 105H177"/>
      <circle cx="213" cy="94" r="28" fill="#ffad63"/>
      <path d="M201 94L210 103L227 85" strokeWidth="4"/>
      <path d="M233 46l12-10M239 57l15-3M223 38l4-14"/>
    </>}
  </svg>;
}

const catering={
  GBP:{locale:"en-GB",label:"£ Pounds",whole:1500,perGuest:15},
  INR:{locale:"en-IN",label:"₹ Rupees",whole:60000,perGuest:600},
};

export function WelcomeExample(){
  const [guests,setGuests]=useState(0);
  const [currency,setCurrency]=useState<keyof typeof catering>("GBP");
  useEffect(()=>{
    if(/^Asia\/(Kolkata|Calcutta)$/.test(Intl.DateTimeFormat().resolvedOptions().timeZone)) setCurrency("INR");
  },[]);
  const {locale,whole,perGuest}=catering[currency];
  const money=(n:number)=>new Intl.NumberFormat(locale,{style:"currency",currency,maximumFractionDigits:0}).format(n);
  const total=guests*perGuest;
  return <aside className="sample-board" aria-label="Interactive example">
    <div className="sample-title"><span>Try it yourself</span><small>Made-up prices</small></div>
    <p>Two caterers quote for your family function. Who is cheaper?</p>
    <div className="sample-offer"><span>Caterer A: one price for everything</span><strong>{money(whole)}</strong></div>
    <div className="sample-offer"><span>Caterer B: {money(perGuest)} for each guest</span><strong>{guests?money(total):"Not known yet"}</strong></div>
    <fieldset><legend>How many guests are coming?</legend>
      {[50,100,150,200].map(n=><button type="button" key={n} aria-pressed={guests===n} onClick={()=>setGuests(n===guests?0:n)}>{n}</button>)}
    </fieldset>
    <div className="sample-answer" aria-live="polite">{!guests?"Pick a number to see who is cheaper.":total===whole?"Both cost "+money(whole)+". Compare what’s included.":"Caterer "+(total<whole?"B":"A")+" is "+money(Math.abs(whole-total))+" cheaper."}</div>
    <div className="sample-currency" role="group" aria-label="Currency">
      {(Object.keys(catering) as (keyof typeof catering)[]).map(k=><button type="button" key={k} aria-pressed={currency===k} onClick={()=>setCurrency(k)}>{catering[k].label}</button>)}
    </div>
  </aside>;
}

export function StartHere(){
  const [answer,setAnswer]=useState("");
  return <>
    <section id="start-here" tabIndex={-1} className="journeys">
      <h2>Start here</h2>
      <p>Choose what you want to do today.</p>
      <div className="journey-grid">{paths.map(([id,title,summary,action],index)=>
        <a key={id} href={"#"+id} className="journey">
          <Drawing index={index}/>
          <div><h3>{title}</h3><p>{summary}</p><strong>{action}<span aria-hidden="true">→</span></strong></div>
        </a>)}</div>
    </section>
    <section id="guide" tabIndex={-1} className="wayfinder" aria-label="Buying guide">
      <a href="#start-here" onClick={()=>setAnswer("")}>← Start here</a>
      <div aria-live="polite">
        <p className="dp-label">Question {answer?2:1} of 2</p>
        <h2>{!answer?"What are you buying?":answer==="goods"?"Do you already have prices?":"Do you have any supplier quotes yet?"}</h2>
        {!answer?<div className="choices">
          <button className="btn primary" onClick={()=>setAnswer("goods")}>Everyday products</button>
          <button className="btn" onClick={()=>setAnswer("service")}>Software or services</button>
        </div>:<>
          <div className="choices">{answer==="goods"?<>
            <a className="btn primary" href="#manual">Yes, enter prices</a>
            <a className="btn" href="#prices">No, find products</a>
          </>:<>
            <a className="btn primary" href="#quotes">Yes, compare quotes</a>
            <a className="btn" href="#plan">No, prepare a request</a>
          </>}</div>
          <button className="btn quiet" onClick={()=>setAnswer("")}>Change my answer</button>
        </>}
      </div>
    </section>
  </>;
}
