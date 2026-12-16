"use client";
import { useEffect, useState, useRef } from "react";
import Link from "next/link";
import Hallmark from "@decisionproof/ui/Hallmark";
import Market from "@/components/Market";
import { api, saveSession, session, type User } from "@/lib/api";

export default function Welcome() {
  const [users,setUsers]=useState<User[]>([]);
  const [me,setMe]=useState<User>();
  const [mode,setMode]=useState("");
  const [error,setError]=useState("");
  const [query,setQuery]=useState("");
  const [search,setSearch]=useState("");
  const [busy,setBusy]=useState(false);
  const dialog=useRef<HTMLDialogElement>(null);
  useEffect(()=>{
    setMe(session()?.user);
    api<User[]>("/api/auth/users").then(setUsers).catch(()=>setError("Demo accounts are unavailable. You can still compare prices."));
  },[]);
  function open(m:string){setError("");setMode(m);dialog.current?.showModal();}
  async function enter(path:string,json:unknown) {
    setBusy(true);setError("");
    try {
      const s=await api<{token:string;user:User}>(path,{method:"POST",json});
      saveSession(s);
      if(!session()) throw Error("Enable session storage to sign in.");
      if(s.user.local){setMe(s.user);dialog.current?.close();setMode("");}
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
    <header className="dp-nav">
      <div className="dp-brand"><Hallmark/> DecisionProof</div>
      <div className="row">{me ? <>
        <Link className="btn" href={me.role==="supplier"?"/inbox":"/events"}>My workspace</Link>
        <button className="btn quiet" onClick={async()=>{try{await api("/api/auth/logout",{method:"POST"});}finally{saveSession(null);location.replace("/");}}}>Sign out</button>
      </> : <>
        <button className="btn quiet" onClick={()=>open("login")}>Sign in</button>
        <button className="btn primary" onClick={()=>open("register")}>Create profile</button>
      </>}</div>
    </header>
    <section className="welcome-hero">
      <p className="dp-label">UK price comparison</p>
      <h1>{me?"Welcome, "+me.name:"Welcome to DecisionProof"}</h1>
      <p>What are you looking to buy?</p>
      <form className="dp-prompt" onSubmit={e=>{e.preventDefault();find(query);}}>
        <svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg>
        <input aria-label="What are you looking to buy?" type="search" required maxLength={180} value={query} onChange={e=>setQuery(e.target.value)} placeholder="I need 24 bottles of still mineral water"/>
        <button className="btn primary" disabled={!query.trim()}>Compare prices →</button>
      </form>
      <div className="dp-chips">{["24 bottles of mineral water","12 bottles of Evian","Coffee beans","Office supplies"].map(t=>
        <button key={t} onClick={()=>find(t)}>{t}</button>)}</div>
      <p className="dp-hint">Try bottled water for a priced example. For other goods, search retailer sites and enter the prices you find.</p>
    </section>
    {search && <div id="matches" tabIndex={-1}><Market query={search} key={search}/></div>}
    <section className="dp-paths">
      <div><span className="dp-label">Business buying</span><h2>Already have supplier quotes?</h2>
        <p>Set your requirements, upload quotes and check what each bid includes.</p>
        {me ? <Link className="btn" href={me.role==="supplier"?"/inbox":"/events"}>Open workspace →</Link> :
          <button className="btn" onClick={()=>open("register")}>Start a fresh workspace →</button>}
      </div>
      <div><span className="dp-label">Guided demo</span><h2>Explore a sample decision</h2>
        <p>Compare four bids as a buyer or see what a supplier, approver or auditor can do.</p>
        <button className="btn" onClick={()=>open("demo")}>Choose a demo role →</button>
      </div>
    </section>
    {!mode && error && <p role="alert">{error}</p>}
    <dialog ref={dialog} className="dp-dialog" onClose={()=>{setMode("");setError("");}}>
      <div className="row between"><h2>{mode==="demo"?"Choose a demo role":register?"Set up your profile":"Sign in"}</h2>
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
