"use client";
import { useEffect, useState, useRef } from "react";
import Link from "next/link";
import Hallmark from "@decisionproof/ui/Hallmark";
import { StartHere, WelcomeExample } from "@/components/StartHere";
import Market from "@/components/Market";
import { api, saveSession, session, type User } from "@/lib/api";

export default function Welcome() {
  const [users,setUsers]=useState<User[]>([]);
  const [me,setMe]=useState<User>();
  const [mode,setMode]=useState("");
  const [error,setError]=useState("");
  const [query,setQuery]=useState("");
  const [search,setSearch]=useState("");
  const [route,setRoute]=useState("");
  const [busy,setBusy]=useState(false);
  const dialog=useRef<HTMLDialogElement>(null);
  useEffect(()=>{
    const navigate=()=>{
      const id=location.hash.slice(1);
      setRoute(id);
      requestAnimationFrame(()=>{
        const el=document.getElementById(id==="manual"?"prices":id==="plan"?"quotes":id);
        if(el){el.focus({preventScroll:true});el.scrollIntoView({block:"start"});}
      });
    };
    navigate();
    window.addEventListener("hashchange",navigate);
    setMe(session()?.user);
    api<User[]>("/api/auth/users").then(setUsers).catch(()=>setError("Demo accounts are unavailable. You can still compare prices."));
    return ()=>window.removeEventListener("hashchange",navigate);
  },[]);
  function open(m:string){setError("");setMode(m);dialog.current?.showModal();}
  async function enter(path:string,json:unknown) {
    setBusy(true);setError("");
    try {
      const s=await api<{token:string;user:User}>(path,{method:"POST",json});
      saveSession(s);
      if(!session()) throw Error("Enable session storage to sign in.");
      if(s.user.local){
        if(route==="quotes"||route==="plan") location.assign("/events?new="+route);
        else {setMe(s.user);dialog.current?.close();setMode("");}
      }
      else location.assign(s.user.role==="supplier"?"/inbox":"/events");
    } catch(e:any){setError(e.message);}
    finally{setBusy(false);}
  }
  function find(text:string){
    setQuery(text);setSearch(text.trim());
    requestAnimationFrame(()=>document.getElementById("matches")?.focus());
  }
  const register=mode==="register";
  return <main className="welcome" id="content">
    <header className="dp-nav" id="home">
      <a href="#home" className="dp-brand"><Hallmark/> DecisionProof</a>
      <nav aria-label="Explore">
        <a href="#start-here">Start here</a>
        <a href="#prices">Products</a>
        <a href="#quotes">Business buying</a>
        <a href="#how">How it works</a>
      </nav>
      <div className="row">{me ? <>
        <Link className="btn" href={me.role==="supplier"?"/inbox":"/events"}>My workspace</Link>
        <button className="btn quiet" onClick={async()=>{try{await api("/api/auth/logout",{method:"POST"});}finally{saveSession(null);location.replace("/");}}}>Sign out</button>
      </> : <>
        <button className="btn quiet" onClick={()=>open("login")}>Sign in</button>
        <button className="btn primary" onClick={()=>open("register")}>Create profile</button>
      </>}</div>
    </header>
    <div className="welcome-lead">
      <div className="lead-copy">
        <p className="dp-label">{me?"Welcome, "+me.name:"Welcome to DecisionProof"}</p>
        <h1>Which quote is really cheaper?<br/><em>Find out before you pay.</em></h1>
        <p>Sellers price things in different ways, and some leave costs out. DecisionProof adds up what each one would charge you, shows what is missing and tells you what to ask before you choose.</p>
        <div className="choices"><a className="btn primary" href="#start-here">Start here ↓</a>
        <button className="btn" onClick={()=>open("demo")}>Try the demo</button></div>
      </div>
      <WelcomeExample/>
    </div>
    <StartHere/>
    <section id="quotes" tabIndex={-1} className="business-path">
      <div><a href="#start-here">← All paths</a>
      <p className="dp-label">Business buying</p>
      <h2>{route==="plan"?"Prepare a request for quotes":"Compare supplier quotes"}</h2>
      <p>{route==="plan"?"Describe the service, set the contract length and decide which costs suppliers must include.":"Define what you need first. You’ll review the criteria before adding your supplier documents."}</p></div>
      <div>
        <ol><li>Describe your purchase</li><li>Review the criteria and request</li><li>Add quotes and check the comparison</li></ol>
        {me ? (me.role==="buyer"?<Link className="btn primary" href={"/events?new="+(route==="plan"?"plan":"quotes")}>Create new purchase →</Link>:
          <Link className="btn primary" href={me.role==="supplier"?"/inbox":"/events"}>Return to workspace</Link>) :
          <div className="choices"><button className="btn primary" onClick={()=>{if(route!=="plan") location.hash="quotes";open("register")}}>Create a workspace</button>
          <button className="btn" onClick={()=>{if(route!=="plan") location.hash="quotes";open("login")}}>Sign in to continue</button></div>}
      </div>
    </section>
    <section className="welcome-hero" id="prices" tabIndex={-1}>
      <a href="#start-here">← All paths</a>
      <p className="dp-label">UK price comparison</p>
      <h2>{route==="manual"?"Which product are you pricing?":"What are you looking to buy?"}</h2>
      <form className="dp-prompt" onSubmit={e=>{e.preventDefault();find(query);}}>
        <svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg>
        <input aria-label="What are you looking to buy?" type="search" required maxLength={180} value={query} onChange={e=>setQuery(e.target.value)} placeholder="Try 24 bottles of mineral water"/>
        <button className="btn primary" disabled={!query.trim()}>{route==="manual"?"Enter prices →":"Compare prices →"}</button>
      </form>
      <div className="dp-chips">{["24 bottles of mineral water","12 bottles of Evian","Coffee beans","Office supplies"].map(t=>
        <button key={t} onClick={()=>find(t)}>{t}</button>)}</div>
      <p className="dp-hint">Try bottled water for a priced example. For other goods, search retailer sites and enter the prices you find.</p>
    </section>
    {search && <div id="matches" tabIndex={-1}><Market query={search} manual={route==="manual"} key={search+String(route==="manual")}/></div>}
    <section id="how" tabIndex={-1} className="how">
      <h2>How it works</h2>
      <details><summary>What happens if a quote is incomplete?</summary><p>DecisionProof flags the gap. If it could change the winner, review the proposed question before asking the supplier. The guided demo uses simulated replies.</p><a href="#home">Try the installation example ↑</a></details>
      <details><summary>Where do the retail prices come from?</summary><p>The water example uses dated UK retailer listings. For other products, follow the store links and enter comparable prices. Delivery costs can change the result.</p><a href="#manual">Compare my prices ↑</a></details>
      <details><summary>Can I explore without uploading documents?</summary><p>Yes. Choose Priya in the demo, then start the demonstration. Four fictional suppliers have already prepared their bids. Use only sample information in this local version.</p><button className="btn" onClick={()=>open("demo")}>Explore the sample bids</button></details>
    </section>
    <footer className="dp-nav"><a href="#home" className="dp-brand"><Hallmark/> DecisionProof</a><a href="#start-here">Back to start ↑</a></footer>
    {!mode && error && <p role="alert">{error}</p>}
    <dialog ref={dialog} className="dp-dialog" aria-labelledby="dialog-title" onClose={()=>{setMode("");setError("");}}>
      <div className="row between"><h2 id="dialog-title">{mode==="demo"?"Choose a demo role":register?"Set up your profile":"Sign in"}</h2>
        <button className="btn quiet" aria-label="Close" onClick={()=>dialog.current?.close()}>✕</button></div>
      {mode==="demo" ? <div className="stack">
        <p>These fictional accounts share sample purchases. Start with Priya to explore the buyer journey.</p>
        {users.map(u=><div className="row between" key={u.id}><span>{u.title}</span>
          <button className="btn" disabled={busy} onClick={()=>enter("/api/auth/login",{user_id:u.id})}>{u.supplier?"Open inbox as "+u.supplier:"Continue as "+u.name.split(" ")[0]}</button></div>)}
      </div> : mode && <form className="stack" key={mode} onSubmit={e=>{e.preventDefault();enter("/api/auth/local/"+mode,Object.fromEntries(new FormData(e.currentTarget)));}}>
        <p className="t-small">Local test account on this computer. Use a new test password and sample documents only.</p>
        {register && <>
          <label className="field">Display name<input className="input" name="name" required maxLength={80}/></label>
          <label className="field">I am buying for<select className="input" name="purpose"><option value="Personal">Myself</option><option value="Business">My business</option><option value="Procurement">A procurement team</option></select></label>
        </>}
        <label className="field">Username<input className="input" name="username" autoComplete="username" pattern="[a-zA-Z0-9_.\-]{3,48}" title="3 to 48 letters, numbers, dots, underscores or hyphens" required/></label>
        <label className="field">Password · at least 12 characters<input className="input" name="password" type="password" minLength={12} maxLength={128} autoComplete={register?"new-password":"current-password"} required/></label>
        <button className="btn primary" disabled={busy}>{register?"Create my profile":"Sign in"}</button>
        <button className="btn quiet" type="button" onClick={()=>open(register?"login":"register")}>{register?"Already registered? Sign in":"Create a profile"}</button>
      </form>}
      {error && <p role="alert" className="notice hold">{error}</p>}
    </dialog>
  </main>;
}
