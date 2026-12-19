import { useEffect, useState } from "react";
type Order = { id:number; customer_name:string; item_name:string; quantity:number; amount:string; status:string; created_at:string };
const API = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
export default function App() {
 const [orders,setOrders]=useState<Order[]>([]); const [health,setHealth]=useState("checking"); const [error,setError]=useState(""); const [busy,setBusy]=useState(false);
 async function load(){try{const [rows,ready]=await Promise.all([fetch(`${API}/api/orders`).then(r=>{if(!r.ok)throw new Error("Orders API unavailable");return r.json()}),fetch(`${API}/health/ready`).then(r=>r.ok)]);setOrders(rows);setHealth(ready?"healthy":"degraded");setError("")}catch(e){setHealth("unavailable");setError(e instanceof Error?e.message:"Request failed")}}
 useEffect(()=>{load();const t=setInterval(load,15000);return()=>clearInterval(t)},[]);
 async function addSample(){setBusy(true);try{const r=await fetch(`${API}/api/orders`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({customer_name:"Demo Customer",item_name:"Platform engineering lab",quantity:1,amount:1499})});if(!r.ok)throw new Error("Could not create order");await load()}catch(e){setError(e instanceof Error?e.message:"Request failed")}finally{setBusy(false)}}
 const total=orders.reduce((sum,o)=>sum+Number(o.amount),0);
 return <main className="shell"><header><div className="brand"><span className="mark">O</span><div><strong>OrderFlow</strong><small>Cloud operations console</small></div></div><span className={`health ${health}`}><i/> API {health}</span></header>
 <section className="intro"><div><p className="eyebrow">PLATFORM OVERVIEW</p><h1>Orders at a glance.</h1><p className="muted">A cloud-native workload running on Kubernetes.</p></div><button onClick={addSample} disabled={busy}>{busy?"Creating…":"+ Create demo order"}</button></section>
 {error&&<div className="error">{error} — check that the API and database are running.</div>}
 <section className="stats"><article><span>Total orders</span><b>{orders.length}</b><small>Latest 100 records</small></article><article><span>Order value</span><b>₹{total.toLocaleString("en-IN",{maximumFractionDigits:2})}</b><small>Visible records</small></article><article><span>Service status</span><b className="statusText">{health==="healthy"?"Operational":"Check service"}</b><small>Readiness probe</small></article></section>
 <section className="panel"><div className="panelHead"><div><h2>Recent orders</h2><p className="muted">Data loaded from PostgreSQL through FastAPI</p></div><button className="secondary" onClick={load}>Refresh</button></div>
 <div className="tableWrap"><table><thead><tr><th>Order</th><th>Customer</th><th>Item</th><th>Amount</th><th>Status</th></tr></thead><tbody>{orders.map(o=><tr key={o.id}><td>#{o.id}</td><td>{o.customer_name}</td><td>{o.item_name}</td><td>₹{Number(o.amount).toLocaleString("en-IN")}</td><td><span className={`pill ${o.status.toLowerCase()}`}>{o.status}</span></td></tr>)}{!orders.length&&<tr><td colSpan={5} className="empty">No orders yet. Create a demo order to get started.</td></tr>}</tbody></table></div></section>
 <footer><span>OrderFlow · Learning project</span><span>API docs: <a href={`${API}/docs`} target="_blank" rel="noreferrer">OpenAPI / Swagger</a></span></footer></main>;
}
