import { useEffect, useMemo, useRef, useState } from 'react';
import * as d3 from 'd3';

const API = import.meta.env.VITE_API || 'http://127.0.0.1:8000';
const WS_URL = API.replace(/^http/, 'ws') + '/ws';
const SHAPES = { Supplier: d3.symbolCircle, Manufacturer: d3.symbolSquare, Port: d3.symbolDiamond };
const BASE = { Supplier: '#56ccf2', Manufacturer: '#8fb4e8', Port: '#a78bfa' };
const HEAT = d3.scaleLinear().domain([0, 0.35, 0.7, 1]).range(['#1f3a5f', '#f2c94c', '#f2994a', '#eb5757']).clamp(true);
const HORIZONS = [0, 30, 60, 90];
const EXAMPLES = [
  'Dockworkers announce a major strike at the Port of Rotterdam, halting container operations.',
  'Typhoon forces the Port of Shanghai to suspend operations for days.',
  'A fire at Sinotech Components halts production of electronic parts.',
];

function layout(graph) {
  const nodes = graph.nodes.map((n) => ({ id: n.id }));
  const links = graph.edges.map((e) => ({ source: e.source, target: e.target }));
  const sim = d3.forceSimulation(nodes)
    .force('link', d3.forceLink(links).id((d) => d.id).distance(95).strength(0.7))
    .force('charge', d3.forceManyBody().strength(-420))
    .force('x', d3.forceX(450).strength(0.05)).force('y', d3.forceY(300).strength(0.08))
    .force('collide', d3.forceCollide(30)).stop();
  for (let i = 0; i < 300; i++) sim.tick();
  return Object.fromEntries(nodes.map((n) => [n.id, [n.x, n.y]]));
}

export default function App() {
  const [data, setData] = useState(null);
  const [live, setLive] = useState(false);
  const [horizon, setHorizon] = useState(0);
  const [selected, setSelected] = useState(null);
  const [text, setText] = useState(EXAMPLES[0]);
  const [msg, setMsg] = useState('');
  const [busy, setBusy] = useState(false);
  const svgRef = useRef(null), gRef = useRef(null);

  useEffect(() => {
    fetch(`${API}/api/state`).then((r) => r.json()).then(setData).catch(() => setMsg('Backend not reachable. Start it on port 8000.'));
    let ws, stop = false, timer;
    const connect = () => {
      ws = new WebSocket(WS_URL);
      ws.onopen = () => setLive(true);
      ws.onmessage = (e) => setData(JSON.parse(e.data));
      ws.onclose = () => { setLive(false); if (!stop) timer = setTimeout(connect, 2000); };
    };
    connect();
    return () => { stop = true; clearTimeout(timer); ws && ws.close(); };
  }, []);

  const graph = data?.graph;
  const key = graph ? graph.nodes.map((n) => n.id).join() : '';
  const pos = useMemo(() => (graph ? layout(graph) : {}), [key]);

  useEffect(() => {
    if (!svgRef.current) return;
    const z = d3.zoom().scaleExtent([0.4, 4]).on('zoom', (e) => d3.select(gRef.current).attr('transform', e.transform));
    d3.select(svgRef.current).call(z);
  }, [key]);

  if (!graph) return <div style={{ padding: 30 }}>Loading AtmoGraph... {msg}</div>;

  const preds = data.predictions || {};
  const val = (n) => (horizon === 0 ? n.risk || 0 : (preds[horizon]?.[n.id] || 0) / 60);
  const byId = Object.fromEntries(graph.nodes.map((n) => [n.id, n]));
  const sel = selected ? byId[selected] : null;
  const affected = graph.nodes.filter((n) => val(n) > 0.01).length;

  const analyze = async () => {
    setBusy(true); setMsg('');
    try {
      const r = await (await fetch(`${API}/api/news`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }) })).json();
      if (r.matched) { setData(r.state); setMsg(`${r.disruption_type} (severity ${r.severity}) at ${r.entities.map((e) => e.name).join(', ')}: ${r.total_affected} downstream nodes affected.`); }
      else setMsg(r.message);
    } catch { setMsg('Could not reach the backend.'); }
    setBusy(false);
  };
  const reset = async () => { await fetch(`${API}/api/reset`, { method: 'POST' }); setMsg('Reset.'); setHorizon(0); };

  return (
    <div className="app">
      <div className="graph">
        <svg ref={svgRef} viewBox="0 0 900 600" preserveAspectRatio="xMidYMid meet" onClick={() => setSelected(null)}>
          <defs><marker id="arr" viewBox="0 0 10 10" refX="19" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0L10 5L0 10z" fill="#4a6fa5" /></marker></defs>
          <g ref={gRef}>
            {graph.edges.map((e, i) => {
              const a = pos[e.source], b = pos[e.target]; if (!a || !b) return null;
              const hot = val(byId[e.source]) > 0.01 && val(byId[e.target]) > 0.01;
              return <line key={i} x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} stroke={hot ? '#eb5757' : '#35568a'} strokeWidth={hot ? 2.2 : 1} opacity={hot ? 0.9 : 0.6} markerEnd="url(#arr)" />;
            })}
            {graph.nodes.map((n) => {
              const p = pos[n.id]; if (!p) return null; const v = val(n);
              return (
                <g key={n.id} transform={`translate(${p[0]},${p[1]})`} style={{ cursor: 'pointer' }} onClick={(ev) => { ev.stopPropagation(); setSelected(n.id); }}>
                  <path d={d3.symbol().type(SHAPES[n.type]).size(selected === n.id ? 1000 : 640)()} fill={v > 0.01 ? HEAT(v) : BASE[n.type]} stroke={selected === n.id ? '#fff' : '#0b1b3a'} strokeWidth="2" />
                  <text y="26" textAnchor="middle" fontSize="10" fill="#c9d6ee">{n.name.replace('Port of ', '')}</text>
                </g>
              );
            })}
          </g>
        </svg>
        <div className="hint">Scroll to zoom, drag to pan, click a node for details</div>
      </div>

      <div className="panel">
        <div>
          <h1>AtmoGraph</h1>
          <div className="sub">Supply Chain Ripple Effect Predictor</div>
          <div className="badges">
            <span className={`badge ${live ? 'live' : 'off'}`}>{live ? 'live updates on' : 'reconnecting'}</span>
            <span className="badge">graph: {data.mode.store}</span>
            <span className="badge">predictor: {data.mode.model.startsWith('gnn') ? 'GNN' : 'simulator'}</span>
          </div>
        </div>

        <div>
          <h2>Disruption news</h2>
          <textarea value={text} onChange={(e) => setText(e.target.value)} />
          <button className="primary" disabled={busy} onClick={analyze}>{busy ? 'Analyzing...' : 'Analyze and update graph'}</button>
          {EXAMPLES.map((x) => <button key={x} className="ex" onClick={() => setText(x)}>{x}</button>)}
          {msg && <div className="msg">{msg}</div>}
        </div>

        <div>
          <h2>Timeline</h2>
          <div className="row">{HORIZONS.map((h) => <button key={h} className={horizon === h ? 'on' : ''} onClick={() => setHorizon(h)}>{h === 0 ? 'Now' : `+${h}d`}</button>)}</div>
          <div className="sub" style={{ marginTop: 6 }}>{horizon === 0 ? 'Current risk score (0 to 1)' : `Predicted delay in ${horizon} days`}: {affected} nodes affected</div>
        </div>

        <div className="legend"><span>low</span><div className="bar" /><span>high</span><span>● supplier ■ manufacturer ◆ port</span></div>

        {sel && (
          <div className="card">
            <b>{sel.name}</b> ({sel.type}, {sel.country}{sel.industry ? `, ${sel.industry}` : ''})
            <div className="kv"><span>Risk score now</span><span>{(sel.risk || 0).toFixed(2)}</span></div>
            {[30, 60, 90].map((h) => <div className="kv" key={h}><span>Predicted delay +{h}d</span><span>{(preds[h]?.[sel.id] || 0).toFixed(1)} days</span></div>)}
          </div>
        )}

        <div>
          <h2>Event log</h2>
          {(data.events || []).slice().reverse().map((e, i) => <div className="ev" key={i}>{e.type} at {e.entities.join(', ')} (severity {e.severity}): {e.affected} downstream affected</div>)}
          {!data.events?.length && <div className="sub">No disruptions yet.</div>}
        </div>
        <button onClick={reset}>Reset graph</button>
      </div>
    </div>
  );
}
